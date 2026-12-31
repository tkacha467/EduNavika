// Lightweight Decoupled Navigator Helper (prevents auth views from statically bundling router.ts)

type NavigateFn = (route: string) => void;

let registeredNavigator: NavigateFn | null = null;

export function registerNavigator(fn: NavigateFn): void {
  registeredNavigator = fn;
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
