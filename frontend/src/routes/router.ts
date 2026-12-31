// Centralized Role-Aware Router & Application Controller

import {
  renderLogin,
  bindLoginEvents,
  renderRegister,
  bindRegisterEvents,
  renderOnboarding,
  bindOnboardingEvents,
  renderResetPasswordPage,
  bindResetPasswordEvents,
} from '../features/auth/Login';
import { renderLanding, bindLandingEvents } from '../features/auth/LandingView';
import { registerNavigator } from '../utils/nav';
import { renderAppShell, setSidebarCollapsed, setNavGroupCollapsed } from '../layouts/AppShell';
import { getCurrentUser, isAuthenticated, getRole, authService } from '../services/authService';
import {
  studentDashboard,
  studentLearning,
  studentSubjects,
  studentRevision,
  studentKnowledge,
  studentSkills,
  studentPractice,
  studentAnalytics,
  studentWeak,
  studentAssessments,
  studentMaterials,
  studentNotes,
  studentAssignments,
  studentExams,
  studentTimetable,
  studentNotifications,
  studentProfile,
  studentSettings,
  studentHelp,
  studentAchievements,
  studentMissions,
  studentConstellation,
  studentBossBattle,
  studentMemoryGuardian,
  studentTimeline,
  studentPyqs,
  openAIPanel,
  loadRevisionPlansFromBackend,
  clearStudentViewsExamCache,
  bindStudentInterventionEvents,
  bindInteractiveLearningEvents,
} from '../features/student/StudentViews';
import {
  studentCheckpoints,
  loadLongitudinalOverview,
  bindLongitudinalEvents,
} from '../features/student/LongitudinalCheckpoints';
import { bindExamWorkspaceEvents } from '../features/student/ExamWorkspace';
import { bindPyqWorkspaceEvents } from '../features/student/PyqWorkspace';
import { bindConceptMapEvents } from '../features/student/ConceptPerformanceMap';
import { studentConceptLab, bindConceptLabEvents, resetConceptLabCache } from '../features/student/ConceptLab';
import { bindLearningProfileEvents } from '../features/student/LearningProfileCard';
import { studentMistakeNotebook, bindMistakeNotebookEvents } from '../features/student/MistakeNotebook';
import { bindAcademicContentReviewEvents, resetAcademicReviewCache } from '../features/teacher/AcademicContentReviewPanel';
import { resetTeacherDashboardState } from '../services/teacherService';
import {
  teacherDashboard,
  teacherClasses,
  teacherStudents,
  teacherSubjects,
  teacherAssessments,
  teacherAssignments,
  teacherAttendance,
  teacherContent,
  teacherAnalytics,
  teacherRevision,
  teacherNotifications,
  teacherProfile,
  bindTeacherDashboardEvents,
} from '../features/teacher/TeacherViews';
import { startQuiz } from '../features/interactive/QuizRunner';
let unsubscribeConnectivity: (() => void) | null = null;
let activeAsyncRouteToken = 0;
import { setLanguage, getLanguage } from '../utils/i18n';
import { initGlobalSearch, resetGlobalSearchCache } from '../features/search/GlobalSearch';
import {
  initConnectivityListeners,
  onConnectivityChange,
  getConnectivityBannerInfo,
  checkBackendHealth,
} from '../services/connectivityService';
import { getSelectedExam, getSelectedExamCode, setSelectedExam } from '../services/examService';

declare const window: any;

export type ViewRenderer = () => string;

