// Lightweight Decoupled Navigator & Controlled Prefetch Helper (PERF-01 / PERF-02)

type NavigateFn = (route: string) => void;
type PrefetchFn = () => Promise<unknown>;

let registeredNavigator: NavigateFn | null = null;
let registeredAuthPrefetch: PrefetchFn | null = null;
let authPrefetchPromise: Promise<unknown> | null = null;

export function registerNavigator(fn: NavigateFn): void {
  registeredNavigator = fn;
}

export function registerAuthPrefetch(fn: PrefetchFn): void {
  registeredAuthPrefetch = fn;
}

export function isDataSaverOrSlowConnection(): boolean {
  try {
    const conn = (navigator as any)?.connection;
    if (!conn) return false;
    if (conn.saveData) return true;
    const eff = String(conn.effectiveType || '').toLowerCase();
    return eff === 'slow-2g' || eff === '2g';
  } catch {
    return false;
  }
}

export function prefetchAuthenticatedShell(): Promise<unknown> | null {
  if (isDataSaverOrSlowConnection()) return null;
  if (!registeredAuthPrefetch) return null;
  if (!authPrefetchPromise) {
    authPrefetchPromise = registeredAuthPrefetch().catch(() => {
      authPrefetchPromise = null;
    });
  }
  return authPrefetchPromise;
}

export function resetAuthPrefetchForTest(): void {
  authPrefetchPromise = null;
  registeredAuthPrefetch = null;
}

export function navigateTo(route: string): void {
  if (registeredNavigator) {
    registeredNavigator(route);
    return;
  }
  if (typeof window !== 'undefined') {
    const clean = route.replace(/^#\/?/, '');
    window.location.hash = `#/${clean}`;
  }
}
