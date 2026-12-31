// App Shell: Navigation Menu, Collapsible Sidebar, and Topbar

import { icon } from '../utils/icons';
import { NavGroup, User } from '../types';
import { REVISION_QUEUE } from '../features/student/studentData';
import { t, tp, getLanguage } from '../utils/i18n';
import { getSelectedExam, getExamMetadata, ExamSelection } from '../services/examService';
import { escapeHtml } from '../utils/sanitize';
import { getConnectivityState, getConnectivityBannerInfo } from '../services/connectivityService';

export const NAV: Record<'student' | 'teacher', NavGroup[]> = {
  student: [
    {
      group: 'Home',
      items: [
        { id: 'student/dashboard', label: 'Home', icon: 'home' },
      ],
    },
    {
      group: 'Learn',
      items: [
        { id: 'student/learning', label: 'My Learning', icon: 'book' },
        { id: 'student/concept-lab', label: 'Understand a Concept', icon: 'sparkles' },
      ],
    },
    {
      group: 'Practice',
      items: [
        { id: 'student/practice', label: 'Practice for You', icon: 'target' },
        { id: 'student/checkpoints', label: 'Check Your Understanding', icon: 'check' },
        { id: 'student/mistakes', label: 'Mistake Notebook', icon: 'edit' },
      ],
    },
    {
      group: 'Revise',
      items: [
        { id: 'student/revision', label: 'Your Revision Plan', icon: 'refresh' },
      ],
    },
    {
      group: 'Exams',
      items: [
        { id: 'student/pyqs', label: 'Previous-Year Papers', icon: 'file' },
        { id: 'student/assessments', label: 'Online Mock Tests', icon: 'clipboard' },
      ],
    },
    {
      group: 'Progress & Profile',
      items: [
        { id: 'student/analytics', label: 'Your Learning Progress', icon: 'chart' },
        { id: 'student/knowledge', label: 'Topic Progress', icon: 'brain' },
        { id: 'student/profile', label: 'Profile', icon: 'users' },
        { id: 'student/settings', label: 'Settings', icon: 'cog' },
      ],
    },
  ],

  teacher: [
    {
      group: 'Workspace',
      items: [
        { id: 'teacher/dashboard', label: 'Home', icon: 'home' },
        { id: 'teacher/classes', label: 'Classes', icon: 'graduation' },
        { id: 'teacher/students', label: 'Students', icon: 'users' },
      ],
    },
    {
      group: 'Academic',
      items: [
        { id: 'teacher/assessments', label: 'Assessments', icon: 'clipboard' },
        { id: 'teacher/review', label: 'Question Review', icon: 'check' },
        { id: 'teacher/analytics', label: 'Progress', icon: 'chart' },
      ],
    },
    {
      group: 'Account',
      items: [
        { id: 'teacher/profile', label: 'Profile', icon: 'users' },
      ],
    },
  ],
};

function getDynamicBadge(id: string, role: string): string | null {
  if (role === 'student' && id === 'student/revision') {
    return REVISION_QUEUE.length > 0 ? String(REVISION_QUEUE.length) : null;
  }
  return null;
}

