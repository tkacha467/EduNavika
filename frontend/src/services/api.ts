// Base HTTP API Client for EduNavika Backend
import { markBackendReachable, markBackendUnreachable } from './connectivityService';

const API_BASE = '/api/v1';

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public data?: any
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const STORAGE_KEY_TOKEN = 'edunavika_token';
const STORAGE_KEY_USER = 'edunavika_user';

let refreshPromise: Promise<{ token: string | null; authExpired: boolean }> | null = null;
let authEpoch = 0;

export function notifyAuthLogoutStarted(): void {
  authEpoch += 1;
}

export function getCsrfCookie(): string | null {
  if (typeof document === 'undefined') return null;
  const raw = document.cookie
    .split('; ')
    .find(item => item.startsWith('edunavika_csrf='))
    ?.split('=', 2)[1];
  return raw ? decodeURIComponent(raw) : null;
}

function clearStoredAuthAndNotify(): void {
  authEpoch += 1;
  if (typeof localStorage !== 'undefined') {
    localStorage.removeItem(STORAGE_KEY_TOKEN);
    localStorage.removeItem(STORAGE_KEY_USER);
  }
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('edunavika:authExpired'));
  }
}

// Explicit backend CSRF/session-binding failure details returned by POST /api/v1/auth/refresh
const REFRESH_SESSION_INVALID_403_DETAILS = new Set([
  'Authentication session required for CSRF validation.',
  'CSRF session binding validation failed.',
  'CSRF token missing.',
  'CSRF validation failed.',
]);

async function tryRefreshAccessToken(): Promise<{ token: string | null; authExpired: boolean }> {
  const csrf = getCsrfCookie();
  if (!csrf || typeof fetch === 'undefined') {
    clearStoredAuthAndNotify();
    return { token: null, authExpired: true };
  }

  if (refreshPromise) return refreshPromise;

  const startEpoch = authEpoch;
  refreshPromise = (async () => {
    try {
      const resp = await fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrf,
        },
      });
      // If logout or auth reset occurred while refresh was in flight, discard result
      if (authEpoch !== startEpoch) {
        return { token: null, authExpired: false };
      }
      if (!resp.ok) {
        if (resp.status === 401) {
          clearStoredAuthAndNotify();
          return { token: null, authExpired: true };
        }
        if (resp.status === 403) {
          let detail = '';
          try {
            const errBody = await resp.json();
            detail = String(errBody?.detail || '');
          } catch {
            detail = '';
          }
          // Only clear stored auth for explicit backend refresh/session-binding CSRF failures,
          // never blindly for arbitrary HTTP 403 responses (e.g., proxy WAF, origin mismatch, RBAC).
          if (REFRESH_SESSION_INVALID_403_DETAILS.has(detail)) {
            clearStoredAuthAndNotify();
            return { token: null, authExpired: true };
          }
        }
        return { token: null, authExpired: false };
      }
      const data = await resp.json();
      if (authEpoch !== startEpoch) {
        return { token: null, authExpired: false };
      }
      if (data && data.access_token && typeof localStorage !== 'undefined') {
        localStorage.setItem(STORAGE_KEY_TOKEN, data.access_token);
        return { token: data.access_token as string, authExpired: false };
      }
      clearStoredAuthAndNotify();
      return { token: null, authExpired: true };
    } catch {
      // Network/transient failure during refresh: do not clear stored auth.
      return { token: null, authExpired: false };
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function request<T>(
  endpoint: string,
  options: RequestInit & { timeoutMs?: number; _retried?: boolean } = {}
): Promise<T> {
  const path = endpoint.startsWith('/') ? endpoint : '/' + endpoint;
  const url = `${API_BASE}${path}`;
  const token = typeof localStorage !== 'undefined' ? localStorage.getItem(STORAGE_KEY_TOKEN) : null;
  const csrf = getCsrfCookie();

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(path.startsWith('/auth/') && csrf ? { 'X-CSRF-Token': csrf } : {}),
    ...((options.headers as Record<string, string>) || {}),
  };

  const timeoutMs = options.timeoutMs ?? 25000;
  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
  const timeoutId = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;

  const config: RequestInit = {
    ...options,
    credentials: 'same-origin',
    headers,
    signal: options.signal || (controller ? controller.signal : undefined),
  };

  try {
    const response = await fetch(url, config);

    if (response.status === 401 && !options._retried && !path.startsWith('/auth/')) {
      const { token: newToken, authExpired } = await tryRefreshAccessToken();
      if (newToken) {
        return request<T>(endpoint, { ...options, _retried: true });
      }
      if (authExpired) {
        clearStoredAuthAndNotify();
      }
    }

    if (!response.ok) {
      markBackendReachable();
      let errorData: any;
      try {
        errorData = await response.json();
      } catch {
        errorData = { detail: response.statusText };
      }
      const message =
        errorData?.error?.message ||
        errorData?.detail ||
        errorData?.message ||
        `Request failed with status ${response.status}`;
      throw new ApiError(message, response.status, errorData);
    }
    markBackendReachable();
    return (await response.json()) as T;
  } catch (err: any) {
    if (err.name === 'AbortError') {
      markBackendUnreachable();
      throw new ApiError(`Request timeout after ${timeoutMs}ms connecting to EduNavika backend`, 408);
    }
    if (err instanceof ApiError) throw err;
    markBackendUnreachable();
    throw new ApiError(err.message || 'Network error connecting to EduNavika backend', 0);
  } finally {
    if (timeoutId) clearTimeout(timeoutId);
  }
}