export const ROUTES: Record<string, ViewRenderer> = {
  'student/dashboard': studentDashboard,
  'student/checkpoints': studentCheckpoints,
  'student/missions': studentMissions,
  'student/constellation': studentConstellation,
  'student/boss-battle': studentBossBattle,
  'student/memory-guardian': studentMemoryGuardian,
  'student/timeline': studentTimeline,
  'student/learning': studentLearning,
  'student/subjects': studentSubjects,
  'student/revision': studentRevision,
  'student/knowledge': studentKnowledge,
  'student/concept-lab': studentConceptLab,
  'student/mistakes': studentMistakeNotebook,
  'student/skills': studentSkills,
  'student/practice': studentPractice,
  'student/pyqs': studentPyqs,
  'student/analytics': studentAnalytics,
  'student/weak': studentWeak,
  'student/assessments': studentAssessments,
  'student/materials': studentMaterials,
  'student/notes': studentNotes,
  'student/assignments': studentAssignments,
  'student/exams': studentExams,
  'student/timetable': studentTimetable,
  'student/notifications': studentNotifications,
  'student/profile': studentProfile,
  'student/settings': studentSettings,
  'student/help': studentHelp,
  'student/achievements': studentAchievements,
  'teacher/dashboard': teacherDashboard,
  'teacher/classes': teacherClasses,
  'teacher/students': teacherStudents,
  'teacher/subjects': teacherSubjects,
  'teacher/assessments': teacherAssessments,
  'teacher/assignments': teacherAssignments,
  'teacher/attendance': teacherAttendance,
  'teacher/content': teacherContent,
  'teacher/analytics': teacherAnalytics,
  'teacher/revision': teacherRevision,
  'teacher/notifications': teacherNotifications,
  'teacher/profile': teacherProfile,
  'teacher/review': () => `<div class="page"><div class="card pad">Loading Question Review workspace...</div></div>`,
  'teacher/research-adaptive': () => `<div class="page"><div class="card pad">Loading Research & Diagnostics workspace...</div></div>`,
};

let currentRoute = 'student/dashboard';
let lastActiveUserId: string | null = null;

export function getCurrentRoute(): string {
  return currentRoute;
}

