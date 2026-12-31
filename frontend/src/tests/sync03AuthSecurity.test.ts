import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, request } from '../services/api';
import { AuthService } from '../services/authService';

function createMemoryStorage() {
  const store = new Map<string, string>();
  return {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
    clear: () => store.clear(),
  };
}

describe('SYNC-03 Auth, 401/403 Refresh Contract & Logout Race Safety', () => {
  let storage: ReturnType<typeof createMemoryStorage>;
  let authExpiredEvents: number;

  beforeEach(() => {
    storage = createMemoryStorage();
    authExpiredEvents = 0;

    Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: storage });
    Object.defineProperty(globalThis, 'document', {
      configurable: true,
      value: { cookie: 'edunavika_csrf=csrf-token-123' },
    });
    Object.defineProperty(globalThis, 'window', {
      configurable: true,
      value: {
        addEventListener: () => {},
        removeEventListener: () => {},
        dispatchEvent: (ev: Event) => {
          if (ev.type === 'edunavika:authExpired') authExpiredEvents += 1;
        },
      },
    });
    storage.setItem('edunavika_token', 'old-access-token');
    storage.setItem('edunavika_user', JSON.stringify({ id: 'u1', role: 'student' }));
  });

  it('does NOT clear stored auth on arbitrary RBAC HTTP 403', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 403,
        statusText: 'Forbidden',
        json: async () => ({ detail: 'Insufficient permissions for teacher endpoint.' }),
      })
    );

    await expect(request('/teacher/cohorts')).rejects.toThrow(ApiError);
    expect(storage.getItem('edunavika_token')).toBe('old-access-token');
    expect(authExpiredEvents).toBe(0);
  });

  it('clears stored auth when /auth/refresh returns HTTP 401', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: false, status: 401, statusText: 'Unauthorized', json: async () => ({}) })
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
        statusText: 'Unauthorized',
        json: async () => ({ detail: 'Authentication session is invalid or expired.' }),
      });
    vi.stubGlobal('fetch', fetchMock);

    await expect(request('/adaptive/progress/u1')).rejects.toThrow(ApiError);
    expect(storage.getItem('edunavika_token')).toBeNull();
    expect(authExpiredEvents).toBeGreaterThanOrEqual(1);
  });

  it('clears stored auth on explicit session-binding CSRF HTTP 403 from /auth/refresh', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: false, status: 401, statusText: 'Unauthorized', json: async () => ({}) })
      .mockResolvedValueOnce({
        ok: false,
        status: 403,
        statusText: 'Forbidden',
        json: async () => ({ detail: 'CSRF session binding validation failed.' }),
      });
    vi.stubGlobal('fetch', fetchMock);

    await expect(request('/adaptive/progress/u1')).rejects.toThrow(ApiError);
    expect(storage.getItem('edunavika_token')).toBeNull();
    expect(authExpiredEvents).toBeGreaterThanOrEqual(1);
  });

  it('preserves stored auth on non-session-binding HTTP 403 from /auth/refresh (e.g. WAF / origin mismatch)', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: false, status: 401, statusText: 'Unauthorized', json: async () => ({}) })
      .mockResolvedValueOnce({
        ok: false,
        status: 403,
        statusText: 'Forbidden',
        json: async () => ({ detail: 'CSRF origin validation failed.' }),
      });
    vi.stubGlobal('fetch', fetchMock);

    await expect(request('/adaptive/progress/u1')).rejects.toThrow(ApiError);
    expect(storage.getItem('edunavika_token')).toBe('old-access-token');
    expect(authExpiredEvents).toBe(0);
  });

  it('preserves stored auth when /auth/refresh encounters a network error', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: false, status: 401, statusText: 'Unauthorized', json: async () => ({}) })
      .mockRejectedValueOnce(new TypeError('Network down'));
    vi.stubGlobal('fetch', fetchMock);

    await expect(request('/adaptive/progress/u1')).rejects.toThrow(ApiError);
    expect(storage.getItem('edunavika_token')).toBe('old-access-token');
    expect(authExpiredEvents).toBe(0);
  });

  it('discards stale in-flight refresh token if logout starts during refresh', async () => {
    let resolveRefresh!: (val: any) => void;
    const refreshDeferred = new Promise(resolve => {
      resolveRefresh = resolve;
    });

    const fetchMock = vi.fn().mockImplementation((url: string) => {
      if (String(url).includes('/auth/refresh')) return refreshDeferred;
      if (String(url).includes('/auth/logout')) {
        return Promise.resolve({ ok: true, status: 200, json: async () => ({ success: true }) });
      }
      return Promise.resolve({ ok: false, status: 401, statusText: 'Unauthorized', json: async () => ({}) });
    });
    vi.stubGlobal('fetch', fetchMock);

    const authSvc = new AuthService();
    const apiCall = request('/adaptive/progress/u1').catch(() => null);

    // Wait a microtask so refresh fetch is in flight
    await Promise.resolve();
    const logoutRes = await authSvc.logout();
    expect(logoutRes.serverRevoked).toBe(true);
    expect(storage.getItem('edunavika_token')).toBeNull();

    // Now the stale refresh resolves with a new token — MUST be discarded!
    resolveRefresh({
      ok: true,
      status: 200,
      json: async () => ({ access_token: 'stale-resurrected-token' }),
    });
    await apiCall;
    expect(storage.getItem('edunavika_token')).toBeNull();
  });

  it('reports serverRevoked=false honestly and clears local auth when logout fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Offline')));
    const authSvc = new AuthService();
    const res = await authSvc.logout();
    expect(res.serverRevoked).toBe(false);
    expect(storage.getItem('edunavika_token')).toBeNull();
    expect(storage.getItem('edunavika_user')).toBeNull();
  });
});
