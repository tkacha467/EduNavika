import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  isDataSaverOrSlowConnection,
  prefetchAuthenticatedShell,
  registerAuthPrefetch,
  resetAuthPrefetchForTest,
} from '../utils/nav';

describe('PERF-02 Controlled Authenticated Prefetch & Data-Saver Respect', () => {
  beforeEach(() => {
    resetAuthPrefetchForTest();
    Object.defineProperty(globalThis, 'navigator', {
      configurable: true,
      value: { onLine: true },
    });
  });

  it('skips prefetching when Save-Data or slow-2g/2g connection is active', () => {
    const spy = vi.fn().mockResolvedValue({});
    registerAuthPrefetch(spy);

    Object.defineProperty(globalThis, 'navigator', {
      configurable: true,
      value: { connection: { saveData: true, effectiveType: '4g' } },
    });
    expect(isDataSaverOrSlowConnection()).toBe(true);
    expect(prefetchAuthenticatedShell()).toBeNull();
    expect(spy).not.toHaveBeenCalled();

    Object.defineProperty(globalThis, 'navigator', {
      configurable: true,
      value: { connection: { saveData: false, effectiveType: '2g' } },
    });
    expect(isDataSaverOrSlowConnection()).toBe(true);
    expect(prefetchAuthenticatedShell()).toBeNull();
    expect(spy).not.toHaveBeenCalled();
  });

  it('prefetches authenticated shell once on normal/4g connections', async () => {
    const spy = vi.fn().mockResolvedValue({ ok: true });
    registerAuthPrefetch(spy);
    Object.defineProperty(globalThis, 'navigator', {
      configurable: true,
      value: { connection: { saveData: false, effectiveType: '4g' } },
    });

    await prefetchAuthenticatedShell();
    await prefetchAuthenticatedShell();
    expect(spy).toHaveBeenCalledTimes(1);
  });
});