export function navigate(route: string): void {
  // Clean hash prefix if provided
  let target = route.replace(/^#\/?/, '');
  if (!target) {
    const role = getRole();
    target = `${role}/dashboard`;
  }

  // Public routes: Landing, Showcase, Reset Password, Login, Register
  if (target === 'landing') {
    currentRoute = 'landing';
    window.location.hash = '#/landing';
    renderCurrentRoute();
    return;
  }

  if (target === 'review1') {
    currentRoute = 'review1';
    window.location.hash = '#/review1';
    renderCurrentRoute();
    return;
  }

  if (target === 'register') {
    currentRoute = 'register';
    window.location.hash = '#/register';
    renderCurrentRoute();
    return;
  }

  if (target.startsWith('reset-password')) {
    currentRoute = target;
    window.location.hash = `#/${target}`;
    renderCurrentRoute();
    return;
  }

  if (target === 'login') {
    currentRoute = 'login';
    window.location.hash = '#/login';
    renderCurrentRoute();
    return;
  }

  // Check auth
  if (!isAuthenticated()) {
    currentRoute = 'landing';
    window.location.hash = '#/landing';
    renderCurrentRoute();
    return;
  }

  if (target === 'onboarding') {
    currentRoute = 'onboarding';
    window.location.hash = '#/onboarding';
    renderCurrentRoute();
    return;
  }

  const role = getRole();

  // Role protection
  const cleanPreGuard = target.split('?')[0];
  if (role === 'student' && target.startsWith('teacher/')) {
    target = 'student/dashboard';
  } else if (role === 'teacher' && (target.startsWith('student/') || cleanPreGuard === 'teacher/research-adaptive')) {
    target = 'teacher/dashboard';
  } else if (
    (role as string) === 'reviewer' &&
    !target.startsWith('teacher/review') &&
    cleanPreGuard !== 'teacher/research-adaptive'
  ) {
    target = 'teacher/review';
  }

  const cleanTarget = target.split('?')[0];

  // Controlled profile-correction guard: legacy out-of-scope students keep access to onboarding & dashboard
  const user = getCurrentUser();
  const needsCorrection =
    role === 'student' && user && user.grade_number !== 11 && user.grade_number !== 12;
  if (needsCorrection && cleanTarget === 'student/pyqs') {
    target = 'onboarding';
  }
  if (!ROUTES[cleanTarget]) {
    target = (role as string) === 'reviewer' ? 'teacher/review' : `${role}/dashboard`;
  }

  currentRoute = target;
  window.location.hash = `#/${target}`;
  if (
    role === 'student' &&
    (cleanTarget === 'student/dashboard' ||
      cleanTarget === 'student/checkpoints' ||
      cleanTarget === 'student/revision')
  ) {
    loadLongitudinalOverview(() => renderCurrentRoute()).catch(() => {});
  }
  renderCurrentRoute();
}

export function renderCurrentRoute(): void {
  const root = document.getElementById('appRoot');
  if (!root) return;

  if (currentRoute === 'landing') {
    root.innerHTML = renderLanding();
    bindLandingEvents();
    return;
  }

  if (currentRoute === 'register') {
    root.innerHTML = renderRegister();
    bindRegisterEvents();
    return;
  }

  if (currentRoute === 'review1') {
    const asyncToken = ++activeAsyncRouteToken;
    root.innerHTML = `<div class="page"><div class="card pad">Loading showcase...</div></div>`;
    void Promise.all([
      // @ts-expect-error Vite CSS dynamic import
      import('../styles/review1.css'),
      import('../features/showcase/Review1Showcase'),
    ]).then(([, mod]) => {
      if (asyncToken !== activeAsyncRouteToken || currentRoute !== 'review1') return;
      const html = mod.renderReview1Showcase();
      if (isAuthenticated()) {
        const user = getCurrentUser();
        root.innerHTML = renderAppShell(user, 'review1', html);
        bindShellInteractions();
      } else {
        root.innerHTML = html;
      }
      mod.bindReview1ShowcaseEvents();
    }).catch(() => {
      if (asyncToken === activeAsyncRouteToken) {
        root.innerHTML = `<div class="page"><div class="card pad"><b>Unable to load showcase.</b> <button type="button" class="btn btn-sm btn-primary" onclick="window.navigate && window.navigate('review1')">Retry</button></div></div>`;
      }
    });
    return;
  }

  // Handle Reset Password View
  if (currentRoute.startsWith('reset-password')) {
    const queryString = window.location.hash.includes('?') ? window.location.hash.split('?')[1] : '';
    const params = new URLSearchParams(queryString);
    const email = params.get('email') || '';
    const token = params.get('token') || '';
    root.innerHTML = renderResetPasswordPage(email, token);
    bindResetPasswordEvents();
    return;
  }

  // Handle Login View
  if (currentRoute === 'login' || !isAuthenticated()) {
    root.innerHTML = renderLogin(getRole());
    bindLoginEvents();
    return;
  }

  if (currentRoute === 'onboarding') {
    root.innerHTML = renderOnboarding();
    bindOnboardingEvents();
    return;
  }

  const user = getCurrentUser();
  const nextUserId = user?.id || null;
  if (lastActiveUserId !== nextUserId) {
    lastActiveUserId = nextUserId;
    clearStudentViewsExamCache();
    resetConceptLabCache();
    resetTeacherDashboardState();
    resetAcademicReviewCache();
  }
  const cleanRoute = currentRoute.split('?')[0];

  // If navigating to student revision, sync backend revision plans
  if (user && user.role === 'student' && cleanRoute === 'student/revision') {
    loadRevisionPlansFromBackend().then(() => {
      // Re-render if route still matches to update counters and dynamic queue
      const currentClean = currentRoute.split('?')[0];
      if (currentClean === cleanRoute) {
        const freshRenderer = ROUTES[currentClean] || studentDashboard;
        const freshHtml = freshRenderer();
        root.innerHTML = renderAppShell(user, currentClean, freshHtml);
        bindShellInteractions();
        bindLongitudinalEvents(() => renderCurrentRoute());
        bindMistakeNotebookEvents(() => renderCurrentRoute());
        bindStudentInterventionEvents(() => renderCurrentRoute());
      }
    }).catch(() => {});
  }

  if (cleanRoute === 'teacher/review' && user && ['reviewer', 'admin', 'teacher'].includes(String(user.role).toLowerCase())) {
    const asyncToken = ++activeAsyncRouteToken;
    const loadingHtml = ROUTES['teacher/review']();
    root.innerHTML = renderAppShell(user, cleanRoute, loadingHtml);
    bindShellInteractions();
    void import('../features/teacher/ReviewerView').then((mod) => {
      if (asyncToken !== activeAsyncRouteToken || currentRoute.split('?')[0] !== 'teacher/review') return;
      root.innerHTML = renderAppShell(user, cleanRoute, mod.teacherReviewerView());
      bindShellInteractions();
      bindAcademicContentReviewEvents(() => renderCurrentRoute());
    }).catch(() => {
      if (asyncToken === activeAsyncRouteToken) {
        root.innerHTML = renderAppShell(user, cleanRoute, `<div class="page"><div class="card pad"><b>Unable to load Question Review workspace.</b> <button type="button" class="btn btn-sm btn-primary" onclick="window.navigate && window.navigate('teacher/review')">Retry</button></div></div>`);
        bindShellInteractions();
      }
    });
    return;
  }

  if (cleanRoute === 'teacher/research-adaptive' && user && ['admin', 'teacher'].includes(String(user.role).toLowerCase())) {
    const asyncToken = ++activeAsyncRouteToken;
    const loadingHtml = ROUTES['teacher/research-adaptive']();
    root.innerHTML = renderAppShell(user, cleanRoute, loadingHtml);
    bindShellInteractions();
    void import('../features/research/ResearchAdaptiveDashboard').then((mod) => {
      if (asyncToken !== activeAsyncRouteToken || currentRoute.split('?')[0] !== 'teacher/research-adaptive') return;
      root.innerHTML = renderAppShell(user, cleanRoute, mod.researchAdaptiveView());
      bindShellInteractions();
    }).catch(() => {
      if (asyncToken === activeAsyncRouteToken) {
        root.innerHTML = renderAppShell(user, cleanRoute, `<div class="page"><div class="card pad"><b>Unable to load Research workspace.</b> <button type="button" class="btn btn-sm btn-primary" onclick="window.navigate && window.navigate('teacher/research-adaptive')">Retry</button></div></div>`);
        bindShellInteractions();
      }
    });
    return;
  }

  const renderer = ROUTES[cleanRoute] || (user.role === 'teacher' ? teacherDashboard : studentDashboard);
  const pageHtml = renderer();
  root.innerHTML = renderAppShell(user, cleanRoute, pageHtml);

  // Re-bind dynamic layout interactions
  bindShellInteractions();
  if (user && user.role === 'student') {
    bindLongitudinalEvents(() => renderCurrentRoute());
    bindExamWorkspaceEvents(() => renderCurrentRoute());
    bindPyqWorkspaceEvents(() => renderCurrentRoute());
    bindConceptMapEvents(() => renderCurrentRoute());
    bindConceptLabEvents(() => renderCurrentRoute());
    bindMistakeNotebookEvents(() => renderCurrentRoute());
    bindStudentInterventionEvents(() => renderCurrentRoute());
    bindLearningProfileEvents(() => renderCurrentRoute());
    bindInteractiveLearningEvents(() => renderCurrentRoute());
  } else if (user && ['reviewer', 'admin', 'teacher'].includes(String(user.role).toLowerCase())) {
    if (cleanRoute === 'teacher/review') {
      bindAcademicContentReviewEvents(() => renderCurrentRoute());
    } else if (['admin', 'teacher'].includes(String(user.role).toLowerCase())) {
      bindTeacherDashboardEvents(() => renderCurrentRoute());
    }
  }
}

function bindShellInteractions(): void {
  // Apply per-user text size preference on render
  const activeUser = authService.getUser();
  if (typeof document !== 'undefined' && activeUser) {
    try {
      const uid = String(activeUser.id || 'anon');
      const ts = localStorage.getItem(`edunavika_text_size_${uid}`) || 'standard';
      document.documentElement.setAttribute('data-text-size', ts);
    } catch {
      document.documentElement.setAttribute('data-text-size', 'standard');
    }
  }

  // Sidebar collapse toggle (persisted across route navigation)
  const btnToggle = document.getElementById('btnToggleSidebar');
  const sidebar = document.getElementById('sidebar');
  const backdrop = document.getElementById('sidebarBackdrop');
  const closeDrawer = () => {
    sidebar?.classList.remove('open');
    backdrop?.classList.remove('open');
  };

  if (btnToggle && sidebar) {
    btnToggle.onclick = () => {
      const collapsed = sidebar.classList.toggle('collapsed');
      setSidebarCollapsed(collapsed);
      btnToggle.setAttribute('aria-expanded', String(!collapsed));
      btnToggle.setAttribute('title', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
      btnToggle.setAttribute('aria-label', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
    };
  }

  // Mobile burger & drawer close
  const btnBurger = document.getElementById('btnBurger');
  if (btnBurger && sidebar) {
    btnBurger.onclick = () => {
      const isOpen = sidebar.classList.toggle('open');
      backdrop?.classList.toggle('open', isOpen);
    };
  }
  const btnCloseSidebar = document.getElementById('btnCloseSidebar');
  if (btnCloseSidebar) {
    btnCloseSidebar.onclick = closeDrawer;
  }
  if (backdrop) {
    backdrop.onclick = closeDrawer;
  }
  sidebar?.querySelectorAll('.nav-group-toggle').forEach(btn => {
    btn.addEventListener('click', () => {
      const groupId = (btn as HTMLElement).getAttribute('data-nav-group');
      const groupEl = btn.closest('.nav-group');
      if (!groupId || !groupEl) return;
      const collapsed = groupEl.classList.toggle('is-collapsed');
      btn.setAttribute('aria-expanded', String(!collapsed));
      setNavGroupCollapsed(groupId, collapsed);
    });
  });

  sidebar?.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', () => {
      if (window.innerWidth <= 960) closeDrawer();
    });
  });

  // Sign out button
  const btnLogout = document.getElementById('btnAppLogout');
  if (btnLogout) {
    btnLogout.onclick = async () => {
      lastActiveUserId = null;
      clearStudentViewsExamCache();
      resetConceptLabCache();
      resetTeacherDashboardState();
      resetAcademicReviewCache();
      resetGlobalSearchCache();
      if (typeof document !== 'undefined') {
        document.documentElement.setAttribute('data-text-size', 'standard');
      }
      await authService.logout();
      navigate('login');
    };
  }

  initConnectivityListeners();
  const updateBannerDom = (state: import('../services/connectivityService').ConnectivityState) => {
    const banner = document.getElementById('connectivityBanner');
    if (!banner) return;
    const info = getConnectivityBannerInfo(state);
    banner.className = `connectivity-banner ${info.visible ? `is-${info.tone}` : 'hide'}`;
    banner.innerHTML = `<span id="connectivityBannerText">${info.message}</span>${
      info.showRetry ? `<button type="button" class="btn btn-xs btn-outline" id="btnRetryConnectivity">Retry Connection</button>` : ''
    }`;
    const btn = document.getElementById('btnRetryConnectivity');
    if (btn) btn.onclick = () => void checkBackendHealth();
  };
  unsubscribeConnectivity?.();
  unsubscribeConnectivity = onConnectivityChange(updateBannerDom);
  const retryBtn = document.getElementById('btnRetryConnectivity');
  if (retryBtn) {
    retryBtn.onclick = () => {
      void checkBackendHealth();
    };
  }

  // AI Assistant pulse button in topbar
  const btnAI = document.getElementById('btnAIPulse');
  if (btnAI) {
    btnAI.onclick = () => {
      openAIPanel();
    };
  }

  // Global search initialization
  initGlobalSearch();
}