export const api = {
  get: <T>(endpoint: string, options?: RequestInit & { timeoutMs?: number }) =>
    request<T>(endpoint, { method: 'GET', ...options }),
  post: <T>(endpoint: string, body?: any, options?: RequestInit & { timeoutMs?: number }) =>
    request<T>(endpoint, { method: 'POST', body: body ? JSON.stringify(body) : undefined, ...options }),
  put: <T>(endpoint: string, body?: any, options?: RequestInit & { timeoutMs?: number }) =>
    request<T>(endpoint, { method: 'PUT', body: body ? JSON.stringify(body) : undefined, ...options }),
  delete: <T>(endpoint: string, options?: RequestInit & { timeoutMs?: number }) =>
    request<T>(endpoint, { method: 'DELETE', ...options }),
};

const APPROVED_ASSET_PREFIX = '/api/v1/exams/assets/';

export function isApprovedSameOriginAssetUrl(src: string | null | undefined): boolean {
  if (!src) return false;
  if (!src.startsWith(APPROVED_ASSET_PREFIX)) return false;
  if (src.startsWith('//') || src.includes('://') || src.includes('\\')) return false;
  return true;
}

export async function hydrateProtectedAssetImages(container: HTMLElement): Promise<void> {
  if (typeof fetch === 'undefined' || typeof localStorage === 'undefined') return;
  const token = localStorage.getItem(STORAGE_KEY_TOKEN);
  const imgs = Array.from(container.querySelectorAll<HTMLImageElement>('img[data-protected-src]'));
  await Promise.all(
    imgs.map(async (img) => {
      const src = img.getAttribute('data-protected-src');
      if (!isApprovedSameOriginAssetUrl(src) || img.dataset.loaded === '1') return;
      img.dataset.loaded = '1';
      try {
        const resp = await fetch(src!, {
          credentials: 'same-origin',
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        if (!resp.ok) return;
        const blob = await resp.blob();
        if (img.dataset.objectUrl) {
          URL.revokeObjectURL(img.dataset.objectUrl);
        }
        const objUrl = URL.createObjectURL(blob);
        img.dataset.objectUrl = objUrl;
        img.src = objUrl;
        img.style.display = 'block';
        img.addEventListener(
          'error',
          () => {
            if (img.dataset.objectUrl) {
              URL.revokeObjectURL(img.dataset.objectUrl);
              delete img.dataset.objectUrl;
            }
          },
          { once: true }
        );
      } catch {
        // Keep fallback alt text visible
      }
    })
  );
}
