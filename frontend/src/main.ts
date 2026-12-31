// Application Entry Point — EduNavika Production Frontend (Route-Level Code Splitting)
import './styles/main.css';
import { getRole, isAuthenticated } from './services/authService';
import { registerAuthPrefetch, registerNavigator } from './utils/nav';

let routerPromise: Promise<typeof import('./routes/router')> | null = null;
let routerReady = false;
let activeBootNavToken = 0;

function loadRouter(): Promise<typeof import('./routes/router')> {
  if (!routerPromise) {
    routerPromise = import('./routes/router')
      .then((mod) => {
        routerReady = true;
        return mod;
      })
      .catch((err) => {
        routerPromise = null;
        throw err;
      });
  }
  return routerPromise;
}

registerAuthPrefetch(() => loadRouter());

function renderChunkRetryCard(root: HTMLElement, route: string): void {
  root.innerHTML = `
  <div class="page" style="max-width:520px;margin:48px auto">
    <div class="card pad">
      <h3 style="margin:0 0 8px">Unable to load workspace</h3>
      <p class="small" style="color:var(--text-3);margin:0 0 14px">
        A required page module could not be downloaded. Check your connection and try again.
      </p>
      <button type="button" class="btn btn-primary" id="btnRetryChunkLoad">Retry</button>
    </div>
  </div>`;
  const btn = document.getElementById('btnRetryChunkLoad');
  if (btn) {
    btn.onclick = () => {
      void bootNavigate(route);
    };
  }
}

async function bootNavigate(route: string): Promise<void> {
  const token = ++activeBootNavToken;
  const clean = route.replace(/^#\/?/, '');
  const root = document.getElementById('appRoot');
  if (!root) return;

  try {
    if (routerReady) {
      const mod = await loadRouter();
      if (token !== activeBootNavToken) return;
      mod.navigate(clean);
      return;
    }

    if (clean === 'landing' || (!clean && !isAuthenticated())) {
      if (window.location.hash !== '#/landing') {
        window.location.hash = '#/landing';
      }
      const { renderLanding, bindLandingEvents } = await import('./features/auth/LandingView');
      if (token !== activeBootNavToken) return;
      root.innerHTML = renderLanding();
      bindLandingEvents();
      return;
    }

    if (clean === 'login' || clean === 'register' || clean.startsWith('reset-password')) {
      if (window.location.hash !== `#/${clean}`) {
        window.location.hash = `#/${clean}`;
      }
      const loginMod = await import('./features/auth/Login');
      if (token !== activeBootNavToken) return;
      if (clean === 'register') {
        root.innerHTML = loginMod.renderRegister();
        loginMod.bindRegisterEvents();
      } else if (clean.startsWith('reset-password')) {
        const qs = window.location.hash.includes('?') ? window.location.hash.split('?')[1] : '';
        const params = new URLSearchParams(qs);
        root.innerHTML = loginMod.renderResetPasswordPage(params.get('email') || '', params.get('token') || '');
        loginMod.bindResetPasswordEvents();
      } else {
        root.innerHTML = loginMod.renderLogin(getRole());
        loginMod.bindLoginEvents();
      }
      return;
    }

    const mod = await loadRouter();
    if (token !== activeBootNavToken) return;
    mod.navigate(clean);
  } catch {
    if (token === activeBootNavToken) {
      renderChunkRetryCard(root, clean);
    }
  }
}

registerNavigator((route) => {
  void bootNavigate(route);
});

(window as any).navigate = (route: string) => {
  void bootNavigate(route);
};

// Lightweight pre-router delegation for [data-go] links and hashchange
document.addEventListener('click', (e: MouseEvent) => {
  if (routerReady) return;
  const target = (e.target as HTMLElement).closest('[data-go]') as HTMLElement | null;
  if (target) {
    const route = target.getAttribute('data-go');
    if (route) {
      e.preventDefault();
      void bootNavigate(route);
    }
  }
});

window.addEventListener('hashchange', () => {
  if (routerReady) return;
  const hash = window.location.hash.replace(/^#\/?/, '');
  if (hash) {
    void bootNavigate(hash);
  }
});

// Global keyboard shortcut: Cmd+K / Ctrl+K to focus search
document.addEventListener('keydown', (e: KeyboardEvent) => {
  if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
    e.preventDefault();
    const searchInput = document.getElementById('globalSearch') as HTMLInputElement | null;
    if (searchInput) {
      searchInput.focus();
    }
  }
});

// App Initialization
function initApp(): void {
  const hash = window.location.hash.replace(/^#\/?/, '');
  if (hash) {
    void bootNavigate(hash);
  } else if (!isAuthenticated()) {
    void bootNavigate('landing');
  } else {
    const role = getRole();
    void bootNavigate(`${role}/dashboard`);
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initApp);
} else {
  initApp();
}
