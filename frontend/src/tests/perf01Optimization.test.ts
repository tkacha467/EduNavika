import { describe, expect, it, vi } from 'vitest';
import { navigateTo, registerNavigator } from '../utils/nav';
import {
  markBackendReachable,
  markBackendUnreachable,
  onConnectivityChange,
} from '../services/connectivityService';

describe('PERF-01 Route Code-Splitting & Listener Hygiene', () => {
  it('routes through registered navigator without circular static imports', () => {
    const spy = vi.fn();
    registerNavigator(spy);
    navigateTo('student/learning');
    expect(spy).toHaveBeenCalledWith('student/learning');
  });

  it('unsubscribes connectivity listeners cleanly without duplicate callbacks', () => {
    const cb = vi.fn();
    const unsub1 = onConnectivityChange(cb);
    unsub1();
    const unsub2 = onConnectivityChange(cb);

    markBackendUnreachable();
    expect(cb).toHaveBeenCalledTimes(1);

    unsub2();
    markBackendReachable();
    expect(cb).toHaveBeenCalledTimes(1);
  });
});