export const CRUMBS: Record<string, string[]> = {
  'review1': ['Review 1 Showcase'],
  'student/dashboard': ['Home'],
  'student/checkpoints': ['Learn', 'Knowledge Checkpoints'],
  'student/learning': ['Learn', 'Learn by Chapter'],
  'student/concept-lab': ['Learn', 'Concept Lab'],
  'student/practice': ['Practice & Exams', 'Practice MCQs'],
  'student/pyqs': ['Practice & Exams', 'Previous-Year Papers'],
  'student/assessments': ['Practice & Exams', 'Mock Tests'],
  'student/analytics': ['My Intelligence', 'Knowledge DNA & Analytics'],
  'student/mistakes': ['My Intelligence', 'Mistake Notebook'],
  'student/revision': ['Revision', 'Revision Planner'],
  'student/achievements': ['My Intelligence', 'Achievements'],
  'student/missions': ['Learn', 'Daily Missions'],
  'student/constellation': ['My Intelligence', 'Knowledge Constellation'],
  'student/boss-battle': ['Practice & Exams', 'Misconception Battle'],
  'student/memory-guardian': ['Revision', 'Memory Guardian'],
  'student/timeline': ['My Intelligence', 'Growth Timeline'],
  'student/subjects': ['Learn', 'Subjects'],
  'student/knowledge': ['My Intelligence', 'Topic Readiness'],
  'student/skills': ['Insights', 'Skill Mastery'],
  'student/weak': ['Insights', 'Weak Areas'],
  'student/materials': ['Academic', 'Study Materials'],
  'student/notes': ['Academic', 'Notes'],
  'student/assignments': ['Academic', 'Assignments'],
  'student/exams': ['Academic', 'Exams'],
  'student/timetable': ['Academic', 'Timetable'],
  'student/notifications': ['Support', 'Notifications'],
  'student/help': ['Support', 'Help & Support'],
  'student/profile': ['Support', 'Profile'],
  'student/settings': ['Support', 'Settings'],
  'teacher/dashboard': ['Dashboard'],
  'teacher/classes': ['My Classes'],
  'teacher/students': ['Students'],
  'teacher/subjects': ['Subjects'],
  'teacher/assessments': ['Assessments'],
  'teacher/assignments': ['Assignments'],
  'teacher/attendance': ['Attendance'],
  'teacher/content': ['Content'],
  'teacher/analytics': ['Analytics'],
  'teacher/revision': ['Insights', 'Revision Insights'],
  'teacher/notifications': ['Notifications'],
  'teacher/profile': ['Profile'],
  'teacher/review': ['Teaching', 'Question Review'],
};

export const SIDEBAR_COLLAPSED_STORAGE_KEY = 'edunavika_sidebar_collapsed';

export const NAV_GROUPS_STORAGE_KEY = 'edunavika_nav_groups_collapsed';

export function getCollapsedNavGroups(): Record<string, boolean> {
  try {
    const raw = typeof localStorage !== 'undefined' ? localStorage.getItem(NAV_GROUPS_STORAGE_KEY) : null;
    return raw ? (JSON.parse(raw) as Record<string, boolean>) : {};
  } catch {
    return {};
  }
}

export function setNavGroupCollapsed(groupId: string, collapsed: boolean): void {
  try {
    if (typeof localStorage === 'undefined') return;
    const current = getCollapsedNavGroups();
    current[groupId] = collapsed;
    localStorage.setItem(NAV_GROUPS_STORAGE_KEY, JSON.stringify(current));
  } catch {
    // Ignore storage errors
  }
}

export function getSidebarCollapsed(): boolean {
  try {
    return typeof localStorage !== 'undefined' && localStorage.getItem(SIDEBAR_COLLAPSED_STORAGE_KEY) === '1';
  } catch {
    return false;
  }
}

export function setSidebarCollapsed(collapsed: boolean): void {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(SIDEBAR_COLLAPSED_STORAGE_KEY, collapsed ? '1' : '0');
    }
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

