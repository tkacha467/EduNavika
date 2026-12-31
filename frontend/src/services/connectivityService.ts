// Honest Connectivity & Backend Reachability Tracker (OFFLINE-01)

export type ConnectivityState = 'online' | 'offline' | 'backend_unreachable' | 'reconnecting';

type Listener = (state: ConnectivityState) => void;

let currentState: ConnectivityState =
  typeof navigator !== 'undefined' && navigator.onLine === false ? 'offline' : 'online';
let initialized = false;
const listeners = new Set<Listener>();

function emit(): void {
  listeners.forEach((fn) => {
    try {
      fn(currentState);
    } catch {
      // ignore listener errors
    }
  });
}

export function getConnectivityState(): ConnectivityState {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return 'offline';
  }
  return currentState;
}

export function markBackendReachable(): void {
  const next: ConnectivityState =
    typeof navigator !== 'undefined' && navigator.onLine === false ? 'offline' : 'online';
  if (currentState !== next) {
    currentState = next;
    emit();
  }
}

export function markBackendUnreachable(): void {
  const next: ConnectivityState =
    typeof navigator !== 'undefined' && navigator.onLine === false ? 'offline' : 'backend_unreachable';
  if (currentState !== next) {
    currentState = next;
    emit();
  }
}

export function setReconnecting(): void {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    currentState = 'offline';
  } else {
    currentState = 'reconnecting';
  }
  emit();
}

export function onConnectivityChange(fn: Listener): () => void {
  listeners.add(fn);
  return () => {
    listeners.delete(fn);
  };
}

export async function checkBackendHealth(): Promise<boolean> {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    currentState = 'offline';
    emit();
    return false;
  }
  setReconnecting();
  try {
    const resp = await fetch('/health', { method: 'GET', cache: 'no-store' });
    if (resp.ok) {
      markBackendReachable();
      return true;
    }
    markBackendUnreachable();
    return false;
  } catch {
    markBackendUnreachable();
    return false;
  }
}

export function initConnectivityListeners(): void {
  if (initialized || typeof window === 'undefined') return;
  initialized = true;
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    currentState = 'offline';
  }
  window.addEventListener('offline', () => {
    currentState = 'offline';
    emit();
  });
  window.addEventListener('online', () => {
    void checkBackendHealth();
  });
}

export function getConnectivityBannerInfo(state: ConnectivityState): {
  visible: boolean;
  tone: 'warn' | 'bad' | 'info';
  message: string;
  showRetry: boolean;
} {
  if (state === 'offline') {
    return {
      visible: true,
      tone: 'bad',
      message:
        'You are offline. Saved preferences remain on this device, but lessons, practice, AI Tutor, and exam saves require connection to your EduNavika server.',
      showRetry: true,
    };
  }
  if (state === 'backend_unreachable') {
    return {
      visible: true,
      tone: 'warn',
      message:
        'Cannot reach the EduNavika server. Unsaved answers stay on screen — retry once the server is available.',
      showRetry: true,
    };
  }
  if (state === 'reconnecting') {
    return {
      visible: true,
      tone: 'info',
      message: 'Connection restored — verifying EduNavika server...',
      showRetry: false,
    };
  }
  return { visible: false, tone: 'info', message: '', showRetry: false };
}