// Global click event delegation for [data-go] links
if (typeof document !== 'undefined') {
  document.addEventListener('click', (e: MouseEvent) => {
    const target = (e.target as HTMLElement).closest('[data-go]') as HTMLElement | null;
    if (target) {
      const route = target.getAttribute('data-go');
      if (route) {
        e.preventDefault();
        navigate(route);
      }
    }
  });
}

// Window hashchange listener
if (typeof window !== 'undefined') {
  window.addEventListener('hashchange', () => {
    const hash = window.location.hash.replace(/^#\/?/, '');
    if (hash && hash !== currentRoute) {
      navigate(hash);
    }
  });
}

// Auth expiration listener: clear caches and redirect cleanly to login
if (typeof window !== 'undefined') {
  window.addEventListener('edunavika:authExpired', () => {
    lastActiveUserId = null;
    clearStudentViewsExamCache();
    resetConceptLabCache();
    resetTeacherDashboardState();
    resetAcademicReviewCache();
    if (currentRoute !== 'login' && currentRoute !== 'landing' && currentRoute !== 'register') {
      navigate('login');
    }
  });
}

// Reactive language change listener
if (typeof window !== 'undefined') {
  window.addEventListener('edunavika:languageChange', () => {
    renderCurrentRoute();
  });
}

// Reactive competitive examination change listener
if (typeof window !== 'undefined') {
  window.addEventListener('edunavika:examChange', () => {
    renderCurrentRoute();
  });
}

// Expose navigation globals for HTML templates
if (typeof window !== 'undefined') {
  registerNavigator(navigate);
  window.navigate = navigate;
  window.startQuiz = startQuiz;
  window.openBuilder = () => {
    void import('../features/interactive/AssessmentBuilder').then((mod) => mod.openBuilder());
  };
  window.openAIPanel = openAIPanel;
  window.setLanguage = setLanguage;
  window.getLanguage = getLanguage;
  window.setExam = setSelectedExam;
  window.getExam = getSelectedExam;
  window.getExamCode = getSelectedExamCode;
}