export function renderAppShell(user: User, currentRoute: string, pageHtml: string): string {
  const rawRole = String(user.role || 'student').toLowerCase();
  const role: 'student' | 'teacher' = rawRole === 'student' ? 'student' : 'teacher';
  const groups =
    rawRole === 'reviewer'
      ? [{ group: 'Academic Review', items: [{ id: 'teacher/review', label: 'Question Review', icon: 'check' }] }]
      : rawRole === 'admin'
      ? [
          ...NAV.teacher,
          { group: 'System', items: [{ id: 'teacher/research-adaptive', label: 'Research & Diagnostics', icon: 'chart' }] },
        ]
      : NAV[role] || NAV.student;
  const crumbs = CRUMBS[currentRoute] || ['Dashboard'];

  const crumbHtml = crumbs.length
    ? crumbs
        .map((c, i) =>
          i === crumbs.length - 1
            ? `<b>${escapeHtml(tp(c))}</b>`
            : `<span>${escapeHtml(tp(c))}</span><span class="sep">&rsaquo;</span>`
        )
        .join('')
    : `<b>${escapeHtml(tp('Dashboard'))}</b>`;

  const currentLang = getLanguage();
  let currentExam: ExamSelection = 'GENERAL';
  try {
    currentExam = getSelectedExam();
  } catch {
    currentExam = 'GENERAL';
  }
  const examMeta = getExamMetadata(currentExam);
  const needsProfileCorrection = role === 'student' && user.grade_number !== 11 && user.grade_number !== 12;
  const activeGroups = groups;
  const isSidebarCollapsed = getSidebarCollapsed();

  const collapsedGroups = getCollapsedNavGroups();
  const navHtml = activeGroups
    .map(g => {
      const groupId = g.group.toLowerCase().replace(/[^a-z]/g, '');
      const groupKey = `nav.group.${groupId}`;
      const groupTitle = t(groupKey, g.group);
      const hasActiveChild = g.items.some(it => it.id === currentRoute);
      const isExpandable = g.items.length > 1;
      const isGroupCollapsed = isExpandable && !hasActiveChild && Boolean(collapsedGroups[groupId]);
      return `
    <div class="nav-group${isGroupCollapsed ? ' is-collapsed' : ''}" data-group-id="${groupId}">
      ${
        isExpandable
          ? `<button type="button" class="nav-title nav-group-toggle" data-nav-group="${groupId}" aria-expanded="${!isGroupCollapsed}">
               <span>${escapeHtml(groupTitle)}</span>
               <svg class="ic ic-xs nav-group-chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 9l6 6 6-6"/></svg>
             </button>`
          : `<div class="nav-title">${escapeHtml(groupTitle)}</div>`
      }
      <div class="nav-group-items">
      ${g.items
        .map(it => {
          const badge = getDynamicBadge(it.id, role);
          const itemKey = `nav.${it.id.split('/')[1]}`;
          const itemLabel = t(itemKey, it.label);
          const active = currentRoute === it.id;
          return `
        <div class="nav-item ${active ? 'on' : ''}" data-go="${it.id}" role="button" tabindex="0" ${active ? 'aria-current="page"' : ''} title="${escapeHtml(itemLabel)}">
          ${icon(it.icon)}<span class="lbl">${escapeHtml(itemLabel)}</span>
          ${badge ? `<span class="bdg">${badge}</span>` : ''}
          <span class="tip" aria-hidden="true">${escapeHtml(itemLabel)}</span>
        </div>`;
        })
        .join('')}
      </div>
    </div>`;
    })
    .join('');

  return `
<div id="app" class="app">
  <a href="#main" class="skip-link">${escapeHtml(t('shell.skipToMain', 'Skip to main content'))}</a>
  <aside class="sidebar${isSidebarCollapsed ? ' collapsed' : ''}" id="sidebar" aria-label="Primary navigation">
    <div class="side-head">
      <div class="side-mark">E</div>
      <div class="side-brand">
        <b>EduNavika</b>
        <span style="font-size:10px;color:var(--text-3);font-weight:600;letter-spacing:.02em">${escapeHtml(t('shell.platformSubtitle', 'Adaptive Learning Platform'))}</span>
      </div>
      <button class="side-toggle" id="btnToggleSidebar" title="${isSidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}" aria-label="${isSidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}" aria-expanded="${!isSidebarCollapsed}">
        <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg>
      </button>
      <button class="side-close-mobile" id="btnCloseSidebar" type="button" title="Close navigation menu" aria-label="Close navigation menu">
        <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
      </button>
    </div>
    <nav class="side-nav" id="sideNav">${navHtml}</nav>
    <div class="side-foot">
      <div class="av" id="sideAvatar">${escapeHtml(user.initials || 'U')}</div>
      <div class="info"><b id="sideName">${escapeHtml(user.full_name)}</b><span id="sideMeta">${escapeHtml(role === 'student' ? (needsProfileCorrection ? t('shell.setupRequired', 'Setup Required') : user.grade || t('shell.class1112', 'Class 11–12')) : t('shell.faculty', 'Faculty'))} &middot; ${role === 'student' ? examMeta.shortLabel : escapeHtml(user.section || t('shell.science', 'Science'))}</span></div>
    </div>
  </aside>
  <div class="sidebar-backdrop" id="sidebarBackdrop" aria-hidden="true"></div>

  <div class="content">
    <header class="topbar">
      <div class="tb-left">
        <button class="tb-burger" id="btnBurger" aria-label="Toggle navigation menu">
          <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>
        </button>
        <div class="crumb" id="crumb">${crumbHtml}</div>
      </div>
      <div class="tb-search" id="tbSearchWrap">
        <svg class="ic ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/></svg>
        <input placeholder="${t('shell.search')}" id="globalSearch" aria-label="Search curriculum topics" autocomplete="off" spellcheck="false">
        <button id="globalSearchClear" class="search-clear-btn" style="display:none;background:none;border:none;cursor:pointer;padding:0 4px;color:var(--text-3);align-items:center;" title="Clear search" aria-label="Clear search">
          <svg class="ic ic-xs" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
        </button>
        <span class="kbd" id="globalSearchKbd">&#8984;K</span>
        <div id="searchResultsDropdown" class="search-dropdown hide" role="listbox"></div>
      </div>
      <div class="tb-right">
        <div class="tb-exam-wrap" style="display:inline-flex;align-items:center;margin-right:4px">
          ${needsProfileCorrection ? `
          <button type="button" class="btn btn-xs btn-outline" data-go="onboarding" style="border-radius:12px;border-color:#d97706;color:#92400e">Select Std 11/12</button>
          ` : `
          <select id="topbarExamSelect" aria-label="Target Examination Scope" class="input select" style="padding:4px 8px;font-size:11.5px;font-weight:700;border-radius:12px;background:var(--bg-2);border:1px solid var(--border-2);cursor:pointer;color:var(--text)" onchange="window.setExam ? window.setExam(this.value) : null" title="Target Examination">
            <option value="GENERAL" ${currentExam === 'GENERAL' ? 'selected' : ''}>General Science (11–12)</option>
            <option value="JEE_MAIN" ${currentExam === 'JEE_MAIN' ? 'selected' : ''}>JEE Main (PCM)</option>
            <option value="JEE_ADVANCED" ${currentExam === 'JEE_ADVANCED' ? 'selected' : ''}>JEE Advanced (PCM)</option>
            <option value="NEET_UG" ${currentExam === 'NEET_UG' ? 'selected' : ''}>NEET UG (PCB)</option>
          </select>
          `}
        </div>

        <div class="tb-lang-wrap" style="display:inline-flex;align-items:center;margin-right:4px">
          <select id="topbarLangSelect" aria-label="Interface Language" class="input select" style="padding:4px 8px;font-size:11.5px;font-weight:700;border-radius:12px;background:var(--bg-2);border:1px solid var(--border-2);cursor:pointer;color:var(--text)" onchange="window.setLanguage ? window.setLanguage(this.value) : null" title="Change Language">
            <option value="en" ${currentLang === 'en' ? 'selected' : ''}>English</option>
            <option value="gu" ${currentLang === 'gu' ? 'selected' : ''}>ગુજરાતી</option>
            <option value="hi" ${currentLang === 'hi' ? 'selected' : ''}>हिन्दी</option>
          </select>
        </div>

        <button class="tb-ai" id="btnAIPulse" onclick="window.openAIPanel ? window.openAIPanel() : null" aria-label="Open AI Tutor panel">
          <span class="pulse"></span>
          <svg class="ic ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.8 4.7L18.5 9.5 13.8 11.3 12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/></svg>
          <span>${t('shell.askAi')}</span>
        </button>
        <button class="tb-icon" data-go="${role}/notifications" title="Notifications" aria-label="Notifications">
          <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 8-3 8h18s-3-1-3-8"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg>
        </button>
        <button class="tb-profile" data-go="${role}/profile" title="View Profile" aria-label="View Profile">
          <div class="av sm" id="topAvatar">${escapeHtml(user.initials || 'U')}</div>
          <div class="who"><b id="topName">${escapeHtml(user.full_name)}</b><span id="topMeta">${escapeHtml(role === 'student' ? (needsProfileCorrection ? 'Select Std 11/12' : user.grade || 'Class 11–12') : 'Faculty')} &middot; ${escapeHtml(user.section || 'Science')}</span></div>
          <svg class="ic ic-sm" style="color:var(--text-4)" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 9l6 6 6-6"/></svg>
        </button>
        <button class="tb-icon" id="btnAppLogout" title="Sign out" aria-label="Sign out" style="color:var(--coral,#ef4444);cursor:pointer">
          <svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
        </button>
      </div>
    </header>
    ${(() => {
      const info = getConnectivityBannerInfo(getConnectivityState());
      return `<div id="connectivityBanner" class="connectivity-banner ${info.visible ? `is-${info.tone}` : 'hide'}" role="status" aria-live="polite">
        <span id="connectivityBannerText">${escapeHtml(info.message)}</span>
        ${info.showRetry ? `<button type="button" class="btn btn-xs btn-outline" id="btnRetryConnectivity">Retry Connection</button>` : ''}
      </div>`;
    })()}

    <main class="main edu-fade-in" id="main" tabindex="-1">${pageHtml}</main>
    ${role === 'student' ? `
    <nav class="mobile-bottom-nav" aria-label="Quick mobile navigation">
      <button type="button" class="mobile-nav-item ${currentRoute === 'student/dashboard' ? 'on' : ''}" data-go="student/dashboard" aria-label="${escapeHtml(t('mobile.home', 'Home'))}">
        ${icon('home')}<span>${escapeHtml(t('mobile.home', 'Home'))}</span>
      </button>
      <button type="button" class="mobile-nav-item ${['student/learning', 'student/concept-lab', 'student/checkpoints', 'student/subjects'].includes(currentRoute) ? 'on' : ''}" data-go="student/learning" aria-label="${escapeHtml(t('mobile.learn', 'Learn'))}">
        ${icon('book')}<span>${escapeHtml(t('mobile.learn', 'Learn'))}</span>
      </button>
      <button type="button" class="mobile-nav-item ${['student/practice', 'student/pyqs', 'student/assessments', 'student/exams', 'student/checkpoints', 'student/mistakes'].includes(currentRoute) ? 'on' : ''}" data-go="student/practice" aria-label="${escapeHtml(t('mobile.practice', 'Practice'))}">
        ${icon('target')}<span>${escapeHtml(t('mobile.practice', 'Practice'))}</span>
      </button>
      <button type="button" class="mobile-nav-item ${currentRoute === 'student/revision' ? 'on' : ''}" data-go="student/revision" aria-label="${escapeHtml(t('mobile.revise', 'Revise'))}">
        ${icon('refresh')}<span>${escapeHtml(t('mobile.revise', 'Revise'))}</span>
      </button>
      <button type="button" class="mobile-nav-item ${['student/analytics', 'student/knowledge', 'student/profile', 'student/settings'].includes(currentRoute) ? 'on' : ''}" data-go="student/analytics" aria-label="${escapeHtml(t('mobile.more', 'More'))}">
        ${icon('chart')}<span>${escapeHtml(t('mobile.more', 'More'))}</span>
      </button>
    </nav>` : ''}
  </div>
</div>`;
}
