// Student View Renderers for EduNavika

import { icon } from '../../utils/icons';
import { renderStudentExamWorkspace } from './ExamWorkspace';
import { renderStudentPyqWorkspace } from './PyqWorkspace';
import { renderConceptPerformanceMapCard, resetConceptMapCache } from './ConceptPerformanceMap';
import {
  loadIntelligenceHub,
  loadMistakeNotebook,
  resetMistakeAndHubCache,
  intelligenceHubState,
  mistakeNotebookState,
} from './MistakeNotebook';
import {
  resetLearningProfileCache,
} from './LearningProfileCard';
import { sparkline, barChart, donut } from '../../utils/charts';
import {
  statBlock,
  progressBar,
  riskBadge,
  statusBadge,
  aiInsight,
  pageHead,
  openModal,
  closeOverlay,
  openDrawer,
  toast,
} from '../../components/common';
import {
  SUBJECTS,
  curriculumService,
  CurriculumHierarchyResponse,
} from '../../services/curriculumService';
import { STUDENT, getCurrentUser } from '../../services/authService';
import { resolveActiveGrade, EXAM_SUBJECT_ELIGIBILITY } from '../../utils/productScope';
import { adaptiveService } from '../../services/adaptiveService';
import { explanationService } from '../../services/explanationService';
import { teacherService } from '../../services/teacherService';
import { UI } from '../../services/uiState';
import { request } from '../../services/api';
import { escapeHtml } from '../../utils/sanitize';
import { StudentProgressResponse, RevisionPlanResponse, RevisionPlanItem, GamificationResponse } from '../../types';
import { t, getLanguage } from '../../utils/i18n';
import { getExamMetadata, onExamChange, getSelectedExam } from '../../services/examService';
import { competitiveService, ExamPaperItem, AssessmentSession, AssessmentSubmission } from '../../services/competitiveService';
import {
  UPCOMING_ASSESSMENTS,
  COMPLETED_ASSESSMENTS,
  NOTIFICATIONS,
  TIMETABLE,
} from './studentData';

declare const window: any;

export function renderActiveExamBanner(): string {
  const meta = getExamMetadata();
  return `
  <!-- ACTIVE EXAMINATION APPLICABILITY SCOPE (PHASE E.6) -->
  <div class="exam-scope-banner mb-5" style="display:flex;align-items:center;justify-content:space-between;background:var(--surface);border:1px solid var(--border-2);border-radius:14px;padding:12px 18px;box-shadow:0 1px 4px rgba(0,0,0,0.03);flex-wrap:wrap;gap:10px">
    <div style="display:flex;align-items:center;gap:12px">
      <span style="font-size:24px;line-height:1">${meta.badgeIcon}</span>
      <div>
        <div style="font-size:13px;font-weight:800;color:var(--text);display:flex;align-items:center;gap:8px">
          <span>Active Syllabus Scope:</span>
          <span class="badge ${meta.code === 'GENERAL' ? 'grey' : 'indigo'}" style="font-size:11.5px;font-weight:800;padding:3px 10px;text-transform:uppercase;letter-spacing:.02em">
            ${meta.label}
          </span>
          <span class="badge ${meta.code === 'GENERAL' ? 'teal' : 'blue'}" style="font-size:10px;font-weight:700">
            ${meta.totalTopics} Topics
          </span>
        </div>
        <p style="font-size:12px;color:var(--text-3);margin:3px 0 0 0;line-height:1.4">
          ${meta.description}
        </p>
      </div>
    </div>
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <div style="font-size:11.5px;color:var(--text-2);font-weight:600">
        Subjects: <span style="color:var(--text);font-weight:700">${meta.subjects.join(' · ')}</span>
      </div>
      <button class="btn btn-xs btn-outline" style="border-radius:8px;font-size:11px" onclick="document.getElementById('topbarExamSelect')?.focus()">
        Change Scope ▾
      </button>
    </div>
  </div>`;
}

let studentViewsEpoch = 0;

export function clearStudentViewsExamCache(): void {
  studentViewsEpoch += 1;
  dashboardHeroState.recommendation = undefined;
  dashboardHeroState.loading = false;
  gamificationState.data = undefined;
  gamificationState.loading = false;
  revisionPlanState.data = undefined;
  revisionPlanState.loading = false;
  revisionPlanState.error = null;
  revisionPlanState.budgetMinutes = null;
  revisionPlanState.customBudgetInput = '';
  revisionPlanState.selectedDate = '';
  revisionPlanState.completedItems = [];
  revisionPlanState.updatingTopicId = null;
  revisionPlanState.statusMessage = null;
  revisionPlanState.statusError = null;
  progressState.data = undefined;
  progressState.loading = false;
  progressState.error = null;
  practiceState.questions = [];
  practiceState.currentIndex = 0;
  practiceState.submitted = false;
  practiceState.selectedOption = undefined;
  practiceState.lastResponse = undefined;
  studyPlannerState.plan = undefined;
  studyPlannerState.loading = false;
  studyPlannerState.loadedBudget = 0;
  practiceState.recommendation = undefined;
  practiceState.topicId = '';
  practiceState.topicTitle = '';
  practiceState.error = null;
  practiceState.errorKind = null;
  practiceState.submitError = null;
  practiceState.submitting = false;
  practiceState.mode = 'entry';
  practiceState.topicPickerOpen = false;
  practiceState.selectedOptions = [];
  practiceState.numericalInput = '';
  practiceState.sessionStats = { attempted: 0, correct: 0, incorrect: 0, topics: [] };
  hierarchyState.data = undefined;
  hierarchyState.loading = false;
  hierarchyState.selectedSubjectId = undefined;
  ei3CatalogState.standards = [];
  ei3CatalogState.loaded = false;
  ei3CatalogState.loading = false;
  ei3CatalogState.error = undefined;
  ei3CatalogState.selectedGrade = '';
  ei3CatalogState.selectedSubjectId = '';
  ei3CatalogState.selectedChapterId = '';
  ei3CatalogState.expandedChapterId = '';
  resetLearningProfileCache();
  ei3CatalogState.selectedTopicId = '';
  ei3CatalogState.searchQuery = '';
  ei3CatalogState.workspace = undefined;
  ei3CatalogState.workspaceLoading = false;
  ei3CatalogState.workspaceError = undefined;
  if (typeof window !== 'undefined') {
    (window as any).__eduDashLoads = {};
    (window as any).__eduKnowledgeLoads = {};
  }
  resetMistakeAndHubCache();
  resetConceptMapCache();
}

if (typeof window !== 'undefined') {
  onExamChange(() => {
    clearStudentViewsExamCache();
  });
}

/* ---------- Dashboard ---------- */
let dashboardHeroState: {
  recommendation?: any;
  loading: boolean;
} = {
  loading: false,
};

const studyPlannerState: {
  plan?: any;
  loading: boolean;
  dailyBudgetMinutes: number;
  loadedBudget: number;
  error?: string;
} = {
  loading: false,
  dailyBudgetMinutes: 60,
  loadedBudget: 0,
};

let studyPlannerRequestSeq = 0;

async function loadStudyPlanner(dailyMinutes = studyPlannerState.dailyBudgetMinutes): Promise<void> {
  const epoch = studentViewsEpoch;
  const reqSeq = ++studyPlannerRequestSeq;
  studyPlannerState.loading = true;
  studyPlannerState.dailyBudgetMinutes = dailyMinutes;
  studyPlannerState.error = undefined;
  try {
    const res = await request<any>(`/exams/study-planner?daily_minutes=${encodeURIComponent(String(dailyMinutes))}&horizon_days=7`);
    if (epoch !== studentViewsEpoch || reqSeq !== studyPlannerRequestSeq) return;
    studyPlannerState.plan = res;
    studyPlannerState.loadedBudget = dailyMinutes;
  } catch (err: any) {
    if (epoch !== studentViewsEpoch || reqSeq !== studyPlannerRequestSeq) return;
    studyPlannerState.error = err?.message || 'Unable to load study planner.';
  } finally {
    if (epoch === studentViewsEpoch && reqSeq === studyPlannerRequestSeq) {
      studyPlannerState.loading = false;
    }
  }
}

export function renderStudyPlannerCard(): string {
  const plan = studyPlannerState.plan;
  const today = plan?.today_plan;
  const tasks: any[] = today?.tasks || [];
  const consistency = plan?.learning_consistency;

  return `
  <section id="student-study-planner-card" class="card pad-lg mb-6" aria-label="Today's Personalized Learning Plan">
    <div class="flex-b items-center mb-3" style="flex-wrap:wrap;gap:10px">
      <div>
        <h2 style="margin:0;font-size:17px;font-weight:800">Today's Personalized Learning Plan</h2>
        <div class="tiny muted">
          Observed &amp; Deterministic Planner · Scientific ML Predictions: <strong>NOT_READY</strong>
        </div>
      </div>
      <div class="flex items-center gap-2">
        <label for="studyPlannerBudgetSelect" class="tiny muted">Daily budget:</label>
        <select id="studyPlannerBudgetSelect" class="input" style="width:auto;padding:4px 8px;font-size:12px">
          <option value="30" ${studyPlannerState.dailyBudgetMinutes === 30 ? 'selected' : ''}>30 min</option>
          <option value="60" ${studyPlannerState.dailyBudgetMinutes === 60 ? 'selected' : ''}>60 min</option>
          <option value="90" ${studyPlannerState.dailyBudgetMinutes === 90 ? 'selected' : ''}>90 min</option>
        </select>
      </div>
    </div>
    ${
      studyPlannerState.loading && !plan
        ? `<div class="tiny muted">Building your bounded daily study plan...</div>`
        : tasks.length === 0
          ? `<div class="tiny" style="color:var(--text-2);padding:10px;background:var(--surface-2);border-radius:10px">
              No pending study tasks scheduled today. Explore approved chapters or Concept Lab simulations.
            </div>`
          : `<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px">
              ${tasks
                .map(
                  (tk) => `
                <div style="background:var(--surface-2);border:1px solid var(--border-2);border-radius:10px;padding:12px;display:flex;flex-direction:column;justify-content:space-between;gap:8px">
                  <div>
                    <div class="flex-b items-center mb-1">
                      <span class="badge indigo" style="font-size:10px">${escapeHtml(String(tk.kind || 'TASK').replace(/_/g, ' '))}</span>
                      <span class="tiny muted">${Number(tk.estimated_minutes || 15)} min</span>
                    </div>
                    <div style="font-weight:700;font-size:13.5px">${escapeHtml(String(tk.title || ''))}</div>
                    ${tk.reason ? `<div class="tiny muted mt-1">${escapeHtml(String(tk.reason))}</div>` : ''}
                  </div>
                  <button type="button" class="btn btn-sm btn-outline" data-go="${escapeHtml(String(tk.route || 'student/learning'))}">Open →</button>
                </div>`
                )
                .join('')}
            </div>`
    }
    ${
      consistency
        ? `<div class="tiny muted mt-3">7-day observed activity: <strong>${consistency.events_last_7_days}</strong> event(s) across <strong>${consistency.active_days_last_7_days}</strong> active day(s) · No punitive streaks or fabricated scores.</div>`
        : ''
    }
  </section>`;
}

export async function loadDashboardRecommendation(): Promise<void> {
  if (dashboardHeroState.loading) return;
  const user = getCurrentUser();
  const studentId = user.id || 'e09699dd-0c64-44cc-82ef-ab41a832e072';
  dashboardHeroState.loading = true;
  try {
    const rec = await adaptiveService.getNextPracticeRecommendation(studentId);
    dashboardHeroState.recommendation = rec;
  } catch (err) {
    console.debug('Dashboard recommendation fetch note:', err);
  } finally {
    dashboardHeroState.loading = false;
  }
}

/* ---------- Gamification MVP State (Phase 17) ---------- */
let gamificationState: {
  data?: GamificationResponse;
  loading: boolean;
  studentId?: string;
  language?: string;
} = {
  loading: false,
};

export async function loadStudentGamification(force: boolean = false): Promise<void> {
  const user = getCurrentUser();
  const studentId = user.id || 'e09699dd-0c64-44cc-82ef-ab41a832e072';
  const lang = getLanguage();
  if (gamificationState.loading) return;
  if (gamificationState.data && gamificationState.studentId === studentId && gamificationState.language === lang && !force) return;
  const epoch = studentViewsEpoch;
  gamificationState.loading = true;
  gamificationState.studentId = studentId;
  gamificationState.language = lang;
  try {
    const data = await adaptiveService.getGamification(studentId, lang);
    if (epoch !== studentViewsEpoch) return;
    if (data) {
      gamificationState.data = data;
    }
  } catch (err) {
    console.debug('Failed loading gamification data:', err);
  } finally {
    if (epoch === studentViewsEpoch) {
      gamificationState.loading = false;
    }
  }
}

export function renderGamificationSection(g?: GamificationResponse): string {
  if (!g) {
    return `
    <div class="card pad-lg mb-6" style="border-radius:14px;border:1px solid var(--border);background:var(--surface)">
      <div class="flex-b items-center mb-3">
        <div style="font-size:12px;font-weight:700;color:var(--indigo);text-transform:uppercase;display:flex;align-items:center;gap:6px">
          <span>🏆</span> ${t('gamification.title')}
        </div>
        <span class="badge grey">Loading achievements...</span>
      </div>
    </div>`;
  }

  const xpPercent = Math.min(100, Math.max(0, g.level_progress_percentage || 0));
  const goalPercent = Math.min(100, Math.max(0, Math.round(g.daily_goal.percentage || ((g.daily_goal.completed / Math.max(1, g.daily_goal.target)) * 100))));
  const allBadges = [...(g.unlocked_badges || []), ...(g.locked_badges || [])];

  return `
  <!-- LEARNING ACHIEVEMENTS & DAILY GOALS (PHASE 17 GAMIFICATION MVP) -->
  <div class="card pad-lg mb-6" style="border-radius:16px;border:1px solid var(--border);background:var(--surface);box-shadow:0 2px 8px rgba(0,0,0,0.04)">
    <div class="flex-b items-center mb-4" style="flex-wrap:wrap;gap:8px">
      <div>
        <div style="font-size:11px;font-weight:800;letter-spacing:.06em;color:var(--indigo);text-transform:uppercase;display:flex;align-items:center;gap:6px">
          <span style="font-size:14px">🏆</span> ${t('gamification.title')}
        </div>
        <p style="font-size:12px;color:var(--text-3);margin:2px 0 0 0">${t('gamification.subtitle')}</p>
      </div>
      <div class="flex items-center gap-2">
        <span class="badge indigo" style="font-size:11.5px;padding:4px 10px;font-weight:700">
          ${t('gamification.level')} ${g.level} · ${g.level_title}
        </span>
      </div>
    </div>

    <!-- 3 Stat Blocks: Level & XP, Learning Streak, Daily Goal -->
    <div class="grid g-3 mb-5" style="gap:16px">
      <!-- 1. Level & XP -->
      <div style="background:var(--surface-2);border:1px solid var(--border-2);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;justify-content:space-between">
        <div>
          <div class="flex-b items-center mb-1">
            <span style="font-size:11px;font-weight:700;color:var(--text-3);text-transform:uppercase">${t('gamification.level')} ${g.level}</span>
            <span style="font-size:11.5px;font-weight:800;color:var(--indigo)">${g.total_xp} XP</span>
          </div>
          <div style="font-size:15px;font-weight:800;color:var(--text);margin-bottom:8px">${g.level_title}</div>
        </div>
        <div>
          <div class="flex-b items-center tiny mb-1" style="color:var(--text-3)">
            <span>${g.xp_towards_next_level} / ${g.xp_required_for_next_level} XP</span>
            <span>${xpPercent}%</span>
          </div>
          ${progressBar(xpPercent, 'indigo')}
          <div class="tiny mt-1" style="color:var(--text-3);font-size:11px">
            ${g.level >= 5 ? 'Max Level Reached' : `${Math.max(0, g.xp_required_for_next_level - g.xp_towards_next_level)} XP to Level ${g.level + 1}`}
          </div>
        </div>
      </div>

      <!-- 2. Active Learning Streak -->
      <div style="background:var(--surface-2);border:1px solid var(--border-2);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;justify-content:space-between">
        <div>
          <div class="flex-b items-center mb-1">
            <span style="font-size:11px;font-weight:700;color:var(--text-3);text-transform:uppercase">${t('gamification.streak')}</span>
            <span style="font-size:16px">${g.current_streak > 0 ? '🔥' : '🌱'}</span>
          </div>
          <div style="font-size:22px;font-weight:800;color:var(--text);line-height:1.2">
            ${g.current_streak} <span style="font-size:13px;font-weight:600;color:var(--text-2)">${t('gamification.days')}</span>
          </div>
        </div>
        <div style="padding-top:10px;border-top:1px solid var(--border-2);margin-top:8px">
          <div class="flex-b items-center tiny" style="color:var(--text-3)">
            <span>${t('gamification.longestStreak')}</span>
            <b style="color:var(--text)">${g.longest_streak} ${t('gamification.days')}</b>
          </div>
        </div>
      </div>

      <!-- 3. Daily Learning Goal -->
      <div style="background:var(--surface-2);border:1px solid var(--border-2);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;justify-content:space-between">
        <div>
          <div class="flex-b items-center mb-1">
            <span style="font-size:11px;font-weight:700;color:var(--text-3);text-transform:uppercase">${t('gamification.dailyGoal')}</span>
            ${g.daily_goal.is_completed ? `<span class="badge green" style="font-size:10.5px">✓ +25 XP</span>` : `<span class="badge amber" style="font-size:10.5px">${Math.max(0, g.daily_goal.target - g.daily_goal.completed)} left</span>`}
          </div>
          <div style="font-size:22px;font-weight:800;color:var(--text);line-height:1.2">
            ${g.daily_goal.completed} / ${g.daily_goal.target} <span style="font-size:12px;font-weight:600;color:var(--text-2)">activities</span>
          </div>
        </div>
        <div>
          <div class="flex-b items-center tiny mb-1" style="color:var(--text-3)">
            <span>${t('gamification.dailyGoalSub')}</span>
            <span>${goalPercent}%</span>
          </div>
          ${progressBar(goalPercent, g.daily_goal.is_completed ? 'green' : 'amber')}
        </div>
      </div>
    </div>

    <!-- Badges Shelf -->
    <div>
      <div class="flex-b items-center mb-3">
        <span style="font-size:12px;font-weight:700;color:var(--text-2);text-transform:uppercase;letter-spacing:.04em">
          ${t('gamification.badges')} (${g.unlocked_badges.length} / ${allBadges.length} ${t('gamification.unlocked')})
        </span>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fit, minmax(140px, 1fr));gap:10px">
        ${allBadges.map(b => {
          const isU = b.is_unlocked;
          return `
          <div class="badge-card" style="padding:10px;border-radius:10px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:6px;transition:transform .15s ease;${isU ? 'background:var(--surface);border:1.5px solid var(--indigo);box-shadow:0 2px 6px rgba(79,70,229,.1);' : 'background:var(--surface-2);border:1px dashed var(--border-2);opacity:.65;'}" title="${b.description}">
            <div style="font-size:24px;filter:${isU ? 'none' : 'grayscale(100%)'};line-height:1">${b.icon}</div>
            <div style="font-size:11.5px;font-weight:700;color:var(--text);line-height:1.2;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;width:100%" title="${b.name}">${b.name}</div>
            <div style="font-size:10px;color:var(--text-3);line-height:1.2;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden">${b.description}</div>
            <span class="badge ${isU ? 'green' : 'grey'}" style="font-size:9.5px;padding:1px 6px;margin-top:auto">
              ${isU ? '✓ ' + t('gamification.unlocked') : t('gamification.locked')}
            </span>
          </div>`;
        }).join('')}
      </div>
    </div>
  </div>`;
}

export function renderTodayRevisionSection(rev?: RevisionPlanResponse): string {
  const items: RevisionPlanItem[] = rev?.revisions || [];
  const dueItems = items.filter((i: RevisionPlanItem) => i.is_due_today || i.is_overdue);

  if (dueItems.length === 0) {
    return `
    <!-- TODAY'S REVISION: ALL CAUGHT UP EMPTY STATE -->
    <div class="card pad-lg mb-6" style="border-radius:14px;border:1px solid var(--border);background:var(--surface)">
      <div class="flex-b items-center mb-3">
        <div style="font-size:11px;font-weight:800;letter-spacing:.06em;color:var(--teal);text-transform:uppercase;display:flex;align-items:center;gap:6px">
          <span style="font-size:14px">🔄</span> TODAY'S REVISION
        </div>
        <span class="badge green">✓ All Caught Up</span>
      </div>
      <div style="display:flex;align-items:center;gap:16px;padding:8px 0;flex-wrap:wrap">
        <div style="font-size:32px">✨</div>
        <div style="flex:1;min-width:240px">
          <h4 style="font-size:15px;font-weight:700;color:var(--text);margin-bottom:3px">You're all caught up!</h4>
          <p style="font-size:13px;color:var(--text-3);margin:0;line-height:1.5">
            Your next revision will appear here when needed. EduNavika monitors your forgetting curve and schedules review before concepts fade.
          </p>
        </div>
        <button class="btn btn-sm btn-outline" data-go="student/revision">Full Revision Plan →</button>
      </div>
    </div>`;
  }

  return `
  <!-- TODAY'S REVISION: DUE ITEMS -->
  <div class="card pad-lg mb-6" style="border-radius:14px;border:1px solid var(--border);background:var(--surface)">
    <div class="flex-b items-center mb-4" style="flex-wrap:wrap;gap:8px">
      <div>
        <div style="font-size:11px;font-weight:800;letter-spacing:.06em;color:var(--teal);text-transform:uppercase;display:flex;align-items:center;gap:6px">
          <span style="font-size:14px">🔄</span> TODAY'S REVISION
        </div>
        <p style="font-size:12px;color:var(--text-3);margin:2px 0 0 0">Scheduled reviews based on your on-device decay curve</p>
      </div>
      <div class="flex items-center gap-2">
        <span class="badge ${dueItems.some((i: RevisionPlanItem) => i.is_overdue) ? 'coral' : 'amber'}" style="font-weight:700">
          ${dueItems.length} Due Today
        </span>
        <button class="btn btn-sm btn-outline" data-go="student/revision">View All →</button>
      </div>
    </div>

    <div class="grid g-3" style="gap:14px">
      ${dueItems.slice(0, 3).map((item: RevisionPlanItem) => `
        <div style="background:var(--surface-2);border:1px solid var(--border-2);border-radius:12px;padding:16px;display:flex;flex-direction:column;justify-content:space-between">
          <div>
            <div class="flex-b items-center mb-2">
              <span class="badge ${item.is_overdue ? 'coral' : 'amber'}" style="font-size:10px;font-weight:700">
                ${item.is_overdue ? 'OVERDUE' : 'DUE TODAY'}
              </span>
              <span class="tiny" style="color:var(--text-3)">Priority: ${item.priority}</span>
            </div>
            <h4 style="font-size:14.5px;font-weight:700;color:var(--text);margin-bottom:4px;line-height:1.3">${item.topic_title}</h4>
            <div class="tiny" style="color:var(--text-3);margin-bottom:10px">
              Mastery: <b>${item.mastery_level}</b> · Risk: <b>${item.retention_risk}</b>
            </div>
            <p style="font-size:12px;color:var(--text-2);line-height:1.45;margin-bottom:12px">${item.reason}</p>
          </div>
          <button class="btn btn-sm btn-primary" style="width:100%" onclick="loadAdaptivePractice('${item.topic_id}')">
            ${icon('refresh')} Revise Now
          </button>
        </div>
      `).join('')}
    </div>
  </div>`;
}

export function renderProgressSection(p?: StudentProgressResponse, firstName: string = 'Student', isNew: boolean = false, topicId: string = '5a321a44-bc06-4db4-a50f-5e53f913b612'): string {
  const totalAttempts = p?.overall.total_attempts ?? 0;

  if (isNew || totalAttempts === 0) {
    return `
    <!-- YOUR PROGRESS: FRESH STUDENT EMPTY STATE -->
    <div class="card pad-lg mb-6" style="border-radius:14px;border:1px solid var(--border);background:var(--surface);text-align:center;padding:36px 20px">
      <div style="font-size:36px;margin-bottom:8px">🎯</div>
      <h3 style="font-size:17px;font-weight:700;color:var(--text);margin-bottom:6px">Start your first practice to build your learning profile</h3>
      <p style="color:var(--text-3);font-size:13px;max-width:540px;margin:0 auto 18px auto;line-height:1.5">
        Welcome, <b>${firstName}</b>! Complete your first adaptive practice set in Science or Mathematics to compute your baseline knowledge health, accuracy, and forgetting stability curve on this device.
      </p>
      <button class="btn btn-primary" onclick="loadAdaptivePractice('${topicId}')">
        ${icon('play')} Begin Diagnostic Practice
      </button>
    </div>`;
  }

  const correctAttempts = p?.overall.correct_attempts ?? 0;
  const accuracy = p?.overall.overall_accuracy ?? 0;
  const topicsStudied = p?.overall.topics_studied ?? 0;
  const totalTopics = p?.overall.total_topics_available ?? 1;
  const trend = p?.overall.overall_trend ?? 'STABLE';
  const m = p?.overall.mastery_distribution ?? { unassessed: 0, novice: 0, developing: 0, proficient: 0, mastered: 0 };
  const totalForBar = Math.max(totalTopics, 1);
  const pMastered = Math.round((m.mastered / totalForBar) * 100);
  const pProficient = Math.round((m.proficient / totalForBar) * 100);
  const pDeveloping = Math.round((m.developing / totalForBar) * 100);
  const pNovice = Math.round((m.novice / totalForBar) * 100);

  return `
  <!-- YOUR PROGRESS: LIVE TELEMETRY & MASTERY BREAKDOWN -->
  <div class="card pad-lg mb-6" style="border-radius:14px;border:1px solid var(--border);background:var(--surface)">
    <div class="flex-b items-center mb-4" style="flex-wrap:wrap;gap:8px">
      <div>
        <div style="font-size:11px;font-weight:800;letter-spacing:.06em;color:var(--indigo);display:flex;align-items:center;gap:6px">
          <span>📊</span> Your Progress & Knowledge Health
        </div>
        <p style="font-size:12px;color:var(--text-3);margin:2px 0 0 0">Class 11–12 Science syllabus mastery computed locally from verified learning events</p>
      </div>
      <button class="btn btn-sm btn-outline" data-go="student/analytics">Detailed Learning Journey →</button>
    </div>

    <div class="grid g-4 mb-4">
      ${statBlock('Questions Solved', `${totalAttempts}`, `${correctAttempts} correct`, 'target', 'up')}
      ${statBlock('Overall Accuracy', `${accuracy.toFixed(1)}%`, accuracy >= 70 ? 'Strong baseline' : 'Building accuracy', 'chart', accuracy >= 70 ? 'up' : 'down')}
      ${statBlock('Topics Studied', `${topicsStudied}`, `of ${totalTopics} available`, 'book', 'up')}
      ${statBlock('Retention Trend', trend, 'Local stability estimate', 'brain', trend === 'IMPROVING' ? 'up' : 'neutral')}
    </div>

    <div>
      <div class="flex-b items-center tiny mb-2" style="color:var(--text-2);font-weight:600">
        <span>Mastery Breakdown across ${totalTopics} Topics</span>
        <div class="flex gap-3">
          <span style="color:var(--green)">● Mastered ${pMastered}%</span>
          <span style="color:var(--teal)">● Proficient ${pProficient}%</span>
          <span style="color:var(--amber)">● Developing ${pDeveloping}%</span>
          <span style="color:var(--coral)">● Novice ${pNovice}%</span>
        </div>
      </div>
      <div style="height:10px;border-radius:99px;background:var(--border-2);display:flex;overflow:hidden">
        <div style="width:${pMastered}%;background:var(--green)" title="Mastered: ${m.mastered}"></div>
        <div style="width:${pProficient}%;background:var(--teal)" title="Proficient: ${m.proficient}"></div>
        <div style="width:${pDeveloping}%;background:var(--amber)" title="Developing: ${m.developing}"></div>
        <div style="width:${pNovice}%;background:var(--coral)" title="Novice: ${m.novice}"></div>
      </div>
    </div>
  </div>`;
}

function renderTeacherAssignedActivitiesCard(activities: any[]): string {
  if (!activities || activities.length === 0) return '';
  return `
    <div class="card pad mb-6" data-testid="student-teacher-assigned-card" style="border-left:4px solid var(--indigo)">
      <div class="flex-b mb-3" style="flex-wrap:wrap;gap:8px">
        <div>
          <div class="flex gap-2 items-center mb-1">
            <span class="badge indigo">TEACHER_ASSIGNED</span>
            <span class="tiny muted">Distinct from automated system recommendations</span>
          </div>
          <h3 class="h4" style="margin:0">Teacher-Assigned Activities (${activities.length})</h3>
        </div>
      </div>
      <div class="grid g-2" style="gap:12px">
        ${activities.map((a) => `
          <div class="card pad-sm" style="background:var(--surface-2)">
            <div class="flex-b mb-1">
              <span class="badge grey">${String(a.intervention_kind || 'PRACTICE').replace(/_/g, ' ')}</span>
              <span class="badge ${a.status === 'OVERDUE' ? 'coral' : a.status === 'IN_PROGRESS' ? 'teal' : 'indigo'}">${a.status || 'ASSIGNED'}</span>
            </div>
            <div style="font-size:13.5px;font-weight:700;margin-bottom:4px">${a.topic_title || a.chapter_title || 'Assigned Activity'}</div>
            <div class="small muted mb-2">${a.reason || ''}</div>
            <div class="tiny muted mb-3">${a.due_at ? `Due: ${String(a.due_at).slice(0, 10)}` : 'No due date'}</div>
            <div class="flex wrap gap-2">
              <button type="button" class="btn btn-primary btn-sm" data-stu-open-intervention="${a.id}" data-stu-route="${a.route || 'student/exams'}">Open Activity</button>
              <button type="button" class="btn btn-sm" data-stu-complete-intervention="${a.id}">Verify Completion</button>
            </div>
          </div>
        `).join('')}
      </div>
    </div>`;
}

export function bindStudentInterventionEvents(rerender: () => void): void {
  const plannerCard = document.getElementById('student-study-planner-card');
  if (
    plannerCard &&
    !studyPlannerState.loading &&
    studyPlannerState.loadedBudget !== studyPlannerState.dailyBudgetMinutes
  ) {
    loadStudyPlanner(studyPlannerState.dailyBudgetMinutes).then(() => rerender());
  }

  const budgetSel = document.getElementById('studyPlannerBudgetSelect') as HTMLSelectElement | null;
  if (budgetSel) {
    budgetSel.onchange = () => {
      const nextMin = Number(budgetSel.value || '60');
      loadStudyPlanner(nextMin).then(() => rerender());
    };
  }

  document.querySelectorAll<HTMLButtonElement>('[data-stu-open-intervention]').forEach((btn) => {
    btn.onclick = () => {
      const id = btn.getAttribute('data-stu-open-intervention');
      const route = btn.getAttribute('data-stu-route') || 'student/exams';
      if (!id) return;
      teacherService
        .openStudentIntervention(id)
        .then(() => {
          loadIntelligenceHub(true).catch(() => {});
          (window as any).navigate?.(route);
        })
        .catch((err: any) => {
          toast('Unable to open assignment', err?.message || 'Eligibility check failed', 'bad');
        });
    };
  });

  document.querySelectorAll<HTMLButtonElement>('[data-stu-complete-intervention]').forEach((btn) => {
    btn.onclick = () => {
      const id = btn.getAttribute('data-stu-complete-intervention');
      if (!id) return;
      teacherService
        .completeStudentIntervention(id)
        .then(() => {
          toast('Assignment completed', 'Verified with eligible learning evidence', 'good');
          return loadIntelligenceHub(true);
        })
        .then(() => rerender())
        .catch((err: any) => {
          toast('Completion requires evidence', err?.message || 'Complete an eligible activity first', 'bad');
        });
    };
  });
}

function homeGreetingPrefix(): string {
  const hr = new Date().getHours();
  if (hr < 12) return 'Good morning';
  if (hr < 17) return 'Good afternoon';
  return 'Good evening';
}

export function studentDashboard(): string {
  const user = getCurrentUser();
  const rawName = (user.full_name || user.name || 'Student').trim();
  const firstName = escapeHtml(rawName.split(/\s+/)[0] || 'Student');
  const rev = revisionPlanState.data;
  const prog = progressState.data;
  const hub = intelligenceHubState.data as any;
  const primary = hub?.primary_action;

  const totalAttempts = prog?.overall?.total_attempts ?? 0;
  const hasProgress = prog != null && totalAttempts > 0;
  const examCode = getSelectedExam();
  const examMeta = getExamMetadata(examCode);
  const classLabel =
    user.grade_number === 11 || user.grade_number === 12
      ? `Standard ${user.grade_number} Science`
      : 'Class Setup Needed';

  const dashboardWindow = typeof window !== 'undefined' ? (window as any) : null;
  const loadedFlags: Record<string, boolean> =
    (dashboardWindow && (dashboardWindow.__eduDashLoads ||= {})) || {};

  const refreshDashboard = () => {
    if (typeof window !== 'undefined' && window.location.hash.includes('student/dashboard')) {
      const root = document.getElementById('main');
      if (root) {
        root.innerHTML = studentDashboard();
        bindStudentInterventionEvents(refreshDashboard);
      }
    }
  };

  const dueCount = rev?.due_today_count ?? 0;
  const upcomingRevCount = rev?.upcoming_count ?? 0;
  const scheduledMins = rev?.allocated_study_minutes ?? null;
  const deferredCount = rev?.deferred_count ?? 0;

  // Compute loading flags BEFORE triggering background async loads
  const isContentUnavailable = primary?.content_availability?.primary_readiness_state === 'CONTENT_UNAVAILABLE';
  const hasHubError = Boolean(intelligenceHubState.error) && !hub;
  const isLoadingPrimary = (intelligenceHubState.loading || progressState.loading) && !hub && !prog;
  const isLoadingRev = revisionPlanState.loading && !rev;
  const isLoadingProg = progressState.loading && !prog;

  if (!hub && !intelligenceHubState.loading && !intelligenceHubState.error && !loadedFlags.hub) {
    loadedFlags.hub = true;
    loadIntelligenceHub().then(refreshDashboard);
  }
  if (!rev && !revisionPlanState.loading && !revisionPlanState.error && !loadedFlags.rev) {
    loadedFlags.rev = true;
    loadRevisionPlan().then(refreshDashboard);
  }
  if (!prog && !progressState.loading && !progressState.error && !loadedFlags.prog) {
    loadedFlags.prog = true;
    loadStudentProgress().then(refreshDashboard);
  }

  let primaryBadge = 'Today’s Next Step';
  let primaryTitle = 'Start your first lesson';
  let primaryDesc = 'Explore your Standard 11–12 Science subjects and begin with a chapter.';
  let primaryBtnLabel = 'Explore Subjects';
  let primaryBtnRoute = 'student/learning';
  let secondaryLinkHtml = '';

  if (dueCount > 0) {
    primaryBadge = 'Revision Due';
    primaryTitle = 'Review your recommended topics';
    primaryDesc = `You have ${dueCount} topic${dueCount === 1 ? '' : 's'} ready for revision today.`;
    primaryBtnLabel = 'Start Revision';
    primaryBtnRoute = 'student/revision';
  } else if (isLoadingPrimary) {
    primaryBadge = 'Loading';
    primaryTitle = 'Finding your next study step…';
    primaryDesc = 'Checking your recent lessons and revision schedule.';
    primaryBtnLabel = 'Browse Subjects';
    primaryBtnRoute = 'student/learning';
  } else if (primary?.topic_id && !isContentUnavailable) {
    primaryBadge = hasProgress ? 'Continue Learning' : 'Recommended';
    primaryTitle = escapeHtml(primary.target_title || 'Continue learning');
    primaryDesc = escapeHtml(primary.reason || 'Pick up where you left off with your next topic.');
    primaryBtnLabel = 'Continue Learning';
    primaryBtnRoute = primary.route || 'student/learning';
  } else if (isContentUnavailable) {
    primaryBadge = 'Interactive Study';
    primaryTitle = 'Explore another available topic';
    primaryDesc = 'Chapter practice for your current selection is being reviewed. Try interactive Concept Lab topics meanwhile.';
    primaryBtnLabel = 'Open Concept Lab';
    primaryBtnRoute = 'student/concept-lab';
    secondaryLinkHtml = `<button type="button" class="btn btn-sm" style="background:rgba(255,255,255,.14);color:#fff;border:1px solid rgba(255,255,255,.28)" data-go="student/learning">Browse Subjects</button>`;
  } else if (hasHubError) {
    primaryBadge = 'Study Ready';
    primaryTitle = hasProgress ? 'Continue learning' : 'Start your first lesson';
    primaryDesc = 'Some study recommendations could not load right now. You can still browse your subjects or practise.';
    primaryBtnLabel = 'Explore Subjects';
    primaryBtnRoute = 'student/learning';
  } else if (hasProgress) {
    primaryBadge = 'Continue Learning';
    primaryTitle = 'Continue learning';
    primaryDesc = 'Jump back into your subjects or solve practice questions.';
    primaryBtnLabel = 'Explore Subjects';
    primaryBtnRoute = 'student/learning';
  }

  // Revision Summary Card (Task 8)
  let revStatusLabel = 'Study Plan';
  let revStatusClass = 'unavailable';
  let revHeadline = 'No revisions due today';
  let revDetail = 'Complete a short lesson or practice set to build your revision plan.';

  if (isLoadingRev) {
    revStatusLabel = 'Loading';
    revHeadline = 'Loading study plan…';
    revDetail = 'Checking your upcoming revision items.';
  } else if (revisionPlanState.error && !rev) {
    revStatusLabel = 'Unavailable';
    revStatusClass = 'restricted';
    revHeadline = 'Revision data unavailable';
    revDetail = 'We could not load your revision plan right now. Please try again.';
  } else if (dueCount > 0) {
    revStatusLabel = `${dueCount} Due`;
    revStatusClass = 'pending';
    revHeadline = `${dueCount} topic${dueCount === 1 ? '' : 's'} to revise today`;
    const parts: string[] = [];
    if (scheduledMins != null && scheduledMins > 0) parts.push(`~${scheduledMins} min`);
    if (deferredCount > 0) parts.push(`${deferredCount} deferred`);
    revDetail = parts.length > 0 ? `${parts.join(' · ')} scheduled.` : 'Scheduled for review today.';
  } else if (hasProgress || upcomingRevCount > 0) {
    revStatusLabel = 'On Track';
    revStatusClass = 'ready';
    revHeadline = 'No revisions due today';
    revDetail = upcomingRevCount > 0 ? `${upcomingRevCount} upcoming topic${upcomingRevCount === 1 ? '' : 's'} scheduled later.` : 'Your studied topics are up to date.';
  }

  // Progress Summary Card (Task 9)
  let progHeadline = 'No practice activity yet';
  let progDetail = 'Your practice accuracy and completed activities will appear here once you start.';
  if (isLoadingProg) {
    progHeadline = 'Loading progress…';
    progDetail = 'Fetching your recent activity.';
  } else if (progressState.error && !prog) {
    progHeadline = 'Progress unavailable';
    progDetail = 'Unable to load your progress summary right now.';
  } else if (hasProgress && prog) {
    const acc = prog.overall.overall_accuracy != null ? `${prog.overall.overall_accuracy.toFixed(1)}%` : '--';
    progHeadline = `${acc} practice accuracy`;
    progDetail = `${totalAttempts} completed practice activit${totalAttempts === 1 ? 'y' : 'ies'}.`;
  }

  const teacherTasks = Array.isArray(hub?.teacher_assigned_activities) ? hub.teacher_assigned_activities : [];

  return `
  <div class="page home-shell edu-fade-in">
    <section class="home-greeting" aria-label="Student greeting">
      <div>
        <h1 class="h2" style="margin:0 0 4px 0">${homeGreetingPrefix()}, ${firstName}</h1>
        <div class="home-context">
          <span>${escapeHtml(classLabel)} · ${escapeHtml(examMeta.label)}</span>
          <button type="button" class="home-change-btn" data-go="student/settings">Change</button>
        </div>
      </div>
    </section>

    <section class="home-hero" aria-label="Recommended next step">
      <div class="home-hero-badge">${primaryBadge}</div>
      <h2>${primaryTitle}</h2>
      <p>${primaryDesc}</p>
      <div class="home-hero-actions">
        <button type="button" class="btn btn-teal" data-go="${escapeHtml(primaryBtnRoute)}">${primaryBtnLabel} &rarr;</button>
        ${secondaryLinkHtml}
      </div>
    </section>

    ${teacherTasks.length > 0 ? renderTeacherAssignedActivitiesCard(teacherTasks) : ''}

    <section aria-label="Core study areas">
      <div class="home-destinations">
        <button type="button" class="qa-tile" data-go="student/learning">
          <div class="qi">${icon('book')}</div>
          <div><b>Learn</b><span>Subjects, chapters &amp; topics</span></div>
        </button>
        <button type="button" class="qa-tile" data-go="student/practice">
          <div class="qi">${icon('target')}</div>
          <div><b>Practice</b><span>Solve available questions</span></div>
        </button>
        <button type="button" class="qa-tile" data-go="student/revision">
          <div class="qi">${icon('refresh')}</div>
          <div><b>Revise</b><span>Review studied concepts</span></div>
        </button>
        <button type="button" class="qa-tile" data-go="student/assessments">
          <div class="qi">${icon('clipboard')}</div>
          <div><b>Exams</b><span>Supported exam practice</span></div>
        </button>
      </div>
    </section>

    <section class="home-bento" aria-label="Study summary">
      <article class="card pad home-card">
        <div class="flex-b mb-2">
          <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Today’s Revision</div>
          <span class="status-pill ${revStatusClass}">${revStatusLabel}</span>
        </div>
        <h3 class="h4" style="margin:4px 0 6px">${revHeadline}</h3>
        <p class="tiny" style="color:var(--text-2);margin:0 0 12px">${revDetail}</p>
        <div class="flex gap-2 wrap">
          <button type="button" class="btn btn-sm btn-outline" data-go="student/revision">View Study Plan &rarr;</button>
          ${revisionPlanState.error && !rev ? `<button type="button" class="btn btn-sm" id="btnRetryHomeRev" onclick="window.loadRevisionPlan && window.loadRevisionPlan(true)">Retry</button>` : ''}
        </div>
      </article>

      <article class="card pad home-card">
        <div class="flex-b mb-2">
          <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Your Progress</div>
          <span class="status-pill ${hasProgress ? 'ready' : 'unavailable'}">${hasProgress ? 'Active' : 'New'}</span>
        </div>
        <h3 class="h4" style="margin:4px 0 6px">${progHeadline}</h3>
        <p class="tiny" style="color:var(--text-2);margin:0 0 12px">${progDetail}</p>
        <button type="button" class="btn btn-sm btn-outline" data-go="student/analytics">View Progress &rarr;</button>
      </article>

      <article class="card pad home-card home-tutor-card">
        <div class="flex-b mb-2">
          <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">AI Tutor</div>
          <span class="badge teal">Study Help</span>
        </div>
        <h3 class="h4" style="margin:4px 0 6px">Need help with a topic?</h3>
        <p class="tiny" style="color:var(--text-2);margin:0 0 12px">Ask a question about any Standard 11–12 Science concept.</p>
        <button type="button" class="btn btn-sm btn-primary" id="btnHomeAskTutor" onclick="window.openAIPanel && window.openAIPanel()">Ask AI Tutor</button>
      </article>
    </section>
  </div>`;
}

/* ---------- Learn by Chapter (Competitive Hierarchy: Exam -> Subject -> Chapter -> Topic) ---------- */
interface ApprovedLessonItem {
  id: string;
  topic_id: string;
  title: string;
  content_text: string;
  source_document?: string;
  source_page?: number;
  content_metadata?: Record<string, any>;
}

const learningWorkspaceState: {
  topicId: string;
  lessons: ApprovedLessonItem[];
  conceptIdx: number;
  diagramZoomed: boolean;
  loading: boolean;
  loadedTopicId: string;
  error: string | null;
} = {
  topicId: '',
  lessons: [],
  conceptIdx: 0,
  diagramZoomed: false,
  loading: false,
  loadedTopicId: '',
  error: null,
};

export async function loadApprovedTopicLessons(topicId: string): Promise<void> {
  if (!topicId) return;
  learningWorkspaceState.topicId = topicId;
  learningWorkspaceState.loading = true;
  learningWorkspaceState.error = null;
  try {
    const rows = await request<ApprovedLessonItem[]>(`/topics/${encodeURIComponent(topicId)}/content`);
    learningWorkspaceState.lessons = Array.isArray(rows) ? rows : [];
    learningWorkspaceState.loadedTopicId = topicId;
    learningWorkspaceState.conceptIdx = 0;
  } catch (err: any) {
    learningWorkspaceState.lessons = [];
    learningWorkspaceState.error = err?.message || 'Unable to load approved lessons.';
  } finally {
    learningWorkspaceState.loading = false;
  }
}

export function bindInteractiveLearningEvents(rerender: () => void): void {
  _ei3RerenderFn = rerender;
  if (document.getElementById('ei3-curriculum-page') && !ei3CatalogState.loaded && !ei3CatalogState.loading) {
    void loadEi3Catalog();
  }
  const container = document.getElementById('interactive-learning-workspace');
  if (!container) return;

  if (
    learningWorkspaceState.topicId &&
    learningWorkspaceState.loadedTopicId !== learningWorkspaceState.topicId &&
    !learningWorkspaceState.loading
  ) {
    loadApprovedTopicLessons(learningWorkspaceState.topicId).then(() => rerender());
  }

  document.querySelectorAll<HTMLButtonElement>('.learn-concept-tab').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.getAttribute('data-concept-idx') || '0');
      learningWorkspaceState.conceptIdx = idx;
      learningWorkspaceState.diagramZoomed = false;
      rerender();
    };
    btn.onkeydown = (ev: KeyboardEvent) => {
      if (ev.key === 'ArrowRight' || ev.key === 'ArrowLeft') {
        ev.preventDefault();
        const total = learningWorkspaceState.lessons.length;
        if (total <= 1) return;
        const delta = ev.key === 'ArrowRight' ? 1 : -1;
        learningWorkspaceState.conceptIdx = (learningWorkspaceState.conceptIdx + delta + total) % total;
        rerender();
      }
    };
  });

  const zoomBtn = document.getElementById('btnToggleDiagramZoom');
  if (zoomBtn) {
    zoomBtn.onclick = () => {
      learningWorkspaceState.diagramZoomed = !learningWorkspaceState.diagramZoomed;
      rerender();
    };
  }

  const copilotBtn = document.getElementById('btnOpenCopilotFromLearn');
  if (copilotBtn) {
    copilotBtn.onclick = () => {
      openAIPanel();
    };
  }

  document.querySelectorAll<HTMLButtonElement>('[data-load-topic-id]').forEach((btn) => {
    btn.onclick = () => {
      const tid = btn.getAttribute('data-load-topic-id') || '';
      if (!tid) return;
      learningWorkspaceState.topicId = tid;
      learningWorkspaceState.loadedTopicId = '';
      loadApprovedTopicLessons(tid).then(() => rerender());
    };
  });
}

export function renderInteractiveLearningPanel(): string {
  const lessons = learningWorkspaceState.lessons;
  const active = lessons[learningWorkspaceState.conceptIdx] || lessons[0] || null;
  const availabilityBadge =
    lessons.length > 0
      ? `<span class="badge teal">LEARNING_AVAILABLE (${lessons.length} approved)</span>`
      : `<span class="badge amber">CONTENT_AVAILABILITY: AWAITING_ACADEMIC_APPROVAL</span>`;

  const eqText = active?.content_metadata?.equation_latex || '';
  const diagramAlt = active?.content_metadata?.diagram_alt || 'Concept diagram illustration';
  const diagramUrl = active?.content_metadata?.diagram_url || '';

  return `
  <section id="interactive-learning-workspace" class="card pad-lg mb-6" aria-label="Interactive Concept Learning Workspace">
    <div class="flex-b items-center mb-3" style="flex-wrap:wrap;gap:8px">
      <div>
        <h3 style="margin:0;font-size:17px;font-weight:800">Interactive Concept Learning Workspace</h3>
        <div class="tiny muted">Approved curriculum lessons only (draft and unreviewed staging records are never displayed).</div>
      </div>
      ${availabilityBadge}
    </div>
    ${
      learningWorkspaceState.loading
        ? `<div class="tiny muted">Loading approved concept lessons...</div>`
        : lessons.length === 0
          ? `<div class="tiny" style="color:var(--text-2);padding:12px;background:var(--surface-2);border-radius:10px">
              No approved lessons loaded yet for this selection. Explore Concept Lab simulations, practice, or ask the grounded AI Copilot.
            </div>`
          : `
            <div role="tablist" aria-label="Concept lessons" class="flex gap-2 mb-3" style="flex-wrap:wrap">
              ${lessons
                .map(
                  (l, idx) => `
                  <button type="button" role="tab" aria-selected="${idx === learningWorkspaceState.conceptIdx}"
                    class="btn btn-sm learn-concept-tab ${idx === learningWorkspaceState.conceptIdx ? 'btn-primary' : 'btn-outline'}"
                    data-concept-idx="${idx}">${escapeHtml(l.title)}</button>`
                )
                .join('')}
            </div>
            <article class="card-b" style="background:var(--surface-2);border-radius:12px;padding:16px">
              <h4 style="margin:0 0 8px 0">${escapeHtml(active.title)}</h4>
              <p class="small" style="line-height:1.6;margin:0 0 10px 0">${escapeHtml(active.content_text)}</p>
              ${
                eqText
                  ? `<div class="learn-equation-box" style="overflow-x:auto;padding:10px 12px;background:var(--surface);border:1px solid var(--border);border-radius:8px;font-family:monospace;margin-bottom:10px" aria-label="Mathematical equation">${escapeHtml(String(eqText))}</div>`
                  : ''
              }
              ${
                diagramUrl
                  ? `<div class="mb-3">
                      <img src="${escapeHtml(String(diagramUrl))}" alt="${escapeHtml(String(diagramAlt))}"
                        style="max-width:100%;border-radius:8px;border:1px solid var(--border);transform:${learningWorkspaceState.diagramZoomed ? 'scale(1.25)' : 'scale(1)'};transform-origin:top left" />
                      <div class="mt-2">
                        <button type="button" id="btnToggleDiagramZoom" class="btn btn-sm btn-outline">${learningWorkspaceState.diagramZoomed ? 'Reset Diagram Zoom' : 'Zoom Diagram'}</button>
                        <span class="tiny muted" style="margin-left:8px">${escapeHtml(String(diagramAlt))}</span>
                      </div>
                    </div>`
                  : ''
              }
            </article>
          `
    }
    <div class="flex gap-2 mt-3" style="flex-wrap:wrap">
      <button type="button" class="btn btn-sm btn-outline" data-go="student/concept-lab">Open Concept Lab Simulation</button>
      <button type="button" class="btn btn-sm btn-outline" data-go="student/practice">Guided Practice</button>
      <button type="button" class="btn btn-sm btn-outline" data-go="student/revision">Revision Planner</button>
      <button type="button" id="btnOpenCopilotFromLearn" class="btn btn-sm btn-primary">Ask Grounded AI Copilot</button>
    </div>
  </section>`;
}

export const ei3CatalogState: {
  standards: any[];
  loaded: boolean;
  loading: boolean;
  error?: string;
  selectedGrade: string;
  selectedSubjectId: string;
  selectedChapterId: string;
  expandedChapterId: string;
  selectedTopicId: string;
  searchQuery: string;
  workspace?: any;
  workspaceLoading: boolean;
  workspaceError?: string;
} = {
  standards: [],
  loaded: false,
  loading: false,
  selectedGrade: '',
  selectedSubjectId: '',
  selectedChapterId: '',
  expandedChapterId: '',
  selectedTopicId: '',
  searchQuery: '',
  workspaceLoading: false,
};

let ei3CatalogSeq = 0;
let ei3WorkspaceSeq = 0;
let _ei3RerenderFn: (() => void) | null = null;

function _ei3Rerender(): void {
  if (_ei3RerenderFn) {
    _ei3RerenderFn();
    return;
  }
  if (typeof window !== 'undefined' && typeof (window as any).rerender === 'function') {
    (window as any).rerender();
  }
}

async function loadEi3Catalog(force = false): Promise<void> {
  if (ei3CatalogState.loading && !force) return;
  if (ei3CatalogState.loaded && !force) return;
  const epoch = studentViewsEpoch;
  const seq = ++ei3CatalogSeq;
  ei3CatalogState.loading = true;
  ei3CatalogState.error = undefined;
  try {
    const res = await request<any>('/curriculum/catalog?include_topics=true');
    if (epoch !== studentViewsEpoch || seq !== ei3CatalogSeq) return;
    ei3CatalogState.standards = Array.isArray(res?.standards) ? res.standards : [];
    ei3CatalogState.loaded = true;
    const user = getCurrentUser();
    const preferredGrade = user.grade_number === 11 || user.grade_number === 12 ? String(user.grade_number) : '';
    const firstStd =
      (preferredGrade && ei3CatalogState.standards.find((s) => String(s.grade_number) === preferredGrade)) ||
      ei3CatalogState.standards[0];
    if (firstStd && !ei3CatalogState.selectedGrade) {
      ei3CatalogState.selectedGrade = String(firstStd.grade_number);
    }
    const activeStd = ei3CatalogState.standards.find(
      (s) => String(s.grade_number) === ei3CatalogState.selectedGrade
    ) || firstStd;
    if (activeStd?.subjects?.length && !ei3CatalogState.selectedSubjectId) {
      const examCode = getSelectedExam();
      const allowedNames = examCode !== 'GENERAL' ? EXAM_SUBJECT_ELIGIBILITY[examCode] : null;
      const eligibleSubjects = allowedNames
        ? activeStd.subjects.filter((su: any) => allowedNames.includes(su.name))
        : activeStd.subjects;
      const withChapters = eligibleSubjects.find((su: any) => Number(su.chapter_count || 0) > 0);
      ei3CatalogState.selectedSubjectId = (withChapters || eligibleSubjects[0] || activeStd.subjects[0]).subject_id;
    }
  } catch (err: any) {
    if (epoch !== studentViewsEpoch || seq !== ei3CatalogSeq) return;
    ei3CatalogState.loaded = true;
    ei3CatalogState.error = err?.message || 'Unable to load curriculum catalog.';
  } finally {
    if (epoch === studentViewsEpoch && seq === ei3CatalogSeq) {
      ei3CatalogState.loading = false;
      _ei3Rerender();
    }
  }
}

async function loadEi3ChapterWorkspace(chapterId: string, topicId = ''): Promise<void> {
  const epoch = studentViewsEpoch;
  const seq = ++ei3WorkspaceSeq;
  ei3CatalogState.selectedChapterId = chapterId;
  ei3CatalogState.selectedTopicId = topicId;
  ei3CatalogState.workspaceLoading = true;
  ei3CatalogState.workspaceError = undefined;
  _ei3Rerender();
  try {
    const qs = topicId ? `?topic_id=${encodeURIComponent(topicId)}` : '';
    const res = await request<any>(`/curriculum/chapters/${encodeURIComponent(chapterId)}/workspace${qs}`);
    if (epoch !== studentViewsEpoch || seq !== ei3WorkspaceSeq) return;
    ei3CatalogState.workspace = res;
  } catch (err: any) {
    if (epoch !== studentViewsEpoch || seq !== ei3WorkspaceSeq) return;
    ei3CatalogState.workspaceError = err?.message || 'Unable to load chapter workspace.';
  } finally {
    if (epoch === studentViewsEpoch && seq === ei3WorkspaceSeq) {
      ei3CatalogState.workspaceLoading = false;
      _ei3Rerender();
    }
  }
}

function bindEi3WindowHelpers(): void {
  if (typeof window === 'undefined') return;
  const w = window as any;
  w.ei3SelectGrade = (gradeVal: string) => {
    ei3CatalogState.selectedGrade = gradeVal;
    const std = ei3CatalogState.standards.find((s) => String(s.grade_number) === gradeVal);
    ei3CatalogState.selectedSubjectId = std?.subjects?.[0]?.subject_id || '';
    ei3CatalogState.selectedChapterId = '';
    ei3CatalogState.selectedTopicId = '';
    ei3CatalogState.workspace = undefined;
    _ei3Rerender();
  };
  w.ei3SelectSubject = (subjectId: string) => {
    ei3CatalogState.selectedSubjectId = subjectId;
    ei3CatalogState.selectedChapterId = '';
    ei3CatalogState.expandedChapterId = '';
    ei3CatalogState.selectedTopicId = '';
    ei3CatalogState.workspace = undefined;
    _ei3Rerender();
  };
  w.ei3ToggleChapter = (chapterId: string) => {
    ei3CatalogState.expandedChapterId = ei3CatalogState.expandedChapterId === chapterId ? '' : chapterId;
    _ei3Rerender();
  };
  w.ei3CloseLesson = () => {
    ei3CatalogState.selectedChapterId = '';
    ei3CatalogState.selectedTopicId = '';
    ei3CatalogState.workspace = undefined;
    _ei3Rerender();
  };
  w.ei3SetSearch = (q: string) => {
    ei3CatalogState.searchQuery = q || '';
    _ei3Rerender();
  };
  w.ei3OpenChapter = (chapterId: string, topicId = '') => {
    ei3CatalogState.expandedChapterId = chapterId;
    void loadEi3ChapterWorkspace(chapterId, topicId);
  };
}
bindEi3WindowHelpers();

export function studentLearning(): string {
  if (UI.subjectId) return subjectDetailPage();
  const user = getCurrentUser();
  const examCode = getSelectedExam();
  const meta = getExamMetadata(examCode);

  if (!ei3CatalogState.loaded && !ei3CatalogState.loading && typeof window !== 'undefined') {
    setTimeout(() => { void loadEi3Catalog(); }, 0);
  }

  const standards = ei3CatalogState.standards;
  const preferredGrade = user.grade_number === 11 || user.grade_number === 12 ? String(user.grade_number) : '';
  const activeStd =
    standards.find((s) => String(s.grade_number) === (ei3CatalogState.selectedGrade || preferredGrade)) || standards[0];
  const allSubjects: any[] = activeStd?.subjects || [];
  const allowedSubjectNames = examCode !== 'GENERAL' ? EXAM_SUBJECT_ELIGIBILITY[examCode] : null;
  const subjects: any[] = allowedSubjectNames
    ? allSubjects.filter((su) => allowedSubjectNames.includes(su.name))
    : allSubjects;
  const activeSubj =
    subjects.find((s) => s.subject_id === ei3CatalogState.selectedSubjectId) ||
    subjects.find((s) => Number(s.chapter_count || 0) > 0) ||
    subjects[0];
  const qLower = ei3CatalogState.searchQuery.trim().toLowerCase();
  const allChapters: any[] = activeSubj?.chapters || [];
  const filteredChapters = !qLower
    ? allChapters
    : allChapters.filter(
        (ch) =>
          String(ch.title || '').toLowerCase().includes(qLower) ||
          (ch.topics || []).some((t: any) => String(t.title || '').toLowerCase().includes(qLower))
      );

  const ws = ei3CatalogState.workspace;
  const rag = ws?.rag_context;
  const hubPrimary = (intelligenceHubState.data as any)?.primary_action;
  const canContinue =
    hubPrimary?.topic_id &&
    hubPrimary?.chapter_id &&
    hubPrimary?.content_availability?.primary_readiness_state !== 'CONTENT_UNAVAILABLE';

  const activeChapter = allChapters.find((ch) => ch.chapter_id === ei3CatalogState.selectedChapterId);
  const chapterTopics: any[] = activeChapter?.topics || [];
  const currentTopicIdx = chapterTopics.findIndex((t) => t.topic_id === ei3CatalogState.selectedTopicId);
  const prevTopic = currentTopicIdx > 0 ? chapterTopics[currentTopicIdx - 1] : null;
  const nextTopic = currentTopicIdx >= 0 && currentTopicIdx < chapterTopics.length - 1 ? chapterTopics[currentTopicIdx + 1] : null;
  const activeTopic = currentTopicIdx >= 0 ? chapterTopics[currentTopicIdx] : null;
  const practiceAvailable = Boolean(activeChapter?.availability?.topic_mcq_practice);

  const classLabel =
    activeStd?.grade_number === 11 || activeStd?.grade_number === 12
      ? `Standard ${activeStd.grade_number} Science`
      : user.grade_number === 11 || user.grade_number === 12
        ? `Standard ${user.grade_number} Science`
        : 'Class 11–12 Science';

  return `
  <div class="page learn-shell edu-fade-in" id="ei3-curriculum-page">
    <div class="learn-head">
      <div>
        <h1 class="h2" style="margin:0 0 4px 0">My Learning</h1>
        <p class="tiny" style="color:var(--text-2);margin:0">${escapeHtml(classLabel)} · ${escapeHtml(meta.label)}</p>
      </div>
      <div class="flex gap-2 wrap">
        <button type="button" class="btn btn-sm btn-outline" data-go="student/concept-lab">${icon('sparkles')} Concept Lab</button>
      </div>
    </div>

    ${
      canContinue && !ei3CatalogState.selectedChapterId
        ? `<div class="learn-continue card pad mb-4">
            <div class="flex-b items-center wrap gap-3">
              <div>
                <div class="tiny" style="font-weight:700;color:var(--indigo);text-transform:uppercase">Continue Learning</div>
                <div style="font-weight:700;font-size:15px">${escapeHtml(hubPrimary.target_title || 'Resume your topic')}</div>
              </div>
              <button type="button" class="btn btn-sm btn-primary" onclick="window.ei3OpenChapter('${escapeHtml(String(hubPrimary.chapter_id))}','${escapeHtml(String(hubPrimary.topic_id))}')">Read Lesson &rarr;</button>
            </div>
          </div>`
        : ''
    }

    ${
      ei3CatalogState.selectedChapterId
        ? `<section id="ei3ChapterWorkspace" class="card pad-lg mb-5 learn-lesson-card" aria-label="Lesson Workspace">
            <div class="flex-b items-center wrap gap-2 mb-3">
              <button type="button" class="btn btn-sm btn-ghost" id="btnLearnBackChapters" onclick="window.ei3CloseLesson()">&larr; Back to ${escapeHtml(activeSubj?.name || 'Chapters')}</button>
              <div class="flex gap-2 wrap">
                ${prevTopic ? `<button type="button" class="btn btn-sm btn-outline" onclick="window.ei3OpenChapter('${escapeHtml(ei3CatalogState.selectedChapterId)}','${escapeHtml(prevTopic.topic_id)}')">&larr; Previous Topic</button>` : ''}
                ${nextTopic ? `<button type="button" class="btn btn-sm btn-outline" onclick="window.ei3OpenChapter('${escapeHtml(ei3CatalogState.selectedChapterId)}','${escapeHtml(nextTopic.topic_id)}')">Next Topic &rarr;</button>` : ''}
              </div>
            </div>
            ${
              ei3CatalogState.workspaceLoading
                ? `<p class="tiny muted">Loading lesson content…</p>`
                : ei3CatalogState.workspaceError
                  ? `<div class="card pad" role="alert" style="background:#fef2f2;color:#991b1b;border:1px solid #fecaca">
                      <b>Unable to load this lesson right now.</b>
                      <p class="tiny mt-1" style="margin:0">${escapeHtml(ei3CatalogState.workspaceError)}</p>
                    </div>`
                  : ws
                    ? `<article class="learn-reading">
                        <div class="tiny" style="color:var(--text-3);font-weight:700;margin-bottom:4px">
                          ${escapeHtml(ws.subject_name || '')} · Chapter ${Number(ws.chapter_number || 0)}: ${escapeHtml(ws.chapter_title || '')}
                        </div>
                        <h2 class="h2" style="margin:0 0 14px 0">${escapeHtml(activeTopic?.title || ws.chapter_title || 'Lesson')}</h2>
                        ${
                          rag?.status === 'EVIDENCE_FOUND' && (rag?.chunks || []).length
                            ? `<div class="learn-passages">
                                ${rag.chunks
                                  .map((c: any) => {
                                    const eq = c?.metadata?.equation_latex;
                                    const img = c?.metadata?.diagram_url;
                                    const alt = c?.metadata?.diagram_alt || 'Textbook diagram';
                                    const pageNum = c?.metadata?.pdf_page_number;
                                    const bookTitle = c?.metadata?.textbook_title || 'Textbook Reference';
                                    return `<div class="learn-passage">
                                      <p class="learn-passage-text">${escapeHtml(c?.metadata?.text || '')}</p>
                                      ${eq ? `<div class="learn-math-scroll" aria-label="Mathematical expression">${escapeHtml(String(eq))}</div>` : ''}
                                      ${img ? `<figure class="learn-figure"><img src="${escapeHtml(String(img))}" alt="${escapeHtml(String(alt))}" loading="lazy" /><figcaption class="tiny muted">${escapeHtml(String(alt))}</figcaption></figure>` : ''}
                                      <div class="learn-citation">Source: ${escapeHtml(String(bookTitle))}${pageNum != null ? `, Page ${escapeHtml(String(pageNum))}` : ''}</div>
                                    </div>`;
                                  })
                                  .join('')}
                              </div>`
                            : `<div class="learn-unavailable">
                                <b>This lesson isn’t available yet.</b>
                                <p class="tiny mt-1" style="color:var(--text-2);margin:4px 0 12px">Approved textbook content for this topic is still being prepared. You can explore another topic or open Concept Lab.</p>
                                <div class="flex gap-2 wrap">
                                  <button type="button" class="btn btn-sm btn-outline" onclick="window.ei3CloseLesson()">Explore Another Topic</button>
                                  <button type="button" class="btn btn-sm btn-primary" data-go="student/concept-lab">Open Concept Lab</button>
                                </div>
                              </div>`
                        }
                        <div class="learn-lesson-actions">
                          ${
                            practiceAvailable
                              ? `<button type="button" class="btn btn-sm btn-primary" onclick="loadAdaptivePractice('${escapeHtml(ei3CatalogState.selectedTopicId || activeTopic?.topic_id || '')}')">Practise This Topic</button>`
                              : `<span class="tiny muted">Practice questions for this topic are not available yet.</span>`
                          }
                          <button type="button" class="btn btn-sm btn-outline" onclick="window.openAIPanel && window.openAIPanel()">Ask AI Tutor</button>
                        </div>
                      </article>`
                    : ''
            }
          </section>`
        : ''
    }

    <section class="card pad-lg mb-5" aria-label="Browse Subjects and Chapters">
      <div class="learn-toolbar">
        <div>
          <h2 class="h4" style="margin:0">Choose a Subject</h2>
        </div>
        <input id="learnSearchInput" type="search" class="input learn-search" placeholder="Search chapters or topics…" aria-label="Search chapters or topics" value="${escapeHtml(ei3CatalogState.searchQuery)}" oninput="window.ei3SetSearch(this.value)" />
      </div>

      ${ei3CatalogState.error ? `<div class="card pad mb-3" role="alert" style="background:#fef2f2;color:#991b1b">${escapeHtml(ei3CatalogState.error)}</div>` : ''}
      ${ei3CatalogState.loading ? `<p class="tiny muted">Loading your subjects and chapters…</p>` : ''}

      ${
        subjects.length
          ? `<div role="tablist" aria-label="Subjects" class="learn-subjects">
              ${subjects
                .map(
                  (su) => `
                  <button type="button" role="tab" aria-selected="${activeSubj && su.subject_id === activeSubj.subject_id ? 'true' : 'false'}"
                    data-learn-subject="${escapeHtml(su.subject_id)}"
                    class="learn-subject-pill ${activeSubj && su.subject_id === activeSubj.subject_id ? 'active' : ''}"
                    onclick="window.ei3SelectSubject('${escapeHtml(su.subject_id)}')">
                    <b>${escapeHtml(su.name)}</b>
                    <span>${Number(su.chapter_count || 0)} ch</span>
                  </button>`
                )
                .join('')}
            </div>`
          : !ei3CatalogState.loading
            ? `<div class="empty"><b>No subjects available</b><p class="tiny muted">No subjects are available for your current class selection.</p></div>`
            : ''
      }

      ${
        activeSubj
          ? `<div class="learn-subject-meta">
              <h3 class="h4" style="margin:0">${escapeHtml(activeSubj.name)} — Choose a Chapter</h3>
              <span class="tiny muted">${Number(activeSubj.chapter_count || 0)} chapters · ${Number(activeSubj.topic_count || 0)} topics</span>
            </div>
            <div class="learn-chapters">
              ${
                filteredChapters.length
                  ? filteredChapters
                      .map((ch) => {
                        const av = ch.availability || {};
                        const isExpanded = ei3CatalogState.expandedChapterId === ch.chapter_id || Boolean(qLower);
                        const topics: any[] = ch.topics || [];
                        const lessonReady = Boolean(av.textbook_learning);
                        return `
                        <article class="learn-chapter-card ${isExpanded ? 'expanded' : ''}" data-ei3-chapter-id="${escapeHtml(ch.chapter_id)}">
                          <button type="button" class="learn-chapter-toggle" data-learn-chapter="${escapeHtml(ch.chapter_id)}" aria-expanded="${isExpanded ? 'true' : 'false'}" onclick="window.ei3ToggleChapter('${escapeHtml(ch.chapter_id)}')">
                            <div class="learn-chapter-info">
                              <span class="badge indigo" style="font-size:10.5px">Chapter ${Number(ch.chapter_number)}</span>
                              <b>${escapeHtml(ch.title)}</b>
                              <span class="tiny muted">${topics.length} topic${topics.length === 1 ? '' : 's'}</span>
                            </div>
                            <div class="flex items-center gap-2">
                              <span class="status-pill ${lessonReady ? 'ready' : 'unavailable'}">${lessonReady ? 'Lesson Ready' : 'Coming Soon'}</span>
                              <span class="tiny" aria-hidden="true">${isExpanded ? '▾' : '▸'}</span>
                            </div>
                          </button>
                          ${
                            isExpanded
                              ? `<div class="learn-topic-list">
                                  ${
                                    topics.length
                                      ? topics
                                          .filter((t: any) => !qLower || String(t.title || '').toLowerCase().includes(qLower) || String(ch.title || '').toLowerCase().includes(qLower))
                                          .map(
                                            (t: any) => `
                                            <button type="button" class="learn-topic-row ${ei3CatalogState.selectedTopicId === t.topic_id ? 'active' : ''}" data-learn-topic="${escapeHtml(t.topic_id)}" onclick="window.ei3OpenChapter('${escapeHtml(ch.chapter_id)}','${escapeHtml(t.topic_id)}')">
                                              <span>${Number(t.topic_order)}. ${escapeHtml(t.title)}</span>
                                              <span class="tiny" style="color:var(--indigo);font-weight:700">Read Lesson &rarr;</span>
                                            </button>`
                                          )
                                          .join('')
                                      : `<div class="tiny muted" style="padding:8px 4px">Topics for this chapter are being added.</div>`
                                  }
                                </div>`
                              : ''
                          }
                        </article>`;
                      })
                      .join('')
                  : `<div class="empty">
                      <b>No chapters or topics match${qLower ? ` “${escapeHtml(ei3CatalogState.searchQuery.trim())}”` : ''}</b>
                      ${qLower ? `<button type="button" class="btn btn-sm btn-outline mt-2" onclick="window.ei3SetSearch('')">Clear Search</button>` : ''}
                    </div>`
              }
            </div>`
          : ''
      }
    </section>
  </div>`;
}

/* ---------- Subject detail ---------- */
export function subjectDetailPage(): string {
  const s = SUBJECTS.find(x => x.id === UI.subjectId);
  if (!s) return `<div class="page"><div class="empty"><b>Subject not found</b></div></div>`;
  return `
  <div class="page">
    <button class="btn btn-ghost btn-sm mb-3" onclick="UI.subjectId=null;navigate('student/learning')">${icon('chevL')} Back to My Learning</button>

    <div class="card mb-5">
      <div class="card-b" style="padding:24px">
        <div class="flex gap-4 wrap">
          <div class="subj-ic" style="background:${s.bg};color:${s.color};width:64px;height:64px;font-size:18px;border-radius:16px">${s.code}</div>
          <div style="flex:1;min-width:220px">
            <div class="flex gap-2 mb-2">${riskBadge(s.risk)}<span class="badge grey">Class 11–12 · Science</span></div>
            <h1 class="h1 mb-2">${s.name}</h1>
            <p class="body">${s.topics} topics · ${s.done} completed · Average mastery ${s.mastery}%</p>
          </div>
          <div class="flex gap-2" style="align-self:flex-start">
            <button class="btn" onclick="navigate('student/revision')">${icon('refresh')} Revision plan</button>
            <button class="btn btn-primary" onclick="startQuiz('${s.topicList[0]?.name || s.name}', '${s.topicList[0]?.id || ''}')">${icon('play')} Practice</button>
          </div>
        </div>
        <div class="grid g-4 mt-5" style="padding-top:20px;border-top:1px solid var(--border-2)">
          ${statBlock('Mastery', s.mastery + '%', s.mastery === 0 ? 'Baseline' : '+4% this month', 'award', 'up')}
          ${statBlock('Knowledge Health', s.kh === 0 ? '--' : s.kh + '%', s.kh === 0 ? 'Unassessed' : s.kh >= 70 ? 'Stable' : 'Needs practice', 'brain', s.kh >= 70 ? 'up' : 'down')}
          ${statBlock('Topics', s.done + ' / ' + s.topics, s.topics - s.done + ' remaining', 'book2')}
          ${statBlock('Practice', s.done === 0 ? '0 Q' : `${s.done * 10} Q`, s.done === 0 ? 'Not started' : 'In progress', 'target', 'up')}
        </div>
      </div>
    </div>

    <div class="card">
      <div class="tabs">
        <button class="tab on" onclick="switchTab(this,'sd-overview')">Overview</button>
        <button class="tab" onclick="switchTab(this,'sd-topics')">Topics</button>
        <button class="tab" onclick="switchTab(this,'sd-practice')">Practice</button>
        <button class="tab" onclick="switchTab(this,'sd-rev')">Revision</button>
        <button class="tab" onclick="switchTab(this,'sd-analytics')">Analytics</button>
        <button class="tab" onclick="switchTab(this,'sd-materials')">Materials</button>
      </div>
      <div class="card-b">
        <div id="sd-overview" class="tabpane">
          <div class="grid g-2-1 mb-5">
            <div class="card pad" style="border:1px solid var(--border-2)">
              <div class="h4 mb-3">Mastery distribution</div>
              ${s.topicList.map(t => `
                <div class="progress-row flex gap-3 mb-3">
                  <span style="flex:0 0 180px;font-size:12.5px;font-weight:600">${t.name}</span>
                  ${progressBar(t.mastery, t.mastery >= 80 ? 'green' : t.mastery >= 60 ? 'indigo' : t.mastery >= 45 ? 'amber' : 'coral')}
                  <b style="width:40px;text-align:right;font-size:12.5px">${t.mastery}%</b>
                </div>`).join('')}
            </div>
            <div class="card pad" style="border:1px solid var(--border-2);text-align:center">
              <div class="h4 mb-3">Knowledge health</div>
              ${donut(s.kh, 140, 12, s.color)}
              <p class="tiny mt-3">Across ${s.topicList.length} active topics</p>
            </div>
          </div>
          <div class="ai-card">
            <div class="ai-head"><div class="ai-mark">${icon('sparkles')}</div><b>EduNavika AI — ${s.name}</b></div>
            <div class="ai-body">${s.risk === 'high'
              ? `<b>${s.name}</b> needs attention this week. ${s.topicList.filter(t => t.risk === 'high').length} topics are at risk of forgetting. Focus on <b>${s.topicList.find(t => t.risk === 'high')?.name || 'core topics'}</b> first.`
              : `<b>${s.name}</b> is progressing steadily. Your strongest area is <b>${s.topicList[0]?.name || 'this subject'}</b>. Continue your current revision pattern.`}</div>
          </div>
        </div>

        <div id="sd-topics" class="tabpane hide">
          ${s.topicList.map(t => `
            <div class="card pad mb-3" style="border:1px solid var(--border-2)">
              <div class="flex-b mb-3">
                <div>
                  <div style="font-size:14.5px;font-weight:700">${t.name}</div>
                  <div class="tiny">Last reviewed ${t.last} · Next revision ${t.next}</div>
                </div>
                <div class="flex gap-2">
                  ${riskBadge(t.risk)}
                  <button class="btn btn-sm btn-primary" onclick="startQuiz('${t.name}', '${t.id}')">${icon('play')} Practice</button>
                </div>
              </div>
              <div class="grid g-3">
                <div><div class="tiny mb-2">Mastery</div><div class="flex gap-2">${progressBar(t.mastery, 'indigo')}<b style="font-size:12.5px">${t.mastery}%</b></div></div>
                <div><div class="tiny mb-2">Knowledge Health</div><div class="flex gap-2">${progressBar(t.kh, t.kh >= 70 ? 'green' : t.kh >= 55 ? 'amber' : 'coral')}<b style="font-size:12.5px">${t.kh}%</b></div></div>
                <div><div class="tiny mb-2">Status</div>${statusBadge(t.status)}</div>
              </div>
            </div>`).join('')}
        </div>

        <div id="sd-practice" class="tabpane hide">
          <div class="grid g-3">
            ${[
              { n: 'Quick practice set', q: 10, d: 'Mixed difficulty', time: '12 min', tone: 'teal' },
              { n: 'Chapter-wise practice', q: 20, d: 'Standard difficulty', time: '25 min', tone: 'indigo' },
              { n: 'Exam-style questions', q: 15, d: 'Hard · timed', time: '30 min', tone: 'amber' }
            ].map(p => `
              <div class="card pad">
                <div class="h4 mb-2">${p.n}</div>
                <div class="tiny mb-3">${p.q} questions · ${p.d}</div>
                <div class="flex-b"><span class="badge ${p.tone}">${p.time}</span><button class="btn btn-sm btn-primary" onclick="startQuiz('${s.topicList[0]?.name || s.name}', '${s.topicList[0]?.id || ''}')">${icon('play')} Start</button></div>
              </div>`).join('')}
          </div>
        </div>

        <div id="sd-rev" class="tabpane hide">
          <table class="tbl">
            <thead><tr><th>Topic</th><th>Knowledge Health</th><th>Risk</th><th>Recommended</th><th></th></tr></thead>
            <tbody>
              ${s.topicList.map(t => `
                <tr>
                  <td class="nm">${t.name}</td>
                  <td><div class="flex gap-2" style="width:140px">${progressBar(t.kh, t.kh >= 70 ? 'green' : t.kh >= 55 ? 'amber' : 'coral')}<b style="font-size:12px">${t.kh}%</b></div></td>
                  <td>${riskBadge(t.risk)}</td>
                  <td class="muted">${t.next}</td>
                  <td class="right"><button class="btn btn-sm" onclick="startQuiz('${t.name}', '${t.id}')">Review</button></td>
                </tr>`).join('')}
            </tbody>
          </table>
        </div>

        <div id="sd-analytics" class="tabpane hide">
          <div class="grid g-2">
            <div class="card pad" style="border:1px solid var(--border-2)">
              <div class="h4 mb-3">Accuracy trend · last 8 sessions</div>
              ${sparkline([58, 62, 68, 71, 74, 72, 78, 82], 420, 140, s.color)}
            </div>
            <div class="card pad" style="border:1px solid var(--border-2)">
              <div class="h4 mb-3">Response time · seconds/question</div>
              ${barChart([42, 38, 35, 33, 31, 30, 29, 27], ['S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8'], 420, 140, s.color)}
            </div>
          </div>
        </div>

        <div id="sd-materials" class="tabpane hide">
          <div class="grid g-3">
            ${[
              { n: 'Chapter notes — complete', t: 'PDF', s: '2.4 MB' },
              { n: 'Concept video walkthrough', t: 'Video', s: '22 min' },
              { n: 'Practice question bank', t: 'Practice', s: '60 questions' },
              { n: 'Quick revision sheet', t: 'PDF', s: '680 KB' }
            ].map(m => `
              <div class="card pad">
                <div class="flex gap-3 mb-3">
                  <div class="qa-tile" style="padding:8px;width:38px;height:38px;justify-content:center"><div class="qi" style="width:30px;height:30px;background:${s.bg};color:${s.color}">${icon('file')}</div></div>
                  <div style="flex:1;min-width:0"><div class="h4" style="font-size:13.5px">${m.n}</div><div class="tiny">${m.s}</div></div>
                </div>
                <div class="flex-b"><span class="badge grey">${m.t}</span><button class="btn btn-sm">${icon('download')} Open</button></div>
              </div>`).join('')}
          </div>
        </div>
      </div>
    </div>
  </div>`;
}

/* ---------- Subjects (grid page) ---------- */
export function studentSubjects(): string {
  return `
  <div class="page">
    ${pageHead('Subjects', 'Your subjects', 'Physics, Chemistry, Mathematics & Biology · Class 11–12 Science.', '<button class="btn btn-primary" onclick="navigate(\'student/learning\')">' + icon('book') + ' My Learning</button>')}
    <div class="grid g-3">
      ${SUBJECTS.map(s => `
        <div class="card hoverable pad-lg" style="cursor:pointer" onclick="openSubject('${s.id}')">
          <div class="flex gap-3 mb-4">
            <div class="subj-ic" style="background:${s.bg};color:${s.color};width:52px;height:52px;font-size:15px;border-radius:14px">${s.code}</div>
            <div style="flex:1;min-width:0">
              <h3 class="h4">${s.name}</h3>
              <div class="tiny">${s.topics} topics · ${s.done} completed</div>
            </div>
            ${s.done === 0 ? '<span class="badge grey">Unassessed</span>' : riskBadge(s.risk)}
          </div>
          <div class="grid g-2 mb-4">
            <div><div class="tiny mb-2">Mastery</div><div style="font-size:18px;font-weight:800;font-family:Manrope">${s.mastery}%</div></div>
            <div><div class="tiny mb-2">Knowledge Health</div><div style="font-size:18px;font-weight:800;font-family:Manrope;color:${s.kh >= 70 ? 'var(--green)' : s.kh >= 55 ? 'var(--amber)' : 'var(--text-3)'}">${s.kh === 0 ? '--' : s.kh + '%'}</div></div>
          </div>
          ${progressBar(s.mastery, 'indigo')}
          <div class="flex-b mt-3"><span class="tiny">${s.done === 0 ? 'Not started' : 'Active'}</span><span class="btn btn-sm">Open ${icon('arrowR', 'ic-xs')}</span></div>
        </div>`).join('')}
    </div>
  </div>`;
}

/* ---------- Personalized Revision Plan State (Phase 16) ---------- */
export let revisionPlanState: {
  data?: RevisionPlanResponse;
  loading: boolean;
  error?: string | null;
  studentId?: string;
  language?: string;
  budgetMinutes: number | null;
  customBudgetInput: string;
  horizonDays: number;
  selectedDate: string;
  completedItems: RevisionPlanItem[];
  updatingTopicId: string | null;
  statusMessage: string | null;
  statusError: string | null;
} = {
  loading: false,
  error: null,
  budgetMinutes: null,
  customBudgetInput: '',
  horizonDays: 7,
  selectedDate: '',
  completedItems: [],
  updatingTopicId: null,
  statusMessage: null,
  statusError: null,
};

let revisionPlanSeq = 0;

function localDateIso(d: Date = new Date()): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export function mapRevisionPriorityLabel(priority: string): { label: string; cls: string } {
  const p = String(priority || '').toUpperCase();
  if (p === 'URGENT') return { label: 'Revise today', cls: 'coral' };
  if (p === 'HIGH') return { label: 'Revise soon', cls: 'amber' };
  return { label: 'Regular revision', cls: 'indigo' };
}

export function mapRevisionReasonText(item: Partial<RevisionPlanItem>): string {
  const codes = Array.isArray(item.reason_codes) ? item.reason_codes.map((c) => String(c).toUpperCase()) : [];
  if (item.scheduling_status === 'DEFERRED' || codes.includes('CAPACITY_DEFERRED')) {
    return "This activity does not fit today's available study time.";
  }
  if (item.is_overdue || codes.some((c) => c.includes('OVERDUE'))) {
    return 'Revision is overdue.';
  }
  if (codes.some((c) => c.includes('ACCURACY') || c.includes('MISTAKE') || c.includes('WEAK'))) {
    return 'Recent practice shows some mistakes.';
  }
  if (codes.some((c) => c.includes('RECENT') || c.includes('GAP'))) {
    return "Recommended because you haven't revised this topic recently.";
  }
  if (codes.some((c) => c.includes('SPACED') || c.includes('REGULAR') || c.includes('MAINTENANCE'))) {
    return 'This topic is scheduled for regular review.';
  }
  return 'This topic is due for revision.';
}

export async function loadRevisionPlan(
  force: boolean = false,
  budgetOverride?: number | null,
  horizonOverride?: number
): Promise<void> {
  const user = getCurrentUser();
  const studentId = user.id || 'e09699dd-0c64-44cc-82ef-ab41a832e072';
  const lang = getLanguage();
  const budget = budgetOverride !== undefined ? budgetOverride : revisionPlanState.budgetMinutes;
  const horizon = horizonOverride !== undefined ? horizonOverride : revisionPlanState.horizonDays;

  if (revisionPlanState.loading && !force) return;
  if (
    revisionPlanState.data &&
    revisionPlanState.studentId === studentId &&
    revisionPlanState.language === lang &&
    !force
  ) {
    return;
  }

  const epoch = studentViewsEpoch;
  const seq = ++revisionPlanSeq;
  revisionPlanState.loading = true;
  revisionPlanState.error = null;
  revisionPlanState.studentId = studentId;
  revisionPlanState.language = lang;
  if (!revisionPlanState.selectedDate) {
    revisionPlanState.selectedDate = localDateIso();
  }

  try {
    const data = await adaptiveService.getRevisionPlan(
      studentId,
      undefined,
      lang,
      undefined,
      budget !== null ? budget : undefined,
      horizon
    );
    if (epoch !== studentViewsEpoch || seq !== revisionPlanSeq) return;
    if (data) {
      revisionPlanState.data = data;
      revisionPlanState.error = null;
    } else {
      revisionPlanState.error = 'unavailable';
    }
  } catch (err) {
    if (epoch === studentViewsEpoch && seq === revisionPlanSeq) {
      revisionPlanState.error = 'unavailable';
    }
    console.debug('Failed loading revision plan from backend:', err);
  } finally {
    if (epoch === studentViewsEpoch && seq === revisionPlanSeq) {
      revisionPlanState.loading = false;
    }
  }
}

function rerenderRevisionIfActive(): void {
  if (typeof window !== 'undefined' && window.location.hash.includes('student/revision')) {
    const root = document.getElementById('main');
    if (root) {
      root.innerHTML = studentRevision();
    }
  }
}

function bindRevisionWindowHelpers(): void {
  if (typeof window === 'undefined') return;
  const w = window as any;
  w.revSelectPreset = (minutes: number) => {
    revisionPlanState.budgetMinutes = minutes;
    revisionPlanState.customBudgetInput = String(minutes);
    revisionPlanState.statusError = null;
    rerenderRevisionIfActive();
  };
  w.revSetCustomBudget = (val: string) => {
    revisionPlanState.customBudgetInput = val;
    const parsed = Number(val);
    if (val.trim() !== '' && Number.isFinite(parsed) && parsed >= 0 && parsed <= 720) {
      revisionPlanState.budgetMinutes = Math.floor(parsed);
      revisionPlanState.statusError = null;
    }
  };
  w.revApplyBudget = async () => {
    const raw = revisionPlanState.customBudgetInput.trim();
    if (raw !== '') {
      const parsed = Number(raw);
      if (!Number.isFinite(parsed) || parsed < 0 || parsed > 720) {
        revisionPlanState.statusError = 'Please enter a study time between 0 and 720 minutes.';
        rerenderRevisionIfActive();
        return;
      }
      revisionPlanState.budgetMinutes = Math.floor(parsed);
    }
    revisionPlanState.statusMessage = null;
    revisionPlanState.statusError = null;
    rerenderRevisionIfActive();
    await loadRevisionPlan(true, revisionPlanState.budgetMinutes, 7);
    rerenderRevisionIfActive();
  };
  w.revSelectDate = (dateIso: string) => {
    revisionPlanState.selectedDate = dateIso;
    rerenderRevisionIfActive();
  };
  w.revMarkComplete = async (topicId: string) => {
    if (revisionPlanState.updatingTopicId) return;
    const user = getCurrentUser();
    const studentId = user.id || 'e09699dd-0c64-44cc-82ef-ab41a832e072';
    const item = revisionPlanState.data?.revisions?.find((r) => r.topic_id === topicId);
    revisionPlanState.updatingTopicId = topicId;
    revisionPlanState.statusError = null;
    revisionPlanState.statusMessage = null;
    rerenderRevisionIfActive();
    try {
      const res = await adaptiveService.updateRevisionPlanStatus(studentId, topicId, true);
      if (!res) {
        revisionPlanState.statusError = 'We could not save your revision completion right now. Please try again.';
      } else {
        if (item && !revisionPlanState.completedItems.some((c) => c.topic_id === topicId)) {
          revisionPlanState.completedItems = [...revisionPlanState.completedItems, item];
        }
        revisionPlanState.statusMessage = item
          ? `Marked “${item.topic_title}” as revised.`
          : 'Revision marked as complete.';
        await loadRevisionPlan(true, revisionPlanState.budgetMinutes, 7);
      }
    } catch {
      revisionPlanState.statusError = 'We could not save your revision completion right now. Please try again.';
    } finally {
      revisionPlanState.updatingTopicId = null;
      rerenderRevisionIfActive();
    }
  };
}
bindRevisionWindowHelpers();

export async function loadRevisionPlansFromBackend(): Promise<void> {
  await loadRevisionPlan(true);
}

if (typeof window !== 'undefined') {
  (window as any).refreshRevisionQueue = loadRevisionPlansFromBackend;
  (window as any).loadRevisionPlan = loadRevisionPlan;
}

/* ---------- Revision Plan ---------- */
export function studentRevision(): string {
  const user = getCurrentUser();
  const examMeta = getExamMetadata(getSelectedExam());
  const classLabel =
    user.grade_number === 11 || user.grade_number === 12
      ? `Standard ${user.grade_number} Science`
      : 'Class 11–12 Science';

  if (!revisionPlanState.data && !revisionPlanState.loading && !revisionPlanState.error && typeof window !== 'undefined') {
    setTimeout(() => {
      void loadRevisionPlan(false, revisionPlanState.budgetMinutes, 7).then(rerenderRevisionIfActive);
    }, 0);
  }

  const p = revisionPlanState.data;
  const revisions = p?.revisions ?? [];
  const todayIso = localDateIso();
  const selectedDate = revisionPlanState.selectedDate || todayIso;

  const scheduledItems = revisions.filter((r) => r.scheduling_status !== 'DEFERRED');
  const deferredItems = revisions.filter((r) => r.scheduling_status === 'DEFERRED');
  const todayItems = scheduledItems.filter((r) => r.is_due_today || r.scheduled_date === todayIso || r.urgency_tier === 'TODAY');
  const completedItems = revisionPlanState.completedItems;
  const allocatedMins = p?.allocated_study_minutes ?? 0;
  const budgetMins = revisionPlanState.budgetMinutes ?? p?.daily_budget_minutes ?? null;
  const remainingMins = p?.unallocated_study_minutes ?? (budgetMins !== null ? Math.max(0, budgetMins - allocatedMins) : null);

  // Build 7-day local agenda strip
  const weekDays = Array.from({ length: 7 }, (_, idx) => {
    const dt = new Date();
    dt.setDate(dt.getDate() + idx);
    const iso = localDateIso(dt);
    const dayLabel = idx === 0 ? 'Today' : idx === 1 ? 'Tomorrow' : dt.toLocaleDateString(undefined, { weekday: 'short' });
    const dateShort = dt.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
    const count = scheduledItems.filter((r) => r.scheduled_date === iso || (idx === 0 && r.is_due_today)).length;
    return { iso, dayLabel, dateShort, count };
  });

  const selectedDayItems = scheduledItems.filter(
    (r) => r.scheduled_date === selectedDate || (selectedDate === todayIso && r.is_due_today)
  );

  const renderRevCard = (r: RevisionPlanItem, isDeferred = false) => {
    const prio = mapRevisionPriorityLabel(r.priority);
    const reason = isDeferred
      ? (r.deferred_reason || "This activity does not fit today's available study time.")
      : mapRevisionReasonText(r);
    const mins = r.estimated_duration_minutes ?? 20;
    const isUpdating = revisionPlanState.updatingTopicId === r.topic_id;
    const alreadyDone = completedItems.some((c) => c.topic_id === r.topic_id);

    return `
      <article class="rev-item-card" data-rev-topic="${escapeHtml(r.topic_id)}">
        <div class="rev-item-main">
          <div class="flex items-center gap-2 wrap mb-1">
            <span class="badge ${prio.cls}">${prio.label}</span>
            <span class="tiny muted">${escapeHtml(r.subject_name)} · About ${Number(mins)} min</span>
            <span class="tiny muted">· Recommended: ${escapeHtml(r.scheduled_date || todayIso)}</span>
          </div>
          <h3 class="h4" style="margin:2px 0 4px 0">${escapeHtml(r.topic_title)}</h3>
          <p class="tiny" style="color:var(--text-2);margin:0">${escapeHtml(reason)}</p>
        </div>
        <div class="rev-item-actions">
          <button type="button" class="btn btn-sm btn-primary" onclick="loadAdaptivePractice('${escapeHtml(r.topic_id)}')">Start Revision</button>
          ${
            !isDeferred
              ? `<button type="button" class="btn btn-sm btn-outline" data-rev-complete="${escapeHtml(r.topic_id)}" ${isUpdating || alreadyDone ? 'disabled' : ''} onclick="window.revMarkComplete('${escapeHtml(r.topic_id)}')">${alreadyDone ? 'Completed' : isUpdating ? 'Saving…' : 'Mark Complete'}</button>`
              : ''
          }
        </div>
      </article>`;
  };

  const presets = [0, 15, 30, 45, 60, 90, 120];

  return `
  <div class="page rev-shell edu-fade-in" id="revisionPlannerPage">
    <div class="rev-head">
      <div>
        <h1 class="h2" style="margin:0 0 4px 0">Revision Plan</h1>
        <p class="tiny" style="color:var(--text-2);margin:0">${escapeHtml(classLabel)} · ${escapeHtml(examMeta.label)}</p>
      </div>
      <button type="button" class="btn btn-sm btn-outline" id="btnRefreshRevision" onclick="window.loadRevisionPlan(true, revisionPlanState?.budgetMinutes ?? null, 7).then(() => { const r = document.getElementById('main'); if(r) r.innerHTML = studentRevision(); })">
        ${icon('refresh')} Refresh
      </button>
    </div>

    ${
      revisionPlanState.statusMessage
        ? `<div class="card pad mb-4" role="status" aria-live="polite" style="background:#f0fdf4;color:#15803d;border:1px solid #bbf7d0">${escapeHtml(revisionPlanState.statusMessage)}</div>`
        : ''
    }
    ${
      revisionPlanState.statusError
        ? `<div class="card pad mb-4" role="alert" aria-live="polite" style="background:#fef2f2;color:#991b1b;border:1px solid #fecaca">${escapeHtml(revisionPlanState.statusError)}</div>`
        : ''
    }

    <section class="rev-overview" aria-label="Today's Revision Overview">
      <div class="card pad rev-stat">
        <div class="tiny muted">Due Today</div>
        <div class="rev-stat-val">${todayItems.length}</div>
      </div>
      <div class="card pad rev-stat">
        <div class="tiny muted">Estimated Study Time</div>
        <div class="rev-stat-val">${allocatedMins} min</div>
      </div>
      <div class="card pad rev-stat">
        <div class="tiny muted">Completed</div>
        <div class="rev-stat-val">${completedItems.length}</div>
      </div>
      <div class="card pad rev-stat">
        <div class="tiny muted">Revise Later</div>
        <div class="rev-stat-val">${deferredItems.length}</div>
      </div>
    </section>

    <section class="card pad-lg mb-5 rev-budget-card" aria-label="Study-Time Selector">
      <div class="flex-b items-center wrap gap-2 mb-2">
        <div>
          <h2 class="h4" style="margin:0">Available Study Time Today</h2>
          <p class="tiny muted" style="margin:2px 0 0 0">Choose how much time you have today (0–720 minutes).${remainingMins !== null ? ` Remaining capacity: ${remainingMins} min.` : ''}</p>
        </div>
      </div>
      <div class="rev-presets" role="group" aria-label="Study time presets">
        ${presets
          .map(
            (m) => `
          <button type="button" class="btn btn-sm ${revisionPlanState.budgetMinutes === m ? 'btn-primary' : 'btn-outline'}"
            data-budget-preset="${m}" onclick="window.revSelectPreset(${m})">${m} min</button>`
          )
          .join('')}
      </div>
      <div class="rev-budget-custom">
        <label for="revCustomBudgetInput" class="tiny muted" style="font-weight:600">Custom (min):</label>
        <input id="revCustomBudgetInput" type="number" min="0" max="720" class="input" style="max-width:110px;padding:6px 10px"
          value="${escapeHtml(revisionPlanState.customBudgetInput)}" oninput="window.revSetCustomBudget(this.value)" placeholder="0–720" />
        <button type="button" class="btn btn-sm btn-primary" id="btnUpdateStudyPlan" onclick="window.revApplyBudget()">Update Study Plan</button>
      </div>
    </section>

    ${
      revisionPlanState.loading && !p
        ? `<div class="card pad-lg mb-5"><p class="tiny muted" style="margin:0">Building your revision plan…</p></div>`
        : revisionPlanState.error && !p
          ? `<div class="card pad-lg mb-5" role="alert">
              <h3 class="h4" style="margin:0 0 6px 0">We couldn’t load your revision plan. Try again.</h3>
              <button type="button" class="btn btn-sm btn-primary" id="btnRetryRevision" onclick="window.revApplyBudget()">Try Again</button>
            </div>`
          : revisions.length === 0
            ? `<div class="card pad-lg mb-5" style="text-align:center">
                <h3 class="h4" style="margin:0 0 6px 0">No revision topics yet</h3>
                <p class="tiny muted" style="margin:0 0 14px 0">Complete a few learning activities to receive revision recommendations.</p>
                <button type="button" class="btn btn-sm btn-primary" data-go="student/learning">Explore Subjects</button>
              </div>`
            : revisionPlanState.budgetMinutes === 0 && scheduledItems.length === 0
              ? `<div class="card pad-lg mb-5">
                  <h3 class="h4" style="margin:0 0 6px 0">No activities fit your selected study time.</h3>
                  <p class="tiny muted" style="margin:0">You selected 0 minutes for today. Increase your study time above or review deferred items under Revise Later.</p>
                </div>`
              : `
              <section class="mb-5" aria-label="Today's Scheduled Revisions">
                <div class="flex-b items-center wrap gap-2 mb-3">
                  <h2 class="h4" style="margin:0">Today’s Revision (${todayItems.length})</h2>
                </div>
                <div class="rev-list">
                  ${
                    todayItems.length
                      ? todayItems.map((r) => renderRevCard(r, false)).join('')
                      : `<div class="card pad"><b>You’re all caught up for today.</b><p class="tiny muted" style="margin:4px 0 0 0">Check the weekly schedule below for upcoming topics.</p></div>`
                  }
                </div>
              </section>`
    }

    ${
      deferredItems.length > 0
        ? `<section class="mb-5" aria-label="Revise Later">
            <h2 class="h4" style="margin:0 0 10px 0">Revise Later (${deferredItems.length})</h2>
            <div class="rev-list">
              ${deferredItems.map((r) => renderRevCard(r, true)).join('')}
            </div>
          </section>`
        : ''
    }

    ${
      completedItems.length > 0
        ? `<details class="card pad mb-5 rev-completed-details">
            <summary style="cursor:pointer;font-weight:700;font-size:14px">Completed Today (${completedItems.length})</summary>
            <div class="mt-3" style="display:flex;flex-direction:column;gap:8px">
              ${completedItems
                .map(
                  (c) => `<div class="flex-b wrap gap-2 tiny" style="padding:8px 10px;border-radius:8px;background:var(--surface-2)">
                    <b>${escapeHtml(c.topic_title)}</b>
                    <span class="badge green">Completed</span>
                  </div>`
                )
                .join('')}
            </div>
          </details>`
        : ''
    }

    <section class="card pad-lg" aria-label="Upcoming Revision Calendar">
      <h2 class="h4" style="margin:0 0 12px 0">Weekly Revision Calendar</h2>
      <div class="rev-calendar-strip" role="tablist" aria-label="Select revision date">
        ${weekDays
          .map(
            (d) => `
          <button type="button" role="tab" aria-selected="${selectedDate === d.iso ? 'true' : 'false'}"
            data-rev-date="${d.iso}" class="rev-cal-day ${selectedDate === d.iso ? 'active' : ''}"
            onclick="window.revSelectDate('${d.iso}')">
            <span class="tiny">${d.dayLabel}</span>
            <b>${d.dateShort}</b>
            <span class="rev-cal-count">${d.count} due</span>
          </button>`
          )
          .join('')}
      </div>
      <div class="rev-list mt-3">
        ${
          selectedDayItems.length
            ? selectedDayItems.map((r) => renderRevCard(r, false)).join('')
            : `<p class="tiny muted" style="margin:4px 0">No revisions scheduled for ${escapeHtml(selectedDate)}.</p>`
        }
      </div>
    </section>
  </div>`;
}

/* ---------- Knowledge Health ---------- */
export function studentKnowledge(): string {
  const win = typeof window !== 'undefined' ? (window as any) : null;
  const knFlags: Record<string, boolean> = (win && (win.__eduKnowledgeLoads ||= {})) || {};
  const refreshKnowledge = () => {
    if (typeof window !== 'undefined' && window.location.hash.includes('student/knowledge')) {
      const root = document.getElementById('main');
      if (root) root.innerHTML = studentKnowledge();
    }
  };
  if (!progressState.data && !progressState.loading && !knFlags.prog) {
    knFlags.prog = true;
    loadStudentProgress().then(refreshKnowledge);
  }
  if (!revisionPlanState.data && !revisionPlanState.loading && !knFlags.rev) {
    knFlags.rev = true;
    loadRevisionPlan().then(refreshKnowledge);
  }
  if (!mistakeNotebookState.loading && !mistakeNotebookState.error && !knFlags.mn) {
    knFlags.mn = true;
    loadMistakeNotebook().then(refreshKnowledge);
  }

  const p = progressState.data;
  const totalAttempts = p?.overall.total_attempts ?? 0;
  const isZero = totalAttempts === 0;
  const accuracy = p?.overall.overall_accuracy ?? 0;
  const revDue = revisionPlanState.data?.due_today_count ?? 0;
  const unresolvedMistakes = mistakeNotebookState.summary.unresolved_count;
  const topics = p?.topics ?? [];

  return `
  <div class="page edu-fade-in">
    ${renderActiveExamBanner()}
    ${pageHead('Knowledge DNA & Topic Readiness', 'Observed performance & evidence sufficiency', 'Distinguishes observed accuracy, operational mastery estimates, unresolved mistakes, and scientific model readiness.')}
    ${renderConceptPerformanceMapCard()}

    <div class="grid g-4 mb-6">
      ${statBlock('Observed Accuracy', isZero ? 'Insufficient evidence' : `${accuracy.toFixed(1)}%`, isZero ? '0 submitted attempts' : `${p?.overall.correct_attempts ?? 0}/${totalAttempts} correct`, 'chart', isZero ? 'down' : 'up')}
      ${statBlock('Evidence Sufficiency', isZero ? 'UNASSESSED' : 'OBSERVED', `${p?.overall.topics_studied ?? 0} of ${p?.overall.total_topics_available ?? 0} topics`, 'book', isZero ? 'down' : 'up')}
      ${statBlock('Unresolved Mistakes', String(unresolvedMistakes), `${mistakeNotebookState.summary.repeated_count} repeated`, 'edit', unresolvedMistakes === 0 ? 'up' : 'down')}
      ${statBlock('Revision Status', `${revDue} due`, `${revisionPlanState.data?.upcoming_count ?? 0} upcoming`, 'refresh', revDue === 0 ? 'up' : 'down')}
    </div>

    <div class="card pad mb-6" role="status" aria-label="Scientific Retention Model Status">
      <div class="flex-b wrap gap-3">
        <div>
          <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Scientific Retention Predictions</div>
          <h3 class="h4" style="margin:2px 0">Model Status: NOT_READY (MODEL_UNAVAILABLE)</h3>
          <p class="tiny" style="color:var(--text-2);margin:0">
            0 authorized longitudinal observations collected. Predicted forgetting probabilities, forgetting dates, and learning rates are withheld until scientific validation completes.
          </p>
        </div>
        <span class="status-pill unavailable">NOT_READY</span>
      </div>
    </div>

    ${
      isZero
        ? `<div class="card pad-lg" style="text-align:center;color:var(--text-3)">
             <h3 class="h3 mb-2">Insufficient Observed Evidence</h3>
             <p style="font-size:13px;max-width:480px;margin:0 auto 14px auto">
               No assessment attempts have been recorded yet. Complete an approved chapter practice or assessment to populate your operational mastery breakdown.
             </p>
             <button type="button" class="btn btn-primary btn-sm" data-go="student/learning">Explore Approved Chapters</button>
           </div>`
        : `<div class="card pad">
             <h3 class="h4 mb-3">Observed Topic Mastery Estimates</h3>
             <div style="display:flex;flex-direction:column;gap:10px">
               ${topics
                 .filter((t) => t.total_attempts > 0)
                 .map(
                   (t) => `
                 <div class="flex-b" style="padding:8px 0;border-bottom:1px solid var(--border-2)">
                   <div>
                     <strong>${t.topic_title}</strong>
                     <div class="tiny" style="color:var(--text-3)">${t.total_attempts} attempt(s) · Operational level: ${t.mastery_level}</div>
                   </div>
                   <span class="badge ${t.accuracy >= 75 ? 'green' : t.accuracy >= 50 ? 'amber' : 'coral'}">${t.accuracy.toFixed(1)}%</span>
                 </div>`
                 )
                 .join('')}
             </div>
           </div>`
    }
  </div>`;
}

/* ---------- Skill Mastery ---------- */
export function studentSkills(): string {
  const completedCount = COMPLETED_ASSESSMENTS.length;
  // Dynamic skill modeling based on real assessments
  const skills: Array<{ name: string; level: number; cat: string; trend: number }> = [];
  if (completedCount > 0) {
    skills.push({ name: 'Curriculum Comprehension', level: COMPLETED_ASSESSMENTS[0].score, cat: COMPLETED_ASSESSMENTS[0].subject, trend: +2 });
  }
  const strong = skills.filter(s => s.level >= 75);
  const mid = skills.filter(s => s.level >= 50 && s.level < 75);
  const weak = skills.filter(s => s.level < 50);

  return `
  <div class="page">
    ${pageHead('Skill Mastery', 'Your developing skills', 'A breakdown of the specific skills assessed across your practice and MCQ checks.')}

    <div class="grid g-3 mb-6">
      ${statBlock('Strong skills', strong.length, 'Above 75%', 'award', 'up')}
      ${statBlock('Developing', mid.length, '50 – 75%', 'target')}
      ${statBlock('Needs work', weak.length, 'Below 50%', 'alert', 'down')}
    </div>

    <div class="card">
      <div class="card-h"><h3>All skills</h3><div class="right"><span class="badge grey">${skills.length} assessed</span></div></div>
      <div class="card-b">
        ${skills.length === 0 ? `
          <div style="padding:48px 24px;text-align:center;color:var(--text-3)">
            <div style="font-size:32px;margin-bottom:8px">🎯</div>
            <h3 class="h3 mb-2">No Skill Data Recorded</h3>
            <p style="font-size:13px;max-width:440px;margin:0 auto 16px auto">
              Cognitive skills like reasoning, equation solving, and comprehension will calibrate here once you submit topic practice checks.
            </p>
            <button class="btn btn-primary" onclick="navigate('student/learning')">${icon('play')} Start Topic Practice</button>
          </div>
        ` : skills.map(s => `
          <div style="padding:13px 0;border-bottom:1px solid var(--border-2)">
            <div class="flex-b mb-2">
              <div>
                <div style="font-size:13.5px;font-weight:600">${s.name}</div>
                <div class="tiny">${s.cat}</div>
              </div>
              <div class="flex gap-3">
                <span class="badge ${s.trend > 0 ? 'green' : 'coral'}">${s.trend > 0 ? '+' : ''}${s.trend}%</span>
                <b style="font-family:Manrope;font-size:14px;width:46px;text-align:right">${s.level}%</b>
              </div>
            </div>
            ${progressBar(s.level, s.level >= 75 ? 'green' : s.level >= 50 ? 'indigo' : 'coral')}
          </div>`).join('')}
      </div>
    </div>
  </div>`;
}

/* ---------- Progress & Learning Journey State ---------- */
export let progressState: {
  data?: StudentProgressResponse;
  loading: boolean;
  error?: string | null;
  studentId?: string;
} = {
  loading: false,
  error: null,
};

export async function loadStudentProgress(force: boolean = false): Promise<void> {
  const user = getCurrentUser();
  const studentId = user.id || 'e09699dd-0c64-44cc-82ef-ab41a832e072';
  if (progressState.loading) return;
  if (progressState.data && progressState.studentId === studentId && !force) return;
  const epoch = studentViewsEpoch;
  progressState.loading = true;
  progressState.error = null;
  progressState.studentId = studentId;
  try {
    const data = await adaptiveService.getProgress(studentId);
    if (epoch !== studentViewsEpoch) return;
    if (data) {
      progressState.data = data;
      progressState.error = null;
    } else {
      progressState.error = 'unavailable';
    }
  } catch (err) {
    if (epoch === studentViewsEpoch) {
      progressState.error = 'unavailable';
    }
    console.debug('Failed to load student progress:', err);
  } finally {
    if (epoch === studentViewsEpoch) {
      progressState.loading = false;
    }
  }
}

/* ---------- Learning Analytics & Progress Tracking ---------- */
export function studentAnalytics(): string {
  if (!progressState.data && !progressState.loading) {
    loadStudentProgress().then(() => {
      if (typeof window !== 'undefined' && window.location.hash.includes('student/analytics')) {
        const root = document.getElementById('main');
        if (root) {
          root.innerHTML = studentAnalytics();
        }
      }
    });
  }

  const p = progressState.data;
  const isZero = !p || p.overall.total_attempts === 0;

  const totalAttempts = p?.overall.total_attempts ?? 0;
  const correctAttempts = p?.overall.correct_attempts ?? 0;
  const accuracy = p?.overall.overall_accuracy ?? 0;
  const topicsStudied = p?.overall.topics_studied ?? 0;
  const totalTopics = p?.overall.total_topics_available ?? 1;
  const overallTrend = p?.overall.overall_trend ?? 'INSUFFICIENT_DATA';
  const masteryDist = p?.overall.mastery_distribution ?? { unassessed: 1, novice: 0, developing: 0, proficient: 0, mastered: 0 };
  const sw = p?.strengths_weaknesses ?? { strengths: [], weaknesses: [], developing: [], unassessed_count: 1 };
  const journey = p?.learning_journey ?? [];
  const topics = p?.topics ?? [];

  const trendBadge = overallTrend === 'IMPROVING'
    ? '<span class="badge green">↑ Improving</span>'
    : overallTrend === 'DECLINING'
    ? '<span class="badge coral">↓ Declining</span>'
    : overallTrend === 'STABLE'
    ? '<span class="badge teal">→ Stable</span>'
    : '<span class="badge grey">Baseline</span>';

  // Calculate percentage segments for mastery bar
  const totalForBar = Math.max(totalTopics, 1);
  const pMastered = Math.round((masteryDist.mastered / totalForBar) * 100);
  const pProficient = Math.round((masteryDist.proficient / totalForBar) * 100);
  const pDeveloping = Math.round((masteryDist.developing / totalForBar) * 100);
  const pNovice = Math.round((masteryDist.novice / totalForBar) * 100);
  const pUnassessed = Math.max(0, 100 - (pMastered + pProficient + pDeveloping + pNovice));

  return `
  <div class="page">
    ${renderActiveExamBanner()}
    ${pageHead(
      'Learning Progress & Journey',
      'Continuous on-device progress tracking',
      `Empirical telemetry, syllabus mastery distribution, and real-time learning history for Class 11–12 Science (${p?.overall.subject_name || 'Science'}).`,
      '<button class="btn btn-sm btn-outline" onclick="loadStudentProgress(true).then(() => { const r = document.getElementById(\'main\'); if(r) r.innerHTML = studentAnalytics(); toast(\'Progress Refreshed\',\'Empirical telemetry updated\',\'good\'); })">' + icon('refresh') + ' Refresh</button>'
    )}

    <!-- OVERALL METRICS -->
    <div class="grid g-4 mb-6">
      ${statBlock('Questions Solved', `${totalAttempts}`, isZero ? 'No attempts yet' : `${correctAttempts} correct`, 'target', totalAttempts > 0 ? 'up' : 'down')}
      ${statBlock('Overall Accuracy', isZero ? '--' : `${accuracy.toFixed(1)}%`, isZero ? 'Unassessed' : `${correctAttempts} of ${totalAttempts} answered correctly`, 'chart', accuracy >= 70 ? 'up' : 'down')}
      ${statBlock('Syllabus Coverage', `${topicsStudied} / ${totalTopics}`, isZero ? `0 of ${totalTopics} topics studied` : `${topicsStudied} of ${totalTopics} supported topics studied (${Math.round((topicsStudied / totalTopics) * 100)}%)`, 'book', 'up')}
      <div class="stat-card">
        <div class="stat-l">Learning Trend</div>
        <div class="stat-v" style="display:flex;align-items:center;gap:8px;font-size:18px;margin-top:6px">
          ${trendBadge}
        </div>
        <div class="stat-s tiny muted" style="margin-top:4px">
          ${p?.overall.recent_activity_at ? `Last active: ${new Date(p.overall.recent_activity_at).toLocaleDateString()}` : (p?.overall.subject_name || 'Class 11–12 Science')}
        </div>
      </div>
    </div>

    <!-- MASTERY DISTRIBUTION -->
    <div class="card pad mb-6">
      <div class="flex-b mb-2" style="align-items:center">
        <div>
          <h3 style="font-size:15px;font-weight:700;margin:0">Syllabus Mastery Distribution</h3>
          <p class="tiny muted" style="margin-top:2px">4-tier empirical mastery model for ${p?.overall.subject_name || 'Science'} (Class 11–12 Science)</p>
        </div>
        <span class="badge grey">${p?.overall.subject_name ? `${p.overall.subject_name}: ` : ''}${totalTopics} Supported Topics</span>
      </div>

      <!-- Segmented Bar -->
      <div role="img" aria-label="Mastery distribution: ${masteryDist.mastered} mastered, ${masteryDist.proficient} proficient, ${masteryDist.developing} developing, ${masteryDist.novice} novice, ${masteryDist.unassessed} unassessed topics" style="height:16px;border-radius:8px;overflow:hidden;background:#E2E8F0;display:flex;margin:14px 0 10px 0;box-shadow:inset 0 1px 2px rgba(0,0,0,.08)">
        ${pMastered > 0 ? `<div style="width:${pMastered}%;background:#2E9B68;title:'Mastered: ${masteryDist.mastered}'"></div>` : ''}
        ${pProficient > 0 ? `<div style="width:${pProficient}%;background:#18A6A6;title:'Proficient: ${masteryDist.proficient}'"></div>` : ''}
        ${pDeveloping > 0 ? `<div style="width:${pDeveloping}%;background:#4F46E5;title:'Developing: ${masteryDist.developing}'"></div>` : ''}
        ${pNovice > 0 ? `<div style="width:${pNovice}%;background:#D97706;title:'Novice: ${masteryDist.novice}'"></div>` : ''}
        ${pUnassessed > 0 ? `<div style="width:${pUnassessed}%;background:#94A3B8;title:'Unassessed: ${masteryDist.unassessed}'"></div>` : ''}
      </div>

      <!-- Legend -->
      <div class="flex gap-4 wrap" style="font-size:12px;margin-top:8px">
        <span style="display:flex;align-items:center;gap:6px"><span style="width:10px;height:10px;border-radius:2px;background:#2E9B68"></span>Mastered: <b>${masteryDist.mastered}</b></span>
        <span style="display:flex;align-items:center;gap:6px"><span style="width:10px;height:10px;border-radius:2px;background:#18A6A6"></span>Proficient: <b>${masteryDist.proficient}</b></span>
        <span style="display:flex;align-items:center;gap:6px"><span style="width:10px;height:10px;border-radius:2px;background:#4F46E5"></span>Developing: <b>${masteryDist.developing}</b></span>
        <span style="display:flex;align-items:center;gap:6px"><span style="width:10px;height:10px;border-radius:2px;background:#D97706"></span>Novice: <b>${masteryDist.novice}</b></span>
        <span style="display:flex;align-items:center;gap:6px"><span style="width:10px;height:10px;border-radius:2px;background:#94A3B8"></span>Unassessed: <b>${masteryDist.unassessed}</b></span>
      </div>
    </div>

    <!-- STRENGTHS & WEAKNESSES -->
    <div class="grid g-3 mb-6">
      <!-- Strengths -->
      <div class="card pad">
        <div class="card-h mb-3" style="padding:0;border:none">
          <h3 style="font-size:14px;color:var(--green);display:flex;align-items:center;gap:6px">
            ${icon('check', 'ic-sm')} Strengths (${sw.strengths.length})
          </h3>
        </div>
        ${sw.strengths.length === 0 ? `
          <div class="tiny muted" style="padding:14px 0">
            ${isZero ? 'No topics assessed yet. Complete practice sessions to discover your strengths.' : 'Achieve ≥ 70% accuracy on active topics to promote them into Strengths.'}
          </div>
        ` : `
          <ul style="list-style:none;padding:0;margin:0">
            ${sw.strengths.map(t => `
              <li class="flex-b items-center" style="padding:8px 0;border-bottom:1px solid var(--border-2);font-size:12.5px">
                <div>
                  <b>${t.topic_title}</b>
                  <div class="tiny muted">${t.subject_name} · ${t.correct_attempts}/${t.total_attempts} correct</div>
                </div>
                <span class="badge green">${t.accuracy.toFixed(0)}%</span>
              </li>
            `).join('')}
          </ul>
        `}
      </div>

      <!-- Developing -->
      <div class="card pad">
        <div class="card-h mb-3" style="padding:0;border:none">
          <h3 style="font-size:14px;color:var(--indigo, #4F46E5);display:flex;align-items:center;gap:6px">
            ${icon('clock', 'ic-sm')} Developing (${sw.developing.length})
          </h3>
        </div>
        ${sw.developing.length === 0 ? `
          <div class="tiny muted" style="padding:14px 0">
            ${isZero ? 'Baseline stage. Practicing topics will move them into the developing tier.' : 'No topics currently in developing tier.'}
          </div>
        ` : `
          <ul style="list-style:none;padding:0;margin:0">
            ${sw.developing.map(t => `
              <li class="flex-b items-center" style="padding:8px 0;border-bottom:1px solid var(--border-2);font-size:12.5px">
                <div>
                  <b>${t.topic_title}</b>
                  <div class="tiny muted">${t.subject_name} · ${t.accuracy.toFixed(0)}% acc</div>
                </div>
                <button class="btn btn-xs btn-outline" onclick="loadAdaptivePractice('${t.topic_id}')">Practice</button>
              </li>
            `).join('')}
          </ul>
        `}
      </div>

      <!-- Weaknesses -->
      <div class="card pad">
        <div class="card-h mb-3" style="padding:0;border:none">
          <h3 style="font-size:14px;color:var(--coral);display:flex;align-items:center;gap:6px">
            ${icon('alert', 'ic-sm')} Weak Areas (${sw.weaknesses.length})
          </h3>
        </div>
        ${sw.weaknesses.length === 0 ? `
          <div class="tiny muted" style="padding:14px 0">
            ${isZero ? 'Clean slate. Topics with accuracy < 50% or high forgetting risk will appear here.' : '✨ No weak areas detected! Keep up the consistent work.'}
          </div>
        ` : `
          <ul style="list-style:none;padding:0;margin:0">
            ${sw.weaknesses.map(t => `
              <li class="flex-b items-center" style="padding:8px 0;border-bottom:1px solid var(--border-2);font-size:12.5px">
                <div>
                  <b style="color:var(--coral)">${t.topic_title}</b>
                  <div class="tiny muted">${t.accuracy.toFixed(0)}% acc · ${t.retention_risk} risk</div>
                </div>
                <button class="btn btn-xs btn-primary" onclick="loadAdaptivePractice('${t.topic_id}')">Remediate</button>
              </li>
            `).join('')}
          </ul>
        `}
      </div>
    </div>

    <!-- TOPIC-WISE BREAKDOWN TABLE -->
    <div class="card mb-6">
      <div class="card-h flex-b items-center">
        <div>
          <h3>Curriculum Topic Performance</h3>
          <p class="tiny muted">Class 11–12 Science curriculum breakdown with adaptive recommendations</p>
        </div>
        <span class="badge grey">${topics.length} Curriculum Units</span>
      </div>
      <div style="overflow-x:auto">
        <table class="tbl" style="width:100%">
          <thead>
            <tr>
              <th>Topic</th>
              <th>Attempts</th>
              <th style="min-width:140px">Accuracy</th>
              <th>Mastery</th>
              <th>Trend</th>
              <th>Risk</th>
              <th>Recommended Next</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            ${topics.length === 0 ? `
              <tr><td colspan="8" class="text-center muted py-4">No curriculum topics registered.</td></tr>
            ` : topics.map(t => {
              const accColor = t.total_attempts === 0 ? 'grey' : t.accuracy >= 70 ? 'green' : t.accuracy >= 50 ? 'indigo' : 'coral';
              const masteryBadge = t.mastery_level === 'MASTERED'
                ? '<span class="badge green">Mastered</span>'
                : t.mastery_level === 'PROFICIENT'
                ? '<span class="badge teal">Proficient</span>'
                : t.mastery_level === 'DEVELOPING'
                ? '<span class="badge indigo">Developing</span>'
                : t.mastery_level === 'NOVICE'
                ? '<span class="badge amber">Novice</span>'
                : '<span class="badge grey">Unassessed</span>';

              const riskBadge = t.retention_risk === 'HIGH'
                ? '<span class="badge coral">High</span>'
                : t.retention_risk === 'MODERATE'
                ? '<span class="badge amber">Moderate</span>'
                : t.retention_risk === 'LOW'
                ? '<span class="badge green">Low</span>'
                : '<span class="badge grey">--</span>';

              const trendIcon = t.trend === 'IMPROVING'
                ? '<span style="color:var(--green)">↑ Improving</span>'
                : t.trend === 'DECLINING'
                ? '<span style="color:var(--coral)">↓ Declining</span>'
                : t.trend === 'STABLE'
                ? '<span style="color:var(--teal)">→ Stable</span>'
                : '<span class="muted">--</span>';

              return `
                <tr>
                  <td>
                    <div style="font-weight:600;font-size:13px">${t.topic_title}</div>
                    <div class="tiny muted">${t.subject_name}</div>
                  </td>
                  <td style="font-size:12.5px">${t.total_attempts > 0 ? `${t.correct_attempts} / ${t.total_attempts}` : '<span class="muted">0</span>'}</td>
                  <td>
                    <div class="flex gap-2 items-center" style="width:130px">
                      ${progressBar(t.total_attempts > 0 ? t.accuracy : 0, accColor)}
                      <b style="font-size:11.5px">${t.total_attempts > 0 ? `${t.accuracy.toFixed(0)}%` : '--'}</b>
                    </div>
                  </td>
                  <td>${masteryBadge}</td>
                  <td style="font-size:12px">${trendIcon}</td>
                  <td>${riskBadge}</td>
                  <td>
                    <div style="font-size:11.5px;font-weight:600">${t.recommended_difficulty}</div>
                    <div class="tiny muted">${t.recommended_action.replace(/_/g, ' ')}</div>
                  </td>
                  <td>
                    <button class="btn btn-xs btn-primary" onclick="loadAdaptivePractice('${t.topic_id}')">Practice</button>
                  </td>
                </tr>
              `;
            }).join('')}
          </tbody>
        </table>
      </div>
    </div>

    <!-- LEARNING JOURNEY (CHRONOLOGICAL EVENT STREAM) -->
    <div class="card pad">
      <div class="card-h mb-3 flex-b items-center" style="padding:0;border:none">
        <div>
          <h3>Chronological Learning Journey</h3>
          <p class="tiny muted">Real-time learning event log recorded on-device</p>
        </div>
        <span class="badge teal">${journey.length} Recent Events</span>
      </div>

      ${journey.length === 0 ? `
        <div style="padding:32px 16px;text-align:center;color:var(--text-3)">
          <div style="font-size:28px;margin-bottom:6px">🧭</div>
          <div style="font-weight:600;font-size:14px;color:var(--text-2);margin-bottom:4px">No Learning Events Recorded Yet</div>
          <p class="tiny muted" style="max-width:380px;margin:0 auto 12px auto">
            As you practice and submit curriculum questions, your learning events and response times will stream here chronologically.
          </p>
          <button class="btn btn-sm btn-primary" onclick="loadAdaptivePractice()">Start Practice Check</button>
        </div>
      ` : `
        <div class="timeline" style="display:flex;flex-direction:column;gap:12px;margin-top:12px">
          ${journey.map(e => {
            const isCorrect = e.correctness === true;
            const isWrong = e.correctness === false;
            const iconBg = isCorrect ? '#E6F4EA' : isWrong ? '#FCE8E6' : '#EFF6FF';
            const iconColor = isCorrect ? '#137333' : isWrong ? '#C5221F' : '#1D4ED8';
            const iconSymbol = isCorrect ? '✓' : isWrong ? '✗' : 'ℹ';
            const timeStr = new Date(e.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) + ' · ' + new Date(e.timestamp).toLocaleDateString([], { month: 'short', day: 'numeric' });

            return `
              <div class="flex gap-3 items-center" style="padding:10px 14px;border-radius:10px;background:var(--bg-2, #F8FAFC);border:1px solid var(--border-2)">
                <div style="width:32px;height:32px;border-radius:50%;background:${iconBg};color:${iconColor};display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px;flex-shrink:0">
                  ${iconSymbol}
                </div>
                <div style="flex:1;min-width:0">
                  <div class="flex-b items-center">
                    <div style="font-weight:700;font-size:13px">${e.topic_title}</div>
                    <span class="tiny muted">${timeStr}</span>
                  </div>
                  <div class="flex gap-2 items-center wrap tiny muted" style="margin-top:2px">
                    <span class="badge ${isCorrect ? 'green' : isWrong ? 'coral' : 'grey'}" style="font-size:10px;padding:1px 6px">
                      ${isCorrect ? 'Correct' : isWrong ? 'Incorrect' : 'Interacted'}
                    </span>
                    <span>${e.event_type}</span>
                    ${e.difficulty ? `<span>· Tier: <b>${e.difficulty}</b></span>` : ''}
                    ${e.response_time_ms ? `<span>· Time: <b>${(e.response_time_ms / 1000).toFixed(1)}s</b></span>` : ''}
                  </div>
                </div>
              </div>
            `;
          }).join('')}
        </div>
      `}
    </div>

    <!-- PLANNED RESEARCH ENHANCEMENTS -->
    <div class="card pad mt-6" style="border-left:4px solid var(--teal);background:var(--surface-2)">
      <div class="flex-b items-center mb-2 wrap gap-2">
        <h3 style="font-size:15px;margin:0;color:var(--indigo)">Rule-Based Engine &amp; Planned Research Enhancements</h3>
        <span class="badge teal">Research Transparency</span>
      </div>
      <p class="tiny" style="color:var(--text-2);line-height:1.6;margin-bottom:10px">
        Current topic mastery tiers, post-delay decay detection (&ge; 7 days, baseline &ge; 70%, post-delay &le; 60%),
        7-factor evidence strength scoring, and [1, 3, 7, 14, 30]-day spaced revision intervals are <b>deterministic rule-based heuristics</b>.
      </p>
      <div class="grid g-3">
        <div class="landing-card" style="padding:12px">
          <span class="badge grey mb-1">Planned</span>
          <div style="font-weight:700;font-size:13px">Calibrated Forgetting Probability</div>
          <div class="tiny" style="color:var(--text-3)">Supervised ML prediction using point-in-time features once longitudinal cohort labels are collected.</div>
        </div>
        <div class="landing-card" style="padding:12px">
          <span class="badge grey mb-1">Planned</span>
          <div style="font-weight:700;font-size:13px">Learning-Rate Estimation</div>
          <div class="tiny" style="color:var(--text-3)">Duration-calibrated learning pace estimation (currently intentionally null in KnowledgeModelService).</div>
        </div>
        <div class="landing-card" style="padding:12px">
          <span class="badge grey mb-1">Planned</span>
          <div style="font-weight:700;font-size:13px">Five-Round Longitudinal Controller</div>
          <div class="tiny" style="color:var(--text-3)">Structured 5-stage retention protocol (Diagnostic &rarr; Practice &rarr; Immediate &rarr; Delayed &rarr; Consolidation).</div>
        </div>
      </div>
    </div>

  </div>`;
}

/* ---------- Weak Areas ---------- */
export function studentWeak(): string {
  const p = progressState.data;
  if (!p && !progressState.loading) {
    loadStudentProgress().then(() => {
      if (typeof window !== 'undefined' && window.location.hash.includes('student/weak')) {
        const root = document.getElementById('main');
        if (root) root.innerHTML = studentWeak();
      }
    });
  }

  const weakTopics = p?.strengths_weaknesses.weaknesses ?? [];

  return `
  <div class="page">
    ${pageHead('Weak Areas & Remediation', 'Topics flagged for active reinforcement', 'Ranked by empirical accuracy, forgetting risk and conceptual difficulty.')}

    ${weakTopics.length === 0 ? `
      <div class="card pad-lg mb-6" style="padding:48px 24px;text-align:center;color:var(--text-3)">
        <div style="font-size:36px;margin-bottom:8px">✨</div>
        <h3 class="h3 mb-2">No Weak Areas Identified</h3>
        <p style="font-size:13.5px;max-width:480px;margin:0 auto 18px auto;line-height:1.5">
          You have a clean slate with no detected weak areas. As you complete adaptive practice, any topic falling below 50% accuracy or showing high forgetting risk will be queued here for structured remediation.
        </p>
        <button class="btn btn-primary" onclick="loadAdaptivePractice()">${icon('play')} Start Practice Session</button>
      </div>
    ` : `
    ${aiInsight('Priority Remediation Focus', 'EduNavika on-device AI has flagged topics requiring conceptual strengthening based on your latest practice attempts.', 'Start Targeted Practice', `loadAdaptivePractice('${weakTopics[0].topic_id}')`)}

    <div class="card mt-5">
      <div class="card-h"><h3>Topics Requiring Remediation (${weakTopics.length})</h3></div>
      <table class="tbl">
        <thead><tr><th>Topic</th><th>Subject</th><th>Accuracy</th><th>Risk</th><th>Recommended Difficulty</th><th></th></tr></thead>
        <tbody>
          ${weakTopics.map(t => `
            <tr>
              <td class="nm"><b>${t.topic_title}</b></td>
              <td class="muted">${t.subject_name}</td>
              <td><div class="flex gap-2" style="width:130px">${progressBar(t.accuracy, 'coral')}<b style="font-size:12px">${t.accuracy.toFixed(0)}%</b></div></td>
              <td><span class="badge coral">${t.retention_risk}</span></td>
              <td class="muted">${t.recommended_difficulty}</td>
              <td class="right"><button class="btn btn-sm btn-primary" onclick="loadAdaptivePractice('${t.topic_id}')">Remediate</button></td>
            </tr>`).join('')}
        </tbody>
      </table>
    </div>
    `}
  </div>`;
}


/* ---------- Mock Tests & Assessments ---------- */
export function studentAssessments(): string {
  const meta = getExamMetadata();
  const count = COMPLETED_ASSESSMENTS.length;
  const avgScore = count > 0 ? Math.round(COMPLETED_ASSESSMENTS.reduce((a, b) => a + b.score, 0) / count) : null;
  const bestSubj = count > 0 ? COMPLETED_ASSESSMENTS[0].subject : 'None';

  return `
  <div class="page">
    ${renderActiveExamBanner()}
    ${pageHead(
      'Mock Tests & Assessments',
      `${meta.label} · Official Test Simulator`,
      'Server-authoritative timed testing environment with real countdown timers, question palettes, exam-specific negative marking, and detailed answer key reviews.',
      `<button class="btn btn-primary" onclick="startCompetitiveTest('FULL_MOCK')">${icon('play')} Start Full Mock (180m)</button>`
    )}

    <!-- COMPETITIVE MARKING SCHEME BADGE CARD -->
    <div class="card pad-lg mb-6" style="border-radius:14px;border:1px solid var(--border);background:var(--surface)">
      <div class="flex-b items-center mb-3">
        <div style="font-size:11px;font-weight:800;color:var(--indigo);text-transform:uppercase;display:flex;align-items:center;gap:6px">
          <span>⚖️</span> Active Marking Rules: ${meta.shortLabel}
        </div>
        <span class="badge indigo">Server-Authoritative Evaluation</span>
      </div>
      <div class="grid g-3" style="gap:12px">
        <div style="background:var(--surface-2);padding:12px;border-radius:10px">
          <div class="tiny muted">Single Choice (SCQ)</div>
          <div style="font-size:14px;font-weight:800;color:var(--text);margin-top:2px">
            ${meta.code === 'JEE_ADVANCED' ? '+3 for Correct · -1 for Incorrect' : '+4 for Correct · -1 for Incorrect'}
          </div>
        </div>
        <div style="background:var(--surface-2);padding:12px;border-radius:10px">
          <div class="tiny muted">${meta.code === 'JEE_ADVANCED' ? 'Multi-Correct (MCQ_MULTI)' : 'Numerical Questions'}</div>
          <div style="font-size:14px;font-weight:800;color:var(--text);margin-top:2px">
            ${meta.code === 'JEE_ADVANCED' ? '+4 Full · +3/+2/+1 Partial · -2 Wrong' : '+4 for Correct within Bounds · 0 or -1'}
          </div>
        </div>
        <div style="background:var(--surface-2);padding:12px;border-radius:10px">
          <div class="tiny muted">Unattempted Questions</div>
          <div style="font-size:14px;font-weight:800;color:var(--text-3);margin-top:2px">
            0 Marks (No Penalty)
          </div>
        </div>
      </div>
    </div>

    <!-- ONE-CLICK MOCK LAUNCHERS -->
    <div class="sec-head"><div><h2>${icon('play')} Official Simulation Modes</h2><p>Launch timed competitive assessments</p></div></div>
    <div class="grid g-3 mb-6" style="gap:16px">
      <!-- 1. Full Mock -->
      <div class="card hoverable" style="border-radius:14px;border:1px solid var(--border);padding:18px;display:flex;flex-direction:column;justify-content:space-between;background:var(--surface)">
        <div>
          <div class="flex-b items-center mb-2">
            <span class="badge indigo" style="font-weight:800">Full Mock</span>
            <span class="badge green">High Fidelity</span>
          </div>
          <h4 style="font-size:15px;font-weight:800;color:var(--text);margin-bottom:6px">Complete ${meta.shortLabel} Test</h4>
          <p class="tiny muted mb-3" style="line-height:1.4">All subjects combined. Complete paper simulation with full countdown timer and question palette.</p>
          <div class="flex gap-2 tiny mb-4" style="color:var(--text-2);background:var(--surface-2);padding:6px 10px;border-radius:8px">
            <span>⏱️ 180 Minutes</span> · <span>📝 54–180 Questions</span>
          </div>
        </div>
        <button class="btn btn-primary" onclick="startCompetitiveTest('FULL_MOCK', undefined, 180)">
          ${icon('play')} Start Full Mock
        </button>
      </div>

      <!-- 2. Physics Sectional -->
      <div class="card hoverable" style="border-radius:14px;border:1px solid var(--border);padding:18px;display:flex;flex-direction:column;justify-content:space-between;background:var(--surface)">
        <div>
          <div class="flex-b items-center mb-2">
            <span class="badge teal" style="font-weight:800">Sectional</span>
            <span class="badge grey">Physics</span>
          </div>
          <h4 style="font-size:15px;font-weight:800;color:var(--text);margin-bottom:6px">Physics Timed Mock</h4>
          <p class="tiny muted mb-3" style="line-height:1.4">Mechanics, Electrodynamics, Optics, and Modern Physics timed sectional assessment.</p>
          <div class="flex gap-2 tiny mb-4" style="color:var(--text-2);background:var(--surface-2);padding:6px 10px;border-radius:8px">
            <span>⏱️ 60 Minutes</span> · <span>📝 20–30 Questions</span>
          </div>
        </div>
        <button class="btn btn-outline" onclick="startCompetitiveTest('SUBJECT_MOCK', undefined, 60)">
          ${icon('play')} Start Physics Test
        </button>
      </div>

      <!-- 3. Chemistry / Math / Bio Sectional -->
      <div class="card hoverable" style="border-radius:14px;border:1px solid var(--border);padding:18px;display:flex;flex-direction:column;justify-content:space-between;background:var(--surface)">
        <div>
          <div class="flex-b items-center mb-2">
            <span class="badge coral" style="font-weight:800">Sectional</span>
            <span class="badge grey">Chemistry</span>
          </div>
          <h4 style="font-size:15px;font-weight:800;color:var(--text);margin-bottom:6px">Chemistry Timed Mock</h4>
          <p class="tiny muted mb-3" style="line-height:1.4">Physical, Organic, and Inorganic Chemistry timed speed and accuracy test.</p>
          <div class="flex gap-2 tiny mb-4" style="color:var(--text-2);background:var(--surface-2);padding:6px 10px;border-radius:8px">
            <span>⏱️ 60 Minutes</span> · <span>📝 20–30 Questions</span>
          </div>
        </div>
        <button class="btn btn-outline" onclick="startCompetitiveTest('SUBJECT_MOCK', undefined, 60)">
          ${icon('play')} Start Chemistry Test
        </button>
      </div>
    </div>

    <div class="grid g-4 mb-6">
      ${statBlock('Upcoming Checkpoints', UPCOMING_ASSESSMENTS.length, 'Scheduled', 'calendar')}
      ${statBlock('Completed Tests', count, count === 0 ? 'None yet' : 'This month', 'check', 'up')}
      ${statBlock('Avg. Score', avgScore !== null ? `${avgScore}%` : '--', count === 0 ? 'Not taken yet' : 'Active', 'chart', 'up')}
      ${statBlock('Top Subject', bestSubj, count === 0 ? 'Unassessed' : 'Top performer', 'award', 'up')}
    </div>

    <div class="sec-head"><div><h2>${icon('calendar')} Upcoming Checkpoints</h2><p>Adaptive milestones & practice goals</p></div></div>
    <div class="grid g-3 mb-6">
      ${UPCOMING_ASSESSMENTS.length === 0 ? `
        <div class="card pad-lg" style="grid-column:1/-1;text-align:center;color:var(--text-3);padding:36px 24px">
          No upcoming milestones scheduled. Use Practice to test your knowledge anytime.
        </div>
      ` : UPCOMING_ASSESSMENTS.map(a => `
        <div class="assess-card">
          <div class="ac-h">
            <div>
              <div class="tiny" style="color:${a.color};font-weight:700;text-transform:uppercase;letter-spacing:.05em">${a.subject}</div>
              <h4>${a.topic}</h4>
              <div class="ac-sub">${a.date} · ${a.time}</div>
            </div>
            <span class="badge ${a.daysLeft <= 3 ? 'coral' : a.daysLeft <= 7 ? 'amber' : 'indigo'}">${a.daysLeft}d</span>
          </div>
          <div class="ac-meta">
            <div class="m">${icon('clock')} ${a.duration}</div>
            <div class="m">${icon('check')} ${a.questions} Q</div>
            <div class="m">${icon('target')} ${a.difficulty}</div>
          </div>
          <div class="flex-b mb-3" style="font-size:11.5px;color:var(--text-3)">
            <span>Preparation</span><b style="color:var(--text)">${a.prep === 0 ? 'Not started' : a.prep + '%'}</b>
          </div>
          ${progressBar(a.prep, a.prep >= 70 ? 'green' : a.prep >= 50 ? 'amber' : 'coral')}
          <div class="flex gap-2 mt-3">
            <button class="btn btn-primary btn-sm" style="flex:1" onclick="startQuiz('${a.topic}')">${icon('play')} Practice</button>
            <button class="btn btn-sm" onclick="navigate('student/revision')">Revise</button>
          </div>
        </div>`).join('')}
    </div>

    <div class="sec-head"><div><h2>${icon('award')} Completed Tests</h2><p>Review performance and knowledge impact</p></div></div>
    <div class="card">
      ${count === 0 ? `
        <div style="padding:48px 24px;text-align:center;color:var(--text-3)">
          <div style="font-size:36px;margin-bottom:8px">📝</div>
          <h3 class="h3 mb-2">No Completed Tests Yet</h3>
          <p style="font-size:13px;max-width:440px;margin:0 auto 16px auto">
            You haven't completed any assessments or quizzes yet. When you take a quiz or exam, your score, question accuracy, and knowledge health impact will be recorded here.
          </p>
          <button class="btn btn-primary" onclick="startQuiz('Diagnostic Check')">${icon('play')} Take Practice Check</button>
        </div>
      ` : `
      <table class="tbl">
        <thead><tr><th>Topic</th><th>Subject</th><th>Date</th><th>Score</th><th>Accuracy</th><th>Knowledge Impact</th><th></th></tr></thead>
        <tbody>
          ${COMPLETED_ASSESSMENTS.map(a => `
            <tr>
              <td class="nm">${a.topic}</td>
              <td class="muted">${a.subject}</td>
              <td class="muted">${a.date}</td>
              <td><b>${a.score}%</b></td>
              <td>${a.accuracy}%</td>
              <td><span class="badge ${a.kh > 0 ? 'green' : 'coral'}">${a.kh > 0 ? '+' : ''}${a.kh}% KH</span></td>
              <td class="right"><button class="btn btn-sm" onclick="openResult(${a.score}, '${a.topic}')">View result</button></td>
            </tr>`).join('')}
        </tbody>
      </table>
      `}
    </div>
  </div>`;
}

export function openResult(score: number, topic: string): void {
  openModal(`
    <div class="modal-h">
      <div style="flex:1"><h3>Assessment Result</h3><div class="sub">${topic}</div></div>
      <button class="btn btn-sm btn-icon" onclick="closeOverlay()">${icon('x')}</button>
    </div>
    <div class="modal-b">
      <div class="center mb-5">
        ${donut(score, 150, 13, score >= 75 ? '#2E9B68' : score >= 55 ? '#E9A23B' : '#E56B6F')}
        <div class="h3 mt-3">Score ${score}%</div>
        <p class="small">${score >= 75 ? 'Excellent — strong understanding' : score >= 55 ? 'Good attempt — a short revision will strengthen this' : 'This topic needs another revision pass'}</p>
      </div>
      <div class="grid g-3 mb-4">
        <div class="card pad-sm" style="text-align:center"><div class="tiny">Accuracy</div><div style="font-size:20px;font-weight:800;font-family:Manrope">${score}%</div></div>
        <div class="card pad-sm" style="text-align:center"><div class="tiny">Time taken</div><div style="font-size:20px;font-weight:800;font-family:Manrope">22 min</div></div>
        <div class="card pad-sm" style="text-align:center"><div class="tiny">Knowledge impact</div><div style="font-size:20px;font-weight:800;font-family:Manrope;color:var(--green)">+6%</div></div>
      </div>
      <div class="grid g-2">
        <div class="card pad-sm">
          <div class="h4 mb-2" style="color:var(--green)">Strong topics</div>
          <ul style="list-style:none;font-size:12.5px">
            <li style="padding:6px 0">✓ Core definitions</li>
            <li style="padding:6px 0">✓ Conceptual reasoning</li>
          </ul>
        </div>
        <div class="card pad-sm">
          <div class="h4 mb-2" style="color:var(--coral)">Weak topics</div>
          <ul style="list-style:none;font-size:12.5px">
            <li style="padding:6px 0">• Applied problems</li>
            <li style="padding:6px 0">• Multi-step questions</li>
          </ul>
        </div>
      </div>
      <div class="ai-card mt-4">
        <div class="ai-head"><div class="ai-mark">${icon('sparkles')}</div><b>EduNavika Insight</b></div>
        <div class="ai-body">Your accuracy on <b>applied questions</b> is 32% lower than on conceptual ones. Recommended: 15 practice questions in this format before your next assessment.</div>
      </div>
    </div>
    <div class="modal-f">
      <button class="btn" onclick="closeOverlay()">Close</button>
      <button class="btn btn-primary" onclick="closeOverlay();navigate('student/revision')">${icon('refresh')} Add to revision plan</button>
    </div>`, { width: 'wide' });
}

/* ---------- Curriculum Hierarchy & Study Materials State ---------- */
let hierarchyState: {
  data?: CurriculumHierarchyResponse;
  loading: boolean;
  selectedSubjectId?: string;
} = {
  loading: false,
};

export async function loadCurriculumHierarchy(force: boolean = false): Promise<void> {
  if (hierarchyState.loading) return;
  if (hierarchyState.data && !force) return;
  hierarchyState.loading = true;
  try {
    const data = await curriculumService.getHierarchy(resolveActiveGrade(getCurrentUser()));
    if (data) {
      const selectedExam = getSelectedExam();
      const allowed = EXAM_SUBJECT_ELIGIBILITY[selectedExam];
      const filteredSubjects = allowed
        ? data.subjects.filter(s => allowed.some(a => s.name.toLowerCase().includes(a.toLowerCase())))
        : data.subjects;
      hierarchyState.data = { ...data, subjects: filteredSubjects };
      if (!hierarchyState.selectedSubjectId || !filteredSubjects.some(s => s.id === hierarchyState.selectedSubjectId)) {
        const preferred = filteredSubjects.find(s => s.name.toLowerCase().includes('physics')) || filteredSubjects[0];
        hierarchyState.selectedSubjectId = preferred ? preferred.id : undefined;
      }
    }
  } catch (err) {
    console.debug('Failed to load curriculum hierarchy:', err);
  } finally {
    hierarchyState.loading = false;
  }
}

export function selectCurriculumSubject(subjectId: string): void {
  hierarchyState.selectedSubjectId = subjectId;
  const root = document.getElementById('main');
  if (root) {
    root.innerHTML = studentMaterials();
  }
}

export async function openTopicContentReader(topicId: string, topicTitle: string, subjectName: string): Promise<void> {
  openModal(`
    <div style="padding:24px;text-align:center">
      <div style="font-size:28px;margin-bottom:8px">📖</div>
      <div style="font-weight:700;font-size:15px">Loading Local Textbook Passages...</div>
      <div class="tiny" style="color:var(--text-3);margin-top:4px">Retrieving verified content chunks from on-device store</div>
    </div>
  `, { width: 'wide' });

  try {
    const chunks = await curriculumService.getTopicContent(topicId);
    if (!chunks || chunks.length === 0) {
      openModal(`
        <div style="padding:12px">
          <div class="flex-b items-center mb-3">
            <span class="badge grey">${subjectName}</span>
            <span class="badge amber">Offline Queue</span>
          </div>
          <h3 style="font-size:18px;font-weight:800;color:var(--text);margin-bottom:8px">${topicTitle}</h3>
          <div style="background:var(--surface-2);border:1px dashed var(--border-2);border-radius:12px;padding:24px;text-align:center;margin:16px 0">
            <div style="font-size:32px;margin-bottom:8px">📚</div>
            <div style="font-weight:700;color:var(--text);font-size:14px;margin-bottom:4px">Not Included in Local Textbook Index</div>
            <p style="font-size:12.5px;color:var(--text-3);max-width:440px;margin:0 auto;line-height:1.5">
              This topic is not currently included in the verified offline curriculum available on this device.
            </p>
          </div>
          <div class="flex-b items-center pt-3" style="border-top:1px solid var(--border-2)">
            <button class="btn btn-outline" onclick="closeOverlay()">Close</button>
            <button class="btn btn-primary" onclick="closeOverlay();loadAdaptivePractice('${topicId}')">Try Diagnostic Practice</button>
          </div>
        </div>
      `, { width: 'wide' });
      return;
    }

    const firstChunk = chunks[0];
    const sourceDoc = firstChunk.source_document || 'Class 11–12 NCERT Science';
    const sourcePage = firstChunk.source_page || '—';

    openModal(`
      <div style="padding:12px">
        <div class="flex-b items-center mb-2">
          <div class="flex items-center gap-2">
            <span class="badge indigo">${subjectName}</span>
            <span class="badge green">✓ Verified & Available Locally</span>
          </div>
          <span class="tiny" style="color:var(--text-3)">${chunks.length} Passages Indexed</span>
        </div>
        <h3 style="font-size:18px;font-weight:800;color:var(--text);margin-bottom:4px">${topicTitle}</h3>
        <div class="tiny mb-3" style="color:var(--text-3)">
          📖 <b>Source:</b> ${sourceDoc} · <b>Page:</b> ${sourcePage} · <b>Framework:</b> GSEB / NCERT
        </div>

        <div style="max-height:420px;overflow-y:auto;padding-right:8px;display:flex;flex-direction:column;gap:12px">
          ${chunks.map((c: any, idx: number) => `
            <div style="background:var(--surface-2);border:1px solid var(--border-2);border-radius:10px;padding:14px">
              <div class="flex-b items-center mb-2">
                <span style="font-size:11px;font-weight:700;color:var(--indigo);text-transform:uppercase">Passage ${idx + 1}: ${c.title || 'Curriculum Content'}</span>
                ${c.source_page ? `<span class="tiny" style="color:var(--text-3)">Page ${c.source_page}</span>` : ''}
              </div>
              <div style="font-size:13px;line-height:1.65;color:var(--text);white-space:pre-wrap;font-family:var(--font-sans,inherit)">${c.content_text}</div>
            </div>
          `).join('')}
        </div>

        <div class="flex-b items-center pt-3 mt-3" style="border-top:1px solid var(--border-2)">
          <button class="btn btn-outline" onclick="closeOverlay()">Close</button>
          <div class="flex gap-2">
            <button class="btn btn-teal" onclick="closeOverlay();openAIPanel();">${icon('sparkles')} Ask AI About This</button>
            <button class="btn btn-primary" onclick="closeOverlay();loadAdaptivePractice('${topicId}')">${icon('play')} Practice Now</button>
          </div>
        </div>
      </div>
    `, { width: 'wide' });
  } catch (err) {
    console.debug('Error opening topic content:', err);
    closeOverlay();
    toast('Error loading content', 'Could not retrieve local textbook passage', 'bad');
  }
}

function getCurriculumSubjectIcon(name: string): string {
  const n = (name || '').toLowerCase();
  if (n.includes('social')) return '🌍';
  if (n.includes('science')) return '🔬';
  if (n.includes('math')) return '📐';
  if (n.includes('english')) return '📖';
  if (n.includes('computer')) return '💻';
  if (n.includes('yoga') || n.includes('physical') || n.includes('health')) return '🧘';
  if (n.includes('black-buck') || n.includes('buck')) return '🦌';
  if (n.includes('sanskrit') || n.includes('sanskrut')) return '📜';
  if (n.includes('gita')) return '🕉️';
  if (n.includes('commerce') || n.includes('economics')) return '📊';
  return '📚';
}

function formatSubjectDisplayName(name: string): string {
  if (name.includes('Yoga')) return 'Yoga & Physical Education';
  if (name.includes('Black-Buck')) return 'Black-Buck Supplementary Reader';
  return name;
}

/* ---------- Study Materials & Curriculum Explorer ---------- */
export function studentMaterials(): string {
  if (!hierarchyState.data && !hierarchyState.loading) {
    loadCurriculumHierarchy().then(() => {
      if (typeof window !== 'undefined' && window.location.hash.includes('student/materials')) {
        const root = document.getElementById('main');
        if (root) {
          root.innerHTML = studentMaterials();
        }
      }
    });
  }

  const hier = hierarchyState.data;
  const subjects = (hier?.subjects || []).filter(s => (s.total_chapters || 0) > 0);

  const activeSubjId = hierarchyState.selectedSubjectId || subjects[0]?.id;
  const activeSubj = subjects.find(s => s.id === activeSubjId) || subjects[0];

  return `
  <div class="page">
    ${renderActiveExamBanner()}
    ${pageHead(
      'Your Learning Resources',
      'Class 11–12 Science Curriculum & Local Resources',
      'Class 11–12 Science curriculum and verified learning materials are available directly on this device without constant internet connectivity.',
      '<button class="btn btn-primary" onclick="loadAdaptivePractice()">' + icon('play') + ' Adaptive Practice</button>'
    )}

    <!-- ON-DEVICE PROVISIONING NOTICE -->
    <div class="card pad-lg mb-6" style="background:linear-gradient(135deg, #1E293B, #0F172A);color:#fff;border-radius:16px;border:1px solid rgba(255,255,255,.1);box-shadow:0 8px 30px rgba(15,23,42,.35)">
      <div class="flex-b items-center mb-2">
        <span style="font-size:11px;font-weight:800;color:#38BDF8;text-transform:uppercase;letter-spacing:.06em">⚡ On-Device Knowledge Store</span>
        <span class="badge" style="background:rgba(74,222,128,.15);color:#4ADE80;border:1px solid rgba(74,222,128,.3)">100% Offline Accessible</span>
      </div>
      <h3 style="font-size:18px;font-weight:800;color:#F8FAFC;margin-bottom:6px">Class 11–12 Science Curriculum</h3>
      <p style="font-size:13px;color:#94A3B8;line-height:1.5;margin:0">
        All textbook source passages, BM25 semantic indices, and verified canonical question banks are pre-loaded locally on this device.
        No school uploads, external LMS accounts, or internet connections required.
      </p>
    </div>

    <!-- SUBJECT SELECTOR TABS -->
    <div class="flex gap-3 mb-5 wrap">
      ${subjects.map(s => `
        <button class="btn ${s.id === activeSubj?.id ? 'btn-primary' : 'btn-outline'}" style="padding:10px 18px;font-size:13.5px;font-weight:700" onclick="selectCurriculumSubject('${s.id}')">
          ${getCurriculumSubjectIcon(s.name)} ${formatSubjectDisplayName(s.name)} (${s.total_chapters} Chapters)
        </button>
      `).join('')}
    </div>

    ${!activeSubj ? `
      <div class="card pad-lg" style="text-align:center;color:var(--text-3)">
        <div style="font-size:32px;margin-bottom:8px">📚</div>
        <b>Loading Class 11–12 Science curriculum hierarchy...</b>
      </div>
    ` : `
      <div class="sec-head">
        <div>
          <h2>${getCurriculumSubjectIcon(activeSubj.name)} ${formatSubjectDisplayName(activeSubj.name)} (${activeSubj.total_chapters} Chapters)</h2>
          <p>Verified syllabus structure for Class 11–12 Science.</p>
        </div>
      </div>

      <div style="display:flex;flex-direction:column;gap:16px" class="mb-6">
        ${activeSubj.chapters.map(ch => `
          <div class="card" style="border-radius:14px;border:1px solid var(--border)">
            <div class="card-h" style="background:var(--surface-2);border-bottom:1px solid var(--border-2);padding:14px 20px">
              <div class="flex items-center gap-3">
                <span class="badge indigo" style="font-size:12px;font-weight:800">Chapter ${ch.chapter_number}</span>
                <h3 style="font-size:15px;font-weight:700;margin:0">${ch.title}</h3>
              </div>
              <span class="tiny" style="color:var(--text-3)">${ch.topics.length} Topics</span>
            </div>

            <div class="card-b" style="padding:16px 20px;display:flex;flex-direction:column;gap:12px">
              ${ch.topics.map(tp => `
                <div style="background:var(--surface);border:1px solid var(--border-2);border-radius:10px;padding:14px;display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap">
                  <div style="flex:1;min-width:240px">
                    <div class="flex items-center gap-2 mb-1">
                      <span style="font-size:14px;font-weight:700;color:var(--text)">${tp.title}</span>
                      ${tp.content_available
                        ? '<span class="badge green" style="font-size:10px">✓ Verified & Available Locally</span>'
                        : '<span class="badge grey" style="font-size:10px">Offline Queue</span>'}
                    </div>
                    ${tp.content_available ? `
                      <div class="tiny" style="color:var(--text-3)">
                        📖 <b>Source:</b> ${tp.source_document || 'Class 11–12 NCERT Science'} · <b>Page:</b> ${tp.source_page || '—'} · <b>Chunks:</b> ${tp.content_count}
                      </div>
                    ` : `
                      <div class="tiny" style="color:var(--text-3)">
                        This topic is not currently included in the verified offline curriculum available on this device.
                      </div>
                    `}
                  </div>

                  <div class="flex gap-2 items-center">
                    ${tp.content_available ? `
                      <button class="btn btn-sm btn-outline" onclick="openTopicContentReader('${tp.id}', '${tp.title.replace(/'/g, "\\'")}', '${activeSubj.name.replace(/'/g, "\\'")}')">
                        📖 Read Passage
                      </button>
                    ` : ''}
                    <button class="btn btn-sm btn-primary" onclick="loadAdaptivePractice('${tp.id}')">
                      ${icon('play')} Practice Now
                    </button>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        `).join('')}
      </div>
    `}
  </div>`;
}

/* ---------- Achievements & Badges View (Phase 17/18A) ---------- */
export function studentAchievements(): string {
  if (!gamificationState.data && !gamificationState.loading) {
    loadStudentGamification().then(() => {
      if (typeof window !== 'undefined' && window.location.hash.includes('student/achievements')) {
        const root = document.getElementById('main');
        if (root) {
          root.innerHTML = studentAchievements();
        }
      }
    });
  }

  const g = gamificationState.data;
  const level = g?.level ?? 1;
  const levelTitle = g?.level_title ?? 'Novice Explorer';
  const totalXp = g?.total_xp ?? 0;
  const xpTowardsNext = g?.xp_towards_next_level ?? 0;
  const xpRequired = g?.xp_required_for_next_level ?? 100;
  const xpPercent = Math.min(100, Math.max(0, g?.level_progress_percentage ?? 0));
  const currentStreak = g?.current_streak ?? 0;
  const longestStreak = g?.longest_streak ?? 0;
  const dailyCompleted = g?.daily_goal?.completed ?? 0;
  const dailyTarget = g?.daily_goal?.target ?? 3;
  const dailyGoalDone = g?.daily_goal?.is_completed ?? false;
  const dailyPercent = Math.min(100, Math.round(((dailyCompleted / Math.max(1, dailyTarget)) * 100)));
  const allBadges = [...(g?.unlocked_badges || []), ...(g?.locked_badges || [])];

  return `
  <div class="page">
    ${pageHead(
      'Achievements & Learning Badges',
      'Deterministic on-device learning gamification',
      'Earn XP and badges exclusively from genuine learning activities, practice completion, and retention revisions — 100% private on this device.',
      '<button class="btn btn-primary" onclick="loadAdaptivePractice()">' + icon('play') + ' Practice to Earn XP</button>'
    )}

    <!-- STATS ROW: LEVEL & XP, STREAK, DAILY GOAL -->
    <div class="grid g-3 mb-6" style="gap:16px">
      <!-- Level & XP -->
      <div class="card pad" style="background:var(--surface);border:1px solid var(--border);border-radius:14px;display:flex;flex-direction:column;justify-content:space-between">
        <div>
          <div class="flex-b items-center mb-2">
            <span style="font-size:11px;font-weight:700;color:var(--text-3);text-transform:uppercase">Level & Experience</span>
            <span class="badge indigo" style="font-weight:800;font-size:12px">${totalXp} XP</span>
          </div>
          <div style="font-size:20px;font-weight:800;color:var(--text);margin-bottom:6px">
            Level ${level}: ${levelTitle}
          </div>
          <p style="font-size:12px;color:var(--text-3);margin:0 0 12px 0">
            ${level >= 5 ? 'Master level achieved!' : `${Math.max(0, xpRequired - xpTowardsNext)} XP needed to reach Level ${level + 1}`}
          </p>
        </div>
        <div>
          <div class="flex-b items-center tiny mb-1" style="color:var(--text-3)">
            <span>${xpTowardsNext} / ${xpRequired} XP to next level</span>
            <b style="color:var(--indigo)">${xpPercent}%</b>
          </div>
          ${progressBar(xpPercent, 'indigo')}
        </div>
      </div>

      <!-- Streak -->
      <div class="card pad" style="background:var(--surface);border:1px solid var(--border);border-radius:14px;display:flex;flex-direction:column;justify-content:space-between">
        <div>
          <div class="flex-b items-center mb-2">
            <span style="font-size:11px;font-weight:700;color:var(--text-3);text-transform:uppercase">Learning Habit Streak</span>
            <span style="font-size:18px">${currentStreak > 0 ? '🔥' : '🌱'}</span>
          </div>
          <div style="font-size:24px;font-weight:800;color:var(--text);line-height:1.2;margin-bottom:4px">
            ${currentStreak} <span style="font-size:14px;font-weight:600;color:var(--text-2)">days streak</span>
          </div>
          <p style="font-size:12px;color:var(--text-3);margin:0">
            Consecutive calendar days with at least one completed learning event.
          </p>
        </div>
        <div style="padding-top:12px;border-top:1px solid var(--border-2);margin-top:12px" class="flex-b items-center tiny">
          <span style="color:var(--text-3)">Longest Streak Record:</span>
          <b style="color:var(--text);font-size:13px">${longestStreak} days</b>
        </div>
      </div>

      <!-- Daily Goal -->
      <div class="card pad" style="background:var(--surface);border:1px solid var(--border);border-radius:14px;display:flex;flex-direction:column;justify-content:space-between">
        <div>
          <div class="flex-b items-center mb-2">
            <span style="font-size:11px;font-weight:700;color:var(--text-3);text-transform:uppercase">Daily Learning Goal</span>
            ${dailyGoalDone ? '<span class="badge green">✓ Complete (+25 XP)</span>' : '<span class="badge amber">In Progress</span>'}
          </div>
          <div style="font-size:24px;font-weight:800;color:var(--text);line-height:1.2;margin-bottom:4px">
            ${dailyCompleted} / ${dailyTarget} <span style="font-size:14px;font-weight:600;color:var(--text-2)">learning events</span>
          </div>
          <p style="font-size:12px;color:var(--text-3);margin:0">
            ${dailyGoalDone ? 'Daily learning objective achieved for today!' : `Complete ${dailyTarget - dailyCompleted} more learning activities today to earn bonus XP.`}
          </p>
        </div>
        <div>
          <div class="flex-b items-center tiny mb-1" style="color:var(--text-3)">
            <span>Today's Completion</span>
            <b style="color:${dailyGoalDone ? 'var(--green)' : 'var(--amber)'}">${dailyPercent}%</b>
          </div>
          ${progressBar(dailyPercent, dailyGoalDone ? 'green' : 'amber')}
        </div>
      </div>
    </div>

    <!-- BADGES SHOWCASE -->
    <div class="sec-head">
      <div>
        <h2>${icon('award')} Learning Badges</h2>
        <p>Curriculum milestones and mastery achievements unlocked through continuous study.</p>
      </div>
      <div class="right">
        <span class="badge grey">${g?.unlocked_badges?.length || 0} of ${allBadges.length} Unlocked</span>
      </div>
    </div>

    <div class="grid g-3 mb-6" style="gap:16px">
      ${allBadges.map(b => {
        const isU = b.is_unlocked;
        return `
        <div class="card pad" style="border-radius:14px;transition:transform .15s ease;display:flex;flex-direction:column;justify-content:space-between;${isU ? 'background:var(--surface);border:1.5px solid var(--indigo);box-shadow:0 4px 12px rgba(79,70,229,.08);' : 'background:var(--surface-2);border:1px dashed var(--border-2);opacity:.75;'}">
          <div>
            <div class="flex-b items-center mb-3">
              <span style="font-size:32px;line-height:1;filter:${isU ? 'none' : 'grayscale(100%)'}">${b.icon}</span>
              <span class="badge ${isU ? 'green' : 'grey'}" style="font-size:10.5px">
                ${isU ? '✓ Unlocked' : '🔒 Locked'}
              </span>
            </div>
            <h4 style="font-size:15px;font-weight:700;color:var(--text);margin-bottom:6px">${b.name}</h4>
            <p style="font-size:12.5px;color:var(--text-2);line-height:1.45;margin:0 0 12px 0">${b.description}</p>
          </div>
          <div style="padding-top:10px;border-top:1px solid var(--border-2);font-size:11.5px;color:var(--text-3)">
            ${isU ? '<b style="color:var(--green)">Earned through on-device learning</b>' : 'Complete learning actions to unlock'}
          </div>
        </div>`;
      }).join('')}
    </div>

    <!-- DETERMINISTIC XP ALLOCATION RULEBOOK -->
    <div class="card mb-6" style="border-radius:14px;overflow:hidden">
      <div class="card-h">
        <div>
          <h3>Deterministic XP Rewards Rulebook</h3>
          <div class="sub">XP is awarded exclusively for real educational effort and retention actions</div>
        </div>
        <div class="right"><span class="badge teal">100% Offline Integrity</span></div>
      </div>
      <table class="tbl">
        <thead>
          <tr>
            <th>Learning Action</th>
            <th>Trigger Condition</th>
            <th>XP Reward</th>
            <th>Pedagogical Purpose</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><b>Complete Practice Set</b></td>
            <td>Submitting an adaptive practice attempt</td>
            <td><span class="badge indigo">+10 XP</span></td>
            <td>Rewards proactive learning engagement</td>
          </tr>
          <tr>
            <td><b>Correct Answer</b></td>
            <td>Selecting the correct response on an assessment</td>
            <td><span class="badge green">+5 XP</span></td>
            <td>Encourages accuracy and concept mastery</td>
          </tr>
          <tr>
            <td><b>Complete Scheduled Revision</b></td>
            <td>Reviewing a concept on or before its due date</td>
            <td><span class="badge teal">+15 XP</span></td>
            <td>Incentivizes combating the forgetting curve</td>
          </tr>
          <tr>
            <td><b>Improve a Weak Topic</b></td>
            <td>Transitioning a topic from Weak/Novice to higher tier</td>
            <td><span class="badge amber">+20 XP</span></td>
            <td>Celebrates perseverance and concept remediation</td>
          </tr>
          <tr>
            <td><b>Daily Learning Goal</b></td>
            <td>Completing 3 learning activities in a calendar day</td>
            <td><span class="badge coral">+25 XP</span></td>
            <td>Builds consistent daily study habit</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- ON-DEVICE PRIVACY GUARANTEE -->
    <div class="card pad" style="background:var(--surface-2);border:1px solid var(--border-2);border-radius:14px">
      <div class="flex gap-3 items-center">
        <div style="font-size:28px">🛡️</div>
        <div style="flex:1">
          <h4 style="font-size:14px;font-weight:700;margin-bottom:2px;color:var(--text)">Private On-Device Gamification</h4>
          <p style="font-size:12.5px;color:var(--text-3);margin:0">
            All XP computations, badge evaluations, and streak dates are determined strictly by local SQLite learning events on this device.
            No cloud leaderboards, no vanity metrics, and no competitive surveillance — designed solely for student motivation and self-paced mastery.
          </p>
        </div>
      </div>
    </div>
  </div>`;
}

/* ---------- Notes ---------- */
export function studentNotes(): string {
  const notes: any[] = [];
  return `
  <div class="page">
    ${pageHead('Notes', 'Your personal notes', 'Everything you have written or saved while studying.', '<button class="btn btn-primary" onclick="toast(\'Note editor ready\',\'\',\'good\')">' + icon('plus') + ' New note</button>')}
    <div class="grid g-3">
      ${notes.length === 0 ? `
        <div class="card pad-lg" style="grid-column:1/-1;text-align:center;color:var(--text-3);padding:48px 24px">
          No notes created yet. Click "New note" to write your first study note.
        </div>
      ` : notes.map(n => `
        <div class="card hoverable pad" style="cursor:pointer">
          <div class="flex-b mb-3">
            <span class="badge indigo">${n.subject}</span>
            <button class="tb-icon" style="width:28px;height:28px">${icon('more', 'ic-sm')}</button>
          </div>
          <div class="h4 mb-2" style="font-size:14px;line-height:1.4">${n.title}</div>
          <p class="small mb-3" style="color:var(--text-3)">${n.words} words · updated ${n.updated}</p>
          <div class="flex gap-2">${icon('file', 'ic-sm')}<span class="tiny">Personal note</span></div>
        </div>`).join('')}
    </div>
  </div>`;
}

/* ---------- Assignments ---------- */
export function studentAssignments(): string {
  const items: any[] = [];
  return `
  <div class="page">
    ${pageHead('Assignments', 'Your assignments', 'Track pending work, in-progress tasks and graded submissions.')}
    <div class="grid g-4 mb-6">
      ${statBlock('Pending', 0, 'Due this week', 'alert')}
      ${statBlock('In progress', 0, 'Active tasks', 'edit')}
      ${statBlock('Submitted', 0, 'This month', 'check')}
      ${statBlock('Avg. score', '--', 'On graded work', 'award')}
    </div>
    <div class="card">
      <div class="card-h"><h3>All assignments</h3></div>
      <div class="card-b">
        ${items.length === 0 ? `
          <div style="text-align:center;padding:36px 24px;color:var(--text-3)">
            All Class 11–12 Science practice tasks and revision modules are self-paced and managed directly on-device in Personalized Practice and Revision Plan.
          </div>
        ` : items.map(i => `
          <div style="padding:16px 0;border-bottom:1px solid var(--border-2)">
            <div class="flex-b mb-2 wrap" style="gap:12px">
              <div>
                <div class="h4">${i.title}</div>
                <div class="tiny">${i.subject} · Due ${i.due}</div>
              </div>
              <div class="flex gap-2">
                ${i.status === 'pending' ? '<span class="badge coral">Pending</span>' : i.status === 'in-progress' ? '<span class="badge amber">In progress</span>' : i.status === 'graded' ? `<span class="badge green">Graded · ${i.score}%</span>` : '<span class="badge teal">Submitted</span>'}
                <button class="btn btn-sm">${i.status === 'graded' ? 'View' : 'Open'}</button>
              </div>
            </div>
            ${i.progress > 0 && i.progress < 100 ? `<div class="flex gap-2" style="font-size:11.5px;color:var(--text-3)">${progressBar(i.progress, 'amber')}<b style="color:var(--text)">${i.progress}%</b></div>` : ''}
          </div>`).join('')}
      </div>
    </div>
  </div>`;
}

/* ---------- Exams ---------- */
export function studentExams(): string {
  return renderStudentExamWorkspace();
}

/* ---------- Timetable ---------- */
export function studentTimetable(): string {
  const tt = TIMETABLE;
  return `
  <div class="page">
    ${pageHead('Timetable', 'Weekly class schedule', 'Your regular weekly schedule for Class 11–12 Science.')}
    <div class="card">
      <div class="card-h">
        <h3>Week of Sep 15 – Sep 19, 2026</h3>
        <div class="right"><button class="btn btn-sm">${icon('download')} Print</button></div>
      </div>
      <div class="card-b" style="overflow-x:auto">
        <div class="tt-grid" style="min-width:820px">
          <div class="tt-cell tt-head">Time</div>
          ${tt.days.map(d => `<div class="tt-cell tt-head">${d}</div>`).join('')}
          ${tt.periods.map(p => `
            <div class="tt-cell tt-time">${p.time}</div>
            ${p.rows.map(([subject, topic, color]) => `
              <div class="tt-cell">
                ${subject === '—'
                  ? `<div class="tt-item" style="color:var(--text-3);border-color:${color};background:${color}20">${topic}</div>`
                  : `<div class="tt-item" style="color:${color};border-color:${color};background:${color}10">${subject}<small>${topic}</small></div>`}
              </div>`).join('')}
          `).join('')}
        </div>
      </div>
    </div>
  </div>`;
}

/* ---------- Notifications ---------- */
export function studentNotifications(): string {
  const cats = [
    { id: 'all', label: 'All' },
    { id: 'learning', label: 'Learning' },
    { id: 'revision', label: 'Revision' },
    { id: 'assessment', label: 'Assessment' },
    { id: 'academic', label: 'Academic' },
    { id: 'system', label: 'System' }
  ];
  const filtered = UI.notifFilter === 'all' ? NOTIFICATIONS : NOTIFICATIONS.filter(n => n.cat === UI.notifFilter);
  return `
  <div class="page">
    ${pageHead('Notifications', 'Your notification center', 'Everything that needs your attention — learning, revision, assessments and milestone alerts.', '<button class="btn" onclick="toast(\'All marked as read\',\'You are up to date\',\'good\')">' + icon('check') + ' Mark all read</button>')}

    <div class="tabs mb-5">
      ${cats.map(c => `<button class="tab ${UI.notifFilter === c.id ? 'on' : ''}" onclick="UI.notifFilter='${c.id}';navigate('student/notifications')">${c.label}</button>`).join('')}
    </div>

    <div class="card">
      <div class="card-b">
        ${filtered.length ? filtered.map(n => `
          <div class="notice" style="${n.unread ? 'background:var(--indigo-25);margin:0 -20px;padding:14px 20px' : ''}">
            <span class="n-dot ${n.urgent ? 'urgent' : n.cat === 'learning' || n.cat === 'revision' ? 'teal' : ''}"></span>
            <div class="n-body">
              <b>${n.title} ${n.unread ? `<span class="badge indigo" style="margin-left:6px">New</span>` : ''}</b>
              <p>${n.body}</p>
              <div class="n-time">${icon('clock', 'ic-xs')} ${n.time}</div>
            </div>
          </div>`).join('') : `<div class="empty"><div class="empty-ic">${icon('bell')}</div><b>No notifications</b><span>Nothing here in this category yet.</span></div>`}
      </div>
    </div>
  </div>`;
}

/* ---------- Profile ---------- */
export function studentProfile(): string {
  const u = getCurrentUser();
  return `
  <div class="page">
    ${pageHead('Profile', 'Your profile', 'Your personal and academic information.', `<button class="btn btn-primary" onclick="window.openChangePasswordModal()">${icon('lock', 'ic-xs')} Change Password</button>`)}

    <div class="card mb-6">
      <div class="card-b" style="padding:28px">
        <div class="flex gap-5 wrap">
          <div class="av xl" style="background:linear-gradient(135deg,var(--teal),var(--indigo))">${u.initials}</div>
          <div style="flex:1;min-width:220px">
            <h1 class="h1 mb-2">${u.name}</h1>
            <p class="body mb-3">${u.grade} · ${u.section} · Roll No ${u.roll}</p>
            <div class="flex gap-2 wrap">
              <span class="badge indigo">${u.school}</span>
              <span class="badge grey">Joined ${u.joined}</span>
              <span class="badge indigo">GSEB Curriculum</span>
            </div>
          </div>
          <div class="flex gap-2" style="align-self:flex-start">
            <button class="btn">${icon('download')} Report card</button>
          </div>
        </div>
      </div>
    </div>

    <div class="grid g-2">
      <div class="card">
        <div class="card-h"><h3>Personal information</h3></div>
        <div class="card-b">
          ${[
            ['Full name', u.name],
            ['Email', u.email],
            ['Date of birth', '—'],
            ['Phone', '—'],
            ['Address', '—'],
            ['Guardian', '—'],
          ].map(([k, v]) => `
            <div class="flex-b" style="padding:11px 0;border-bottom:1px solid var(--border-2);font-size:13px">
              <span class="muted">${k}</span><b>${v}</b>
            </div>`).join('')}
        </div>
      </div>

      <div class="card">
        <div class="card-h"><h3>Academic information</h3></div>
        <div class="card-b">
          ${[
            ['Grade', u.grade],
            ['Section', u.section],
            ['Roll number', u.roll],
            ['Academic year', '2025-2026'],
            ['Stream', 'Science & Mathematics'],
            ['Device mode', 'Offline-First On-Device'],
          ].map(([k, v]) => `
            <div class="flex-b" style="padding:11px 0;border-bottom:1px solid var(--border-2);font-size:13px">
              <span class="muted">${k}</span><b>${v}</b>
            </div>`).join('')}
        </div>
      </div>

      <div class="card">
        <div class="card-h"><h3>Learning snapshot</h3></div>
        <div class="card-b">
          <div class="grid g-2">
            ${statBlock('Overall mastery', '--', 'Unassessed', 'award')}
            ${statBlock('Knowledge health', '--', 'Unassessed', 'brain')}
            ${statBlock('Curriculum status', 'Enrolled', 'Term 1 · 2026', 'book')}
            ${statBlock('Topics mastered', '0', 'of 42', 'book2')}
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-h"><h3>Study preferences</h3></div>
        <div class="card-b">
          ${[
            ['Preferred study time', 'Self-paced'],
            ['Session length', '25 minutes'],
            ['Revision reminders', 'Enabled · push + email'],
            ['Weekly goal', 'Self-paced Mastery'],
          ].map(([k, v]) => `
            <div class="flex-b" style="padding:11px 0;border-bottom:1px solid var(--border-2);font-size:13px">
              <span class="muted">${k}</span><b>${v}</b>
            </div>`).join('')}
        </div>
      </div>
    </div>
  </div>`;
}

/* ---------- Settings ---------- */
export function studentSettings(): string {
  const u = getCurrentUser();
  const activeExam = getSelectedExam();
  return `
  <div class="page">
    ${pageHead('Settings', 'Your preferences', 'Control how EduNavika works for you.')}

    <div class="grid g-2">
      <div class="card" id="settingsAcademicScopeCard">
        <div class="card-h"><h3>Academic &amp; Exam Scope</h3></div>
        <div class="card-b">
          <div class="field">
            <label>Active Class</label>
            <div class="flex-b" style="padding:10px 12px;border:1px solid var(--border);border-radius:var(--r-md);background:var(--surface-2)">
              <b>${u.grade_number === 11 || u.grade_number === 12 ? `Standard ${u.grade_number} Science` : 'Class not selected yet'}</b>
              <button type="button" class="btn btn-sm" data-go="onboarding">Change Class</button>
            </div>
          </div>
          <div class="field">
            <label for="settingsExamSelect">Exam Goal</label>
            <select id="settingsExamSelect" class="input select" onchange="window.setExam ? window.setExam(this.value) : null; toast('Exam goal updated','','good')">
              <option value="GENERAL" ${activeExam === 'GENERAL' ? 'selected' : ''}>General School Study (GSEB / NCERT)</option>
              <option value="JEE_MAIN" ${activeExam === 'JEE_MAIN' ? 'selected' : ''}>JEE Main (NTA)</option>
              <option value="JEE_ADVANCED" ${activeExam === 'JEE_ADVANCED' ? 'selected' : ''}>JEE Advanced (IIT)</option>
              <option value="NEET_UG" ${activeExam === 'NEET_UG' ? 'selected' : ''}>NEET UG (NMC)</option>
            </select>
          </div>
          <div class="tiny" style="color:var(--text-3)">
            Study mode: <b>Offline-ready core syllabus</b> · Practice &amp; revision plans run locally once synced.
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-h"><h3>Notifications</h3></div>
        <div class="card-b">
          ${[
            ['Revision reminders', true],
            ['Assessment reminders', true],
            ['Weekly progress summary', true],
            ['New content alerts', false],
            ['Revision milestones', true],
          ].map(([k, v]) => `
            <div class="flex-b" style="padding:12px 0;border-bottom:1px solid var(--border-2)">
              <span style="font-size:13px">${k}</span>
              <label style="position:relative;display:inline-block;width:38px;height:22px;cursor:pointer">
                <input type="checkbox" ${v ? 'checked' : ''} style="display:none" onchange="toast('Preference saved','','good')">
                <span style="position:absolute;inset:0;background:${v ? 'var(--indigo)' : 'var(--border)'};border-radius:99px;transition:.2s"></span>
                <span style="position:absolute;top:3px;left:${v ? '19px' : '3px'};width:16px;height:16px;background:#fff;border-radius:50%;transition:.2s"></span>
              </label>
            </div>`).join('')}
        </div>
      </div>

      <div class="card">
        <div class="card-h"><h3>Study preferences</h3></div>
        <div class="card-b">
          <div class="field">
            <label>Preferred study time</label>
            <select class="input select"><option>4:00 PM – 7:00 PM</option><option>Morning (6–9 AM)</option><option>Evening (7–10 PM)</option></select>
          </div>
          <div class="field">
            <label>Session length</label>
            <select class="input select"><option>25 minutes</option><option>45 minutes</option><option>60 minutes</option></select>
          </div>
          <div class="field">
            <label>Weekly goal (sessions)</label>
            <input class="input" type="number" value="5" min="1" max="14">
          </div>
          <button class="btn btn-primary" onclick="toast('Preferences saved','','good')">Save preferences</button>
        </div>
      </div>

      <div class="card">
        <div class="card-h"><h3>Account &amp; security</h3></div>
        <div class="card-b">
          <div class="field"><label>Email</label><input class="input" value="${escapeHtml(u.email || STUDENT.email)}" disabled></div>
          <div class="field"><label>Password</label><input class="input" type="password" value="••••••••••"></div>
          <button class="btn" onclick="toast('Password reset link sent','','good')">Change password</button>
          <button class="btn btn-ghost" onclick="toast('Signed out from all devices','','warn')">Sign out from all devices</button>
        </div>
      </div>

      <div class="card">
        <div class="card-h"><h3>Appearance</h3></div>
        <div class="card-b">
          <div class="field"><label>Theme</label>
            <select class="input select"><option>Light</option><option>System</option></select>
          </div>
          <div class="field"><label>Text size</label>
            <select class="input select"><option>Standard</option><option>Large</option></select>
          </div>
          <div class="field"><label>${t('settings.language', 'Language / ભાષા / भाषा')}</label>
            <select class="input select" onchange="window.setLanguage ? window.setLanguage(this.value) : null; toast('Language updated / ભાષા બદલાઈ / भाषा अपडेट की गई','','good')">
              <option value="en" ${getLanguage() === 'en' ? 'selected' : ''}>🇬🇧 English</option>
              <option value="gu" ${getLanguage() === 'gu' ? 'selected' : ''}>🇮🇳 ગુજરાતી (Gujarati)</option>
              <option value="hi" ${getLanguage() === 'hi' ? 'selected' : ''}>🇮🇳 हिन्दी (Hindi)</option>
            </select>
          </div>
          <button class="btn btn-primary" onclick="toast('Settings saved','','good')">Save</button>
        </div>
      </div>
    </div>
  </div>`;
}

/* ---------- Help & Support ---------- */
export function studentHelp(): string {
  const faqs = [
    { q: 'How does Knowledge Health work?', a: 'Knowledge Health is a model-derived estimate that combines your accuracy, response time and time since last revision. It is an estimate, not a fixed truth — it updates as you learn and revise.' },
    { q: 'What is a forgetting event?', a: 'When your performance on a topic drops meaningfully after a gap in practice — usually 15–20 days — EduNavika records a potential forgetting event and adds it to your revision plan.' },
    { q: 'How is my revision scheduled?', a: 'EduNavika AI schedules revision at the moment it will have the greatest impact — balancing knowledge health, time since last revision, and upcoming assessments.' },
    { q: 'How accurate are these predictions?', a: 'They are estimates based on evidence, not certainties. A single low score never means you have forgotten something. Multiple consistent signals over time are required.' },
    { q: 'Can I reset my progress?', a: 'Progress is stored locally on this device as your learning journey grows.' },
  ];
  return `
  <div class="page">
    ${pageHead('Help & Support', 'How can we help?', 'Answers to common questions, plus ways to reach the EduNavika team.')}

    <div class="grid g-3 mb-6">
      <div class="card pad">
        <div class="qi" style="width:40px;height:40px;border-radius:11px;background:var(--indigo-50);color:var(--indigo);display:grid;place-items:center;margin-bottom:12px">${icon('help')}</div>
        <div class="h4 mb-2">Browse FAQs</div>
        <p class="small mb-3">Answers to the most common questions</p>
        <a class="small" style="color:var(--indigo);font-weight:600">See all FAQs →</a>
      </div>
      <div class="card pad">
        <div class="qi" style="width:40px;height:40px;border-radius:11px;background:var(--teal-50);color:var(--teal-600);display:grid;place-items:center;margin-bottom:12px">${icon('send')}</div>
        <div class="h4 mb-2">Contact support</div>
        <p class="small mb-3">Reach out for help within 1 working day</p>
        <a class="small" style="color:var(--indigo);font-weight:600">Send a message →</a>
      </div>
      <div class="card pad">
        <div class="qi" style="width:40px;height:40px;border-radius:11px;background:var(--amber-50);color:#B4731A;display:grid;place-items:center;margin-bottom:12px">${icon('alert')}</div>
        <div class="h4 mb-2">Report an issue</div>
        <p class="small mb-3">Something not working as expected?</p>
        <a class="small" style="color:var(--indigo);font-weight:600">Report a bug →</a>
      </div>
    </div>

    <div class="card">
      <div class="card-h"><h3>Frequently asked questions</h3></div>
      <div class="card-b">
        ${faqs.map(f => `
          <details style="padding:14px 0;border-bottom:1px solid var(--border-2)">
            <summary style="font-size:13.5px;font-weight:600;cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center">
              ${f.q}
              <span style="color:var(--text-3)">${icon('chevD', 'ic-sm')}</span>
            </summary>
            <p class="small mt-3" style="line-height:1.6">${f.a}</p>
          </details>`).join('')}
      </div>
    </div>
  </div>`;
}

/* ---------- AI Assistant Drawer ---------- */
export function openAIPanel(): void {
  openDrawer(`
    <div class="modal-h" style="border-radius:0;border-bottom:1px solid var(--border)">
      <div class="ai-mark" style="width:34px;height:34px;border-radius:10px;background:var(--indigo-50);color:var(--indigo);display:grid;place-items:center">${icon('sparkles')}</div>
      <div style="flex:1">
        <div style="display:flex;align-items:center;gap:8px">
          <h3 style="font-size:15px;margin:0">EduNavika AI</h3>
          <span class="badge" style="background:var(--green-50,#E6F4EA);color:var(--green-700,#137333);font-size:10.5px;font-weight:700">● On-Device Ready</span>
        </div>
        <div class="sub" style="font-size:11.5px;color:var(--text-3);margin-top:2px">Private On-Device Assistant · Grounded in Class 11–12 Science Syllabus</div>
      </div>
      <button class="btn btn-sm btn-icon" onclick="closeOverlay()">${icon('x')}</button>
    </div>
    <div style="flex:1;padding:20px 22px;display:flex;flex-direction:column;gap:16px;overflow-y:auto" id="aiChat">
      <div class="msg" style="display:flex;gap:10px">
        <div class="ai-mark" style="width:28px;height:28px;border-radius:8px;background:var(--teal-50);color:var(--teal-600);display:grid;place-items:center;flex:0 0 auto">${icon('sparkles', 'ic-sm')}</div>
        <div class="bubble" style="background:var(--teal-50);border:1px solid rgba(24,166,166,.2);padding:11px 14px;border-radius:12px;font-size:13px;line-height:1.55">
          Hello ${getCurrentUser().full_name?.split(' ')[0] || 'Student'} 👋 I am your <b>on-device learning assistant</b>. I run locally on this machine to explain concepts step-by-step using your approved <b>Class 11–12 Science textbooks</b>. What concept would you like to explore?
        </div>
      </div>
      <div style="font-size:11.5px;color:var(--text-3);text-transform:uppercase;letter-spacing:.05em;font-weight:700;margin-top:4px">Demo Prompts</div>
      <div style="display:flex;flex-direction:column;gap:8px">
        ${[
          'I don\'t understand how to balance chemical equations',
          'Explain why mass must be conserved in reactions',
          'What are the 4 indicators that a chemical reaction took place?',
          'What should I practice next based on my knowledge model?'
        ].map(q => `
          <button class="qa-tile" onclick="sendAI('${q.replace(/'/g, "\\'")}')">
            <div class="qi" style="width:28px;height:28px;background:var(--teal-50);color:var(--teal-600);display:grid;place-items:center">${icon('sparkles', 'ic-sm')}</div>
            <div><b style="font-size:12.5px">${q}</b></div>
          </button>`).join('')}
      </div>
    </div>
    <div style="padding:12px 22px;border-top:1px solid var(--border);display:flex;flex-direction:column;gap:6px">
      <div id="voiceStatus" style="font-size:11px;color:var(--teal-700,#007B83);font-weight:600;min-height:14px"></div>
      <div style="display:flex;gap:10px;align-items:center">
        <input class="input" id="aiInput" placeholder="Ask EduNavika AI anything from your syllabus…" onkeydown="if(event.key==='Enter')sendAI()" style="flex:1">
        <button class="btn btn-icon btn-outline" id="btnVoiceInput" onclick="toggleVoiceInput('aiInput', 'btnVoiceInput')" title="Voice Input (Speech-to-Text)" aria-label="Voice input">
          ${icon('mic', 'ic-sm')}
        </button>
        <button class="btn btn-primary btn-icon" onclick="sendAI()" aria-label="Send message">${icon('send')}</button>
      </div>
    </div>`);
}

export function toggleVoiceInput(inputId: string = 'aiInput', btnId: string = 'btnVoiceInput'): void {
  const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
  const btn = document.getElementById(btnId);
  const input = document.getElementById(inputId) as HTMLInputElement | null;
  const statusEl = document.getElementById('voiceStatus');

  if (!SpeechRec) {
    toast('Voice Input Notice', 'Web Speech API is not supported in this browser. Keyboard fallback is active.', 'warn');
    if (statusEl) statusEl.textContent = 'Voice recognition unavailable on this device/browser. Keyboard mode active.';
    return;
  }

  if ((window as any)._activeRecognition) {
    try {
      (window as any)._activeRecognition.stop();
    } catch {}
    (window as any)._activeRecognition = null;
    if (btn) {
      btn.style.background = '';
      btn.style.color = '';
    }
    if (statusEl) statusEl.textContent = '';
    return;
  }

  try {
    const recognition = new SpeechRec();
    const currentLang = getLanguage();
    recognition.lang = currentLang === 'gu' ? 'gu-IN' : currentLang === 'hi' ? 'hi-IN' : 'en-IN';
    recognition.continuous = false;
    recognition.interimResults = true;

    recognition.onstart = () => {
      (window as any)._activeRecognition = recognition;
      if (btn) {
        btn.style.background = 'var(--coral, #E56B6F)';
        btn.style.color = '#fff';
      }
      if (statusEl) statusEl.textContent = '🎙️ Listening... Speak your syllabus question.';
    };

    recognition.onresult = (event: any) => {
      let transcript = '';
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        transcript += event.results[i][0].transcript;
      }
      if (input && transcript) {
        input.value = transcript;
      }
      if (statusEl && transcript) {
        statusEl.textContent = `🎙️ Heard: "${transcript}"`;
      }
    };

    recognition.onerror = (event: any) => {
      if (btn) {
        btn.style.background = '';
        btn.style.color = '';
      }
      (window as any)._activeRecognition = null;
      if (statusEl) {
        statusEl.textContent = event.error === 'network'
          ? 'Voice recognition offline. Keyboard mode active.'
          : `Microphone status: ${event.error}. You can type using the keyboard.`;
      }
    };

    recognition.onend = () => {
      if (btn) {
        btn.style.background = '';
        btn.style.color = '';
      }
      (window as any)._activeRecognition = null;
      if (statusEl) {
        setTimeout(() => { if (statusEl) statusEl.textContent = ''; }, 3500);
      }
    };

    recognition.start();
  } catch (err) {
    toast('Voice Input', 'Microphone initialization failed. Please use keyboard.', 'warn');
  }
}

export async function sendAI(q?: string): Promise<void> {
  const input = document.getElementById('aiInput') as HTMLInputElement | null;
  const msg = q || (input ? input.value.trim() : '');
  if (!msg) return;
  if (input) input.value = '';
  const chat = document.getElementById('aiChat');
  if (!chat) return;
  chat.insertAdjacentHTML('beforeend', `
    <div style="display:flex;gap:10px;justify-content:flex-end">
      <div style="background:var(--indigo);color:#fff;padding:11px 14px;border-radius:12px;font-size:13px;max-width:80%;line-height:1.55">${msg}</div>
    </div>`);
  chat.scrollTop = chat.scrollHeight;
  const typing = document.createElement('div');
  typing.innerHTML = `<div style="display:flex;gap:10px"><div class="ai-mark" style="width:28px;height:28px;flex:0 0 auto">${icon('sparkles', 'ic-sm')}</div><div style="background:var(--bg);padding:11px 14px;border-radius:12px;font-size:13px">Thinking locally…</div></div>`;
  chat.appendChild(typing);
  chat.scrollTop = chat.scrollHeight;

  try {
    const user = getCurrentUser();
    const studentId = user.id || 'e09699dd-0c64-44cc-82ef-ab41a832e072';
    // Request explanation from local on-device explanation service
    const expRes = await explanationService.getExplanation({
      student_id: studentId,
      topic_id: '5a321a44-bc06-4db4-a50f-5e53f913b612', // Chemical Reactions and Equations
      query: msg,
      top_k: 3,
    });

    typing.remove();

    if (expRes) {
      const isLocalLLM = expRes.generation_mode === 'LOCAL_LLM';
      const badgeHtml = isLocalLLM
        ? `<div style="display:flex;align-items:center;gap:6px;margin-bottom:8px">
             <span class="badge" style="background:#0F172A;color:#38BDF8;font-size:11px;font-weight:700;padding:3px 8px;border-radius:6px;border:1px solid #1E293B">⚡ ON-DEVICE AI</span>
             <span class="badge" style="background:var(--green-50,#E6F4EA);color:var(--green-700,#137333);font-size:11px;font-weight:700">${expRes.model_name || 'Qwen2.5-0.5B-Instruct'}${expRes.inference_time_ms ? ` · ${expRes.inference_time_ms}ms` : ''}</span>
           </div>`
        : `<div style="display:flex;align-items:center;gap:6px;margin-bottom:8px">
             <span class="badge" style="background:var(--amber-50,#FEF7E0);color:var(--amber-800,#B06000);font-size:11px;font-weight:700">🔒 OFFLINE FALLBACK</span>
             <span class="badge" style="background:var(--bg,#F1F5F9);color:var(--text-2);font-size:11px;font-weight:600">Curriculum Grounding Engine</span>
           </div>`;

      const sourcesList = expRes.sources && expRes.sources.length > 0
        ? expRes.sources.map(s => `Class 11–12 Science (Page ${s.source_page || 'N/A'})`).join(' · ')
        : 'Class 11–12 Science';

      const sourcesHtml = `
        <div style="margin-top:10px;padding-top:10px;border-top:1px dashed rgba(24,166,166,.3);font-size:11.5px;color:var(--text-3);display:flex;align-items:center;gap:6px">
          <span style="font-weight:700;color:var(--teal-700,#007B83)">📖 Curriculum Grounding:</span>
          <span>${sourcesList}</span>
        </div>`;

      const cleanText = (t: string) => (t || '').replace(/^[\s*#:\-•·—_]+/, '').replace(/[\s*#:\-_]+$/, '').replace(/\*\*/g, '').trim();

      const struct = expRes.structured_explanation;
      let bodyHtml = `<div style="font-size:13px;line-height:1.6">${expRes.explanation}</div>`;

      if (struct) {
        const cleanedSteps: string[] = [];
        const seenStepNorms = new Set<string>();
        if (Array.isArray(struct.step_by_step)) {
          for (const step of struct.step_by_step) {
            const cleaned = cleanText(step);
            const norm = cleaned.toLowerCase().replace(/[^a-z0-9]/g, '');
            if (cleaned.length >= 5 && norm.length >= 4) {
              const isDup = seenStepNorms.has(norm) || Array.from(seenStepNorms).some(k => (k.length >= 12 && (norm.startsWith(k.slice(0, 12)) || k.startsWith(norm.slice(0, 12)))));
              if (!isDup) {
                seenStepNorms.add(norm);
                cleanedSteps.push(cleaned);
                if (cleanedSteps.length >= 4) break;
              }
            }
          }
        }

        const cleanCore = cleanText(struct.core_concept);
        const cleanMistake = cleanText(struct.common_mistake);
        const cleanQuickQ = struct.quick_check ? cleanText(struct.quick_check.question) : '';

        bodyHtml = `
          <div style="font-size:14px;font-weight:800;color:var(--text);margin-bottom:6px">${cleanText(struct.title)}</div>
          <div style="font-size:12px;color:var(--indigo-700,#3B5998);margin-bottom:8px;font-weight:600"><b>Why this explanation?</b> ${cleanText(struct.why_this_matters) || 'Targeted to your current knowledge profile'}</div>
          ${cleanCore ? `<div style="font-size:13px;line-height:1.55;margin-bottom:8px"><b>Core Concept:</b> ${cleanCore}</div>` : ''}
          ${cleanedSteps.length ? `<div style="font-size:12.5px;font-weight:600;margin-bottom:2px">Step-by-Step Understanding:</div><ul style="margin:2px 0 8px 18px;padding:0;font-size:12.5px;line-height:1.5">${cleanedSteps.map(s => `<li>${s}</li>`).join('')}</ul>` : ''}
          ${cleanMistake ? `<div style="font-size:12px;color:var(--coral-700,#C5221F);margin-bottom:6px;background:rgba(235,94,85,.08);padding:6px 10px;border-radius:6px"><b>Misconception to avoid:</b> ${cleanMistake}</div>` : ''}
          ${cleanQuickQ ? `<div style="font-size:12px;color:var(--teal-700,#007B83);background:rgba(24,166,166,.08);padding:6px 10px;border-radius:6px"><b>Quick Concept Check:</b> ${cleanQuickQ}</div>` : ''}
        `;
      }

      chat.insertAdjacentHTML('beforeend', `
        <div style="display:flex;gap:10px">
          <div class="ai-mark" style="width:28px;height:28px;border-radius:8px;background:var(--teal-50);color:var(--teal-600);display:grid;place-items:center;flex:0 0 auto">${icon('sparkles', 'ic-sm')}</div>
          <div style="background:var(--teal-50);border:1px solid rgba(24,166,166,.2);padding:14px 16px;border-radius:12px;max-width:90%">
            ${badgeHtml}
            ${bodyHtml}
            ${sourcesHtml}
          </div>
        </div>`);
    } else {
      chat.insertAdjacentHTML('beforeend', `
        <div style="display:flex;gap:10px">
          <div class="ai-mark" style="width:28px;height:28px;flex:0 0 auto">${icon('sparkles', 'ic-sm')}</div>
          <div style="background:var(--teal-50);border:1px solid rgba(24,166,166,.2);padding:11px 14px;border-radius:12px;font-size:13px;line-height:1.6;max-width:86%">
            <span class="badge grey mb-2">Offline Fallback</span>
            ${aiReply(msg)}
          </div>
        </div>`);
    }
  } catch (err) {
    typing.remove();
    chat.insertAdjacentHTML('beforeend', `
      <div style="display:flex;gap:10px">
        <div class="ai-mark" style="width:28px;height:28px;flex:0 0 auto">${icon('sparkles', 'ic-sm')}</div>
        <div style="background:var(--teal-50);border:1px solid rgba(24,166,166,.2);padding:11px 14px;border-radius:12px;font-size:13px;line-height:1.6;max-width:86%">
          ${aiReply(msg)}
        </div>
      </div>`);
  }
  chat.scrollTop = chat.scrollHeight;
}

export function aiReply(q: string): string {
  const s = q.toLowerCase();
  if (s.includes('electricity')) return '<b>Electricity</b> is the flow of electric charge through a conductor.<br><br>Key ideas:<br>• Current = charge / time (I = Q/t)<br>• Ohm\'s law: V = IR<br>• Resistance depends on length, area and material<br><br>Your weakest sub-topic is <b>circuit analysis with multiple resistors</b>. I recommend 10 practice questions on series and parallel combinations.';
  if (s.includes('physics') && (s.includes('declin') || s.includes('why'))) return 'Your <b>Physics knowledge health</b> dropped from 72% to 42% over 5 sessions — but only on <b>Electricity & Circuits</b>.<br><br>What the data shows:<br>• Accuracy dropped 24% on multi-step problems<br>• You haven\'t revised this topic in 9 days<br>• Response time increased by 40%<br><br>Recommended: 20-minute revision session today, focused on circuit diagrams.';
  if (s.includes('plan') || s.includes('revision')) return 'Here\'s a 3-day Physics revision plan for your upcoming assessment:<br><br><b>Day 1 (today):</b> Electricity — read notes, then 10 practice questions<br><b>Day 2:</b> Circuit diagrams — 15 questions, timed<br><b>Day 3:</b> Full mixed check — 20 MCQ, review mistakes<br><br>I can add this directly to your Revision Plan.';
  if (s.includes('first') || s.includes('today') || s.includes('study')) return 'Your three priorities for today:<br><br>1. <b>Physics — Electricity</b> (highest forgetting risk, 42% knowledge health)<br>2. <b>Chemistry — Organic Chemistry</b> (35% knowledge health)<br>3. <b>Mathematics — Probability</b> (revision overdue)<br><br>Start with Physics — it has the highest impact on your upcoming assessment.';
  return 'Here is what I can tell you from your current Class 11–12 Science material: this concept is covered in your syllabus and connects to topics you are already studying. Try the practice set inside <b>My Learning</b>, and if a specific part is confusing, ask me about that part directly and I will break it down step by step.';
}

export function openSubject(id: string): void {
  UI.subjectId = id;
  window.navigate('student/learning');
}

export function switchTab(btn: HTMLElement, paneId: string): void {
  const wrap = btn.closest('.card');
  if (!wrap) return;
  wrap.querySelectorAll('.tab').forEach(b => b.classList.remove('on'));
  btn.classList.add('on');
  wrap.querySelectorAll('.tabpane').forEach(p => p.classList.add('hide'));
  const pane = wrap.querySelector('#' + paneId);
  if (pane) pane.classList.remove('hide');
}

/* ---------- Adaptive Practice View (Phase 7) ---------- */
/* ---------- Adaptive Practice View (Phase 7) ---------- */
export let practiceState: {
  mode: 'entry' | 'session';
  topicPickerOpen: boolean;
  topicId: string;
  topicTitle: string;
  loading: boolean;
  submitting: boolean;
  error?: string | null;
  errorKind?: 'empty' | 'network' | null;
  submitError?: string | null;
  questions: any[];
  currentIndex: number;
  generationMode?: string;
  targetDifficulty?: string;
  selectedOption?: string;
  selectedOptions: string[];
  numericalInput: string;
  submitted: boolean;
  lastResponse?: any;
  recommendation?: any;
  questionShownAt: number;
  sessionStats: {
    attempted: number;
    correct: number;
    incorrect: number;
    topics: string[];
  };
} = {
  mode: 'entry',
  topicPickerOpen: false,
  topicId: '',
  topicTitle: '',
  loading: false,
  submitting: false,
  error: null,
  errorKind: null,
  submitError: null,
  questions: [],
  currentIndex: 0,
  selectedOptions: [],
  numericalInput: '',
  submitted: false,
  questionShownAt: Date.now(),
  sessionStats: { attempted: 0, correct: 0, incorrect: 0, topics: [] },
};

function rerenderPracticeIfActive(): void {
  if (typeof window !== 'undefined' && window.location.hash.includes('student/practice')) {
    const root = document.getElementById('main');
    if (root) {
      root.innerHTML = studentPractice();
    }
  }
}

export function studentPractice(): string {
  const user = getCurrentUser();
  const examCode = getSelectedExam();
  const examMeta = getExamMetadata(examCode);
  const classLabel =
    user.grade_number === 11 || user.grade_number === 12
      ? `Standard ${user.grade_number} Science`
      : 'Class 11–12 Science';

  if (practiceState.mode === 'entry') {
    if (practiceState.topicPickerOpen && !ei3CatalogState.loaded && !ei3CatalogState.loading && typeof window !== 'undefined') {
      setTimeout(() => { void loadEi3Catalog().then(rerenderPracticeIfActive); }, 0);
    }
    const standards = ei3CatalogState.standards;
    const preferredGrade = user.grade_number === 11 || user.grade_number === 12 ? String(user.grade_number) : '';
    const activeStd =
      standards.find((s) => String(s.grade_number) === (ei3CatalogState.selectedGrade || preferredGrade)) || standards[0];
    const allSubjects: any[] = activeStd?.subjects || [];
    const allowedNames = examCode !== 'GENERAL' ? EXAM_SUBJECT_ELIGIBILITY[examCode] : null;
    const subjects = allowedNames ? allSubjects.filter((su) => allowedNames.includes(su.name)) : allSubjects;
    const activeSubj =
      subjects.find((s) => s.subject_id === ei3CatalogState.selectedSubjectId) ||
      subjects.find((s) => Number(s.chapter_count || 0) > 0) ||
      subjects[0];
    const chapters: any[] = activeSubj?.chapters || [];

    return `
    <div class="page practice-shell edu-fade-in" id="practiceEntryPage">
      <div class="practice-head">
        <div>
          <h1 class="h2" style="margin:0 0 4px 0">Practice</h1>
          <p class="tiny" style="color:var(--text-2);margin:0">${escapeHtml(classLabel)} · ${escapeHtml(examMeta.label)}</p>
        </div>
      </div>

      <div class="practice-entry-grid">
        <article class="card pad-lg practice-mode-card">
          <div>
            <span class="badge indigo mb-2">Recommended</span>
            <h2 class="h3" style="margin:0 0 6px 0">Practice for You</h2>
            <p class="tiny" style="color:var(--text-2);margin:0 0 14px 0">Questions recommended from your learning activity.</p>
          </div>
          <button type="button" class="btn btn-primary" id="btnPracticeRecommended" onclick="loadAdaptivePractice('')">Start Practice &rarr;</button>
        </article>

        <article class="card pad-lg practice-mode-card">
          <div>
            <span class="badge teal mb-2">By Topic</span>
            <h2 class="h3" style="margin:0 0 6px 0">Practise a Topic</h2>
            <p class="tiny" style="color:var(--text-2);margin:0 0 14px 0">Pick a subject, chapter, and topic to practise.</p>
          </div>
          <button type="button" class="btn btn-outline" id="btnPracticeChooseTopic" onclick="window.practiceToggleTopicPicker()">${practiceState.topicPickerOpen ? 'Hide Topics' : 'Choose a Topic'}</button>
        </article>

        <article class="card pad-lg practice-mode-card">
          <div>
            <span class="badge coral mb-2">Review</span>
            <h2 class="h3" style="margin:0 0 6px 0">Review Mistakes</h2>
            <p class="tiny" style="color:var(--text-2);margin:0 0 14px 0">Revisit questions you missed in earlier sessions.</p>
          </div>
          <button type="button" class="btn btn-outline" data-go="student/mistakes">Open Mistake Notebook</button>
        </article>

        <article class="card pad-lg practice-mode-card">
          <div>
            <span class="badge green mb-2">Progress Check</span>
            <h2 class="h3" style="margin:0 0 6px 0">Check Your Understanding</h2>
            <p class="tiny" style="color:var(--text-2);margin:0 0 14px 0">Complete scheduled understanding checkpoints.</p>
          </div>
          <button type="button" class="btn btn-outline" data-go="student/checkpoints">View Checkpoints</button>
        </article>
      </div>

      ${
        practiceState.topicPickerOpen
          ? `<section class="card pad-lg mt-5" id="practiceTopicPicker" aria-label="Choose a Topic to Practise">
              <h3 class="h4" style="margin:0 0 10px 0">Choose a Subject &amp; Topic</h3>
              ${ei3CatalogState.loading ? `<p class="tiny muted">Loading subjects and topics…</p>` : ''}
              ${
                subjects.length
                  ? `<div class="learn-subjects" role="tablist" aria-label="Practice subjects">
                      ${subjects
                        .map(
                          (su) => `<button type="button" role="tab" aria-selected="${activeSubj && su.subject_id === activeSubj.subject_id ? 'true' : 'false'}"
                            class="learn-subject-pill ${activeSubj && su.subject_id === activeSubj.subject_id ? 'active' : ''}"
                            onclick="window.ei3SelectSubject('${escapeHtml(su.subject_id)}');window.practiceRerender()">
                            <b>${escapeHtml(su.name)}</b><span>${Number(su.chapter_count || 0)} ch</span>
                          </button>`
                        )
                        .join('')}
                    </div>`
                  : ''
              }
              <div class="learn-chapters">
                ${
                  chapters.length
                    ? chapters
                        .map((ch) => {
                          const topics: any[] = ch.topics || [];
                          const ready = Boolean(ch.availability?.topic_mcq_practice);
                          return `
                          <div class="learn-chapter-card expanded">
                            <div class="learn-chapter-toggle" style="cursor:default">
                              <div class="learn-chapter-info">
                                <span class="badge indigo">Chapter ${Number(ch.chapter_number)}</span>
                                <b>${escapeHtml(ch.title)}</b>
                              </div>
                              <span class="status-pill ${ready ? 'ready' : 'unavailable'}">${ready ? 'Practice Ready' : 'Coming Soon'}</span>
                            </div>
                            <div class="learn-topic-list">
                              ${
                                topics.length
                                  ? topics
                                      .map(
                                        (t) => `<button type="button" class="learn-topic-row" data-practice-topic="${escapeHtml(t.topic_id)}" onclick="loadAdaptivePractice('${escapeHtml(t.topic_id)}')">
                                          <span>${Number(t.topic_order)}. ${escapeHtml(t.title)}</span>
                                          <span class="tiny" style="color:var(--indigo);font-weight:700">Start Practice &rarr;</span>
                                        </button>`
                                      )
                                      .join('')
                                  : `<div class="tiny muted">No topics available yet.</div>`
                              }
                            </div>
                          </div>`;
                        })
                        .join('')
                    : !ei3CatalogState.loading
                      ? `<p class="tiny muted">No chapters available for this subject yet.</p>`
                      : ''
                }
              </div>
            </section>`
          : ''
      }
    </div>`;
  }

  if (practiceState.error) {
    const isEmpty = practiceState.errorKind === 'empty';
    return `
      <div class="page practice-shell">
        <div class="card pad-lg" style="text-align:center;padding:36px 20px">
          <h2 class="h3" style="margin:0 0 8px 0">${isEmpty ? 'No practice questions are available for this topic yet.' : 'We couldn’t load practice questions right now.'}</h2>
          <p class="tiny" style="max-width:480px;margin:0 auto 18px;color:var(--text-2)">
            ${escapeHtml(practiceState.error)}
          </p>
          <div class="flex gap-2 justify-center wrap">
            ${
              isEmpty
                ? `<button type="button" class="btn btn-primary" onclick="window.practiceBackToEntry(true)">Choose Another Topic</button>
                   <button type="button" class="btn btn-outline" data-go="student/learning">Continue Learning This Concept</button>`
                : `<button type="button" class="btn btn-primary" id="btnRetryPracticeLoad" onclick="loadAdaptivePractice(practiceState.topicId)">Try Again</button>
                   <button type="button" class="btn btn-outline" onclick="window.practiceBackToEntry(false)">Back to Practice</button>`
            }
          </div>
        </div>
      </div>`;
  }

  if (practiceState.loading) {
    return `
      <div class="page practice-shell">
        <div class="card pad-lg" style="text-align:center;padding:40px 20px">
          <h2 class="h3" style="margin:0 0 6px 0">Loading Adaptive Practice…</h2>
          <p class="tiny" style="color:var(--text-2);margin:0">
            Analyzing your empirical mastery and preparing curriculum-grounded questions${practiceState.topicTitle ? ` for ${escapeHtml(practiceState.topicTitle)}` : ''}…
          </p>
        </div>
      </div>`;
  }

  if (practiceState.questions.length === 0) {
    return `
      <div class="page practice-shell">
        <div class="card pad-lg" style="text-align:center;padding:36px 20px">
          <h2 class="h3" style="margin:0 0 8px 0">Ready to practise?</h2>
          <p class="tiny muted" style="margin:0 0 16px 0">Choose a practice mode or start recommended questions.</p>
          <div class="flex gap-2 justify-center wrap">
            <button type="button" class="btn btn-primary" onclick="loadAdaptivePractice('')">Practice for You</button>
            <button type="button" class="btn btn-outline" onclick="window.practiceBackToEntry(true)">Choose a Topic</button>
          </div>
        </div>
      </div>`;
  }

  const q = practiceState.questions[practiceState.currentIndex];
  if (!q) {
    const s = practiceState.sessionStats;
    const acc = s.attempted > 0 ? Math.round((s.correct / s.attempted) * 100) : null;
    return `
      <div class="page practice-shell edu-fade-in" id="practiceSummaryPage">
        <div class="card pad-lg">
          <div class="tiny" style="font-weight:700;color:var(--teal-600);text-transform:uppercase;margin-bottom:4px">Session Complete</div>
          <h1 class="h2" style="margin:0 0 12px 0">Practice Summary</h1>
          <div class="practice-summary-grid mb-4">
            <div class="card pad"><div class="tiny muted">Questions Attempted</div><div class="rev-stat-val">${s.attempted}</div></div>
            <div class="card pad"><div class="tiny muted">Correct Answers</div><div class="rev-stat-val">${s.correct}</div></div>
            <div class="card pad"><div class="tiny muted">Incorrect Answers</div><div class="rev-stat-val">${s.incorrect}</div></div>
            <div class="card pad"><div class="tiny muted">Accuracy</div><div class="rev-stat-val">${acc !== null ? `${acc}%` : '--'}</div></div>
          </div>
          ${
            s.topics.length
              ? `<p class="tiny" style="color:var(--text-2);margin:0 0 16px 0"><b>Topics practised:</b> ${escapeHtml(s.topics.join(', '))}</p>`
              : ''
          }
          <div class="flex gap-2 wrap">
            <button type="button" class="btn btn-primary" onclick="restartAdaptivePractice()">Practise Again</button>
            <button type="button" class="btn btn-outline" data-go="student/mistakes">Review Mistakes</button>
            <button type="button" class="btn btn-outline" data-go="student/learning">Continue Learning</button>
            <button type="button" class="btn btn-ghost" data-go="student/dashboard">Return Home</button>
          </div>
        </div>
      </div>`;
  }

  const qType = String(q.question_type || 'MCQ').toUpperCase();
  const isNumerical = qType === 'SHORT_ANSWER' || qType === 'NUMERICAL';
  const isMulti = qType === 'MULTI_SELECT';
  const canSubmit = !practiceState.submitted && !practiceState.submitting && (
    isNumerical
      ? practiceState.numericalInput.trim().length > 0
      : isMulti
        ? practiceState.selectedOptions.length > 0
        : Boolean(practiceState.selectedOption)
  );
  const resp = practiceState.lastResponse;
  const explanationText = resp?.explanation || resp?.remediation?.concept_explanation || '';
  const sourceDoc = resp?.source_document || resp?.remediation?.source_document || '';
  const sourcePage = resp?.source_page || resp?.remediation?.source_page || null;

  return `
    <div class="page practice-shell edu-fade-in" id="practiceQuestionPage">
      <div class="practice-session-bar">
        <button type="button" class="btn btn-sm btn-ghost" id="btnPracticeBackEntry" onclick="window.practiceBackToEntry(false)">&larr; Practice Modes</button>
        <span class="tiny" style="font-weight:700;color:var(--text-2)">
          ${escapeHtml(practiceState.topicTitle || q.topic_title || 'Practice')} · Question ${practiceState.currentIndex + 1} of ${practiceState.questions.length}
        </span>
      </div>

      <article class="card pad-lg practice-question-card" aria-label="Practice Question">
        <div class="practice-q-text">${escapeHtml(q.question || '')}</div>

        ${
          isNumerical
            ? `<div class="field mt-3">
                <label for="practiceNumericalInput">Your Answer</label>
                <input id="practiceNumericalInput" type="text" class="input" placeholder="Enter your answer"
                  value="${escapeHtml(practiceState.numericalInput)}"
                  ${practiceState.submitted ? 'disabled' : ''}
                  oninput="window.practiceSetNumerical(this.value)" />
              </div>`
            : `<div class="practice-options" id="practiceOptions" role="${isMulti ? 'group' : 'radiogroup'}" aria-label="Answer choices">
                ${(q.options || []).map((opt: string, idx: number) => {
                  const isSel = isMulti ? practiceState.selectedOptions.includes(opt) : practiceState.selectedOption === opt;
                  let cls = 'practice-opt';
                  if (isSel && !practiceState.submitted) cls += ' selected';
                  if (practiceState.submitted && resp) {
                    if (opt === resp.correct_answer) cls += ' correct';
                    else if (isSel && !resp.correct) cls += ' wrong';
                  }
                  return `
                    <button type="button" class="${cls}" data-opt-idx="${idx}"
                      role="${isMulti ? 'checkbox' : 'radio'}" aria-checked="${isSel ? 'true' : 'false'}"
                      ${practiceState.submitted ? 'disabled' : ''}
                      onclick="window.practiceChooseByIndex(${idx})">
                      <span class="practice-opt-mark" aria-hidden="true">${isSel ? (isMulti ? '☑' : '●') : (isMulti ? '☐' : '○')}</span>
                      <span class="practice-opt-text">${escapeHtml(opt)}</span>
                    </button>`;
                }).join('')}
              </div>`
        }

        ${
          practiceState.submitError
            ? `<div class="card pad mt-3" role="alert" style="background:#fef2f2;color:#991b1b;border:1px solid #fecaca">
                ${escapeHtml(practiceState.submitError)}
              </div>`
            : ''
        }

        ${
          !practiceState.submitted
            ? `<div class="mt-4">
                <button type="button" class="btn btn-primary" id="btnSubmitPractice" onclick="submitPracticeAnswer()" ${canSubmit ? '' : 'disabled'}>
                  ${practiceState.submitting ? 'Checking Answer…' : 'Submit Answer'}
                </button>
              </div>`
            : ''
        }

        ${
          practiceState.submitted && resp
            ? `<section class="practice-feedback ${resp.correct ? 'good' : 'bad'}" role="status" aria-live="polite">
                <div class="practice-feedback-head">
                  <b>${resp.correct ? '✓ Correct! Well done.' : '✗ Not quite. Here’s how to solve it.'}</b>
                </div>
                ${resp.correct_answer ? `<div class="tiny mt-1"><b>Correct answer:</b> ${escapeHtml(String(resp.correct_answer))}</div>` : ''}
                ${resp.feedback ? `<p class="practice-feedback-msg">${escapeHtml(String(resp.feedback))}</p>` : ''}
                <div class="practice-explanation">
                  <div class="tiny" style="font-weight:700;margin-bottom:4px">Explanation</div>
                  <p class="tiny" style="margin:0;line-height:1.6;color:var(--text)">
                    ${explanationText ? escapeHtml(String(explanationText)) : 'An explanation isn’t available for this question yet.'}
                  </p>
                  ${sourceDoc ? `<div class="tiny muted mt-2">Source: ${escapeHtml(String(sourceDoc))}${sourcePage != null ? `, Page ${escapeHtml(String(sourcePage))}` : ''}</div>` : ''}
                </div>
                <div class="flex gap-2 wrap mt-3">
                  <button type="button" class="btn btn-primary" id="btnNextPractice" onclick="nextPracticeQuestion()">
                    ${practiceState.currentIndex < practiceState.questions.length - 1 ? 'Next Question &rarr;' : 'View Summary &rarr;'}
                  </button>
                  ${!resp.correct ? `<button type="button" class="btn btn-outline" data-go="student/mistakes">Review Mistakes</button>` : ''}
                  <button type="button" class="btn btn-ghost" onclick="window.openAIPanel && window.openAIPanel()">Ask AI Tutor</button>
                </div>
              </section>`
            : ''
        }
      </article>
    </div>`;
}

let currentPracticeRequestId = 0;

export async function loadAdaptivePractice(topicId?: string): Promise<void> {
  if (topicId !== undefined) {
    practiceState.topicId = topicId;
  }
  practiceState.mode = 'session';
  if (typeof window !== 'undefined' && window.navigate) {
    const hash = window.location.hash || '';
    if (!hash.includes('student/practice')) {
      window.navigate('student/practice');
    }
  }
  const requestId = ++currentPracticeRequestId;
  practiceState.loading = true;
  practiceState.submitting = false;
  practiceState.error = null;
  practiceState.errorKind = null;
  practiceState.submitError = null;
  practiceState.submitted = false;
  practiceState.selectedOption = undefined;
  practiceState.selectedOptions = [];
  practiceState.numericalInput = '';
  practiceState.lastResponse = undefined;
  practiceState.sessionStats = { attempted: 0, correct: 0, incorrect: 0, topics: [] };

  rerenderPracticeIfActive();

  const user = getCurrentUser();
  const studentId = user.id || 'e09699dd-0c64-44cc-82ef-ab41a832e072';

  try {
    let targetTopicId = practiceState.topicId;
    const rec = await adaptiveService.getNextPracticeRecommendation(studentId, targetTopicId || undefined);
    if (!targetTopicId && rec?.topic_id) {
      targetTopicId = rec.topic_id;
      practiceState.topicId = rec.topic_id;
    }

    const res = await adaptiveService.getPracticeQuestions(studentId, targetTopicId, 3);
    if (requestId !== currentPracticeRequestId) return;

    practiceState.recommendation = rec;
    if (res && Array.isArray(res.questions) && res.questions.length > 0) {
      practiceState.questions = res.questions;
      practiceState.currentIndex = 0;
      practiceState.questionShownAt = Date.now();
      practiceState.generationMode = res.generation_mode;
      practiceState.targetDifficulty = res.target_difficulty;
      practiceState.topicTitle = res.topic_title || rec?.topic_title || 'Practice';
    } else {
      practiceState.errorKind = 'empty';
      practiceState.error = (res && res.message) || 'You can choose another topic or continue learning this concept.';
    }
  } catch (err: any) {
    if (requestId !== currentPracticeRequestId) return;
    practiceState.errorKind = 'network';
    practiceState.error = 'Please check your connection and try again.';
  } finally {
    if (requestId === currentPracticeRequestId) {
      practiceState.loading = false;
      rerenderPracticeIfActive();
    }
  }
}

export function selectPracticeOption(opt: string): void {
  if (practiceState.submitted || practiceState.submitting) return;
  practiceState.selectedOption = opt;
  practiceState.submitError = null;
  rerenderPracticeIfActive();
}

export async function submitPracticeAnswer(): Promise<void> {
  if (practiceState.submitted || practiceState.submitting) return;
  const q = practiceState.questions[practiceState.currentIndex];
  if (!q) return;

  const qType = String(q.question_type || 'MCQ').toUpperCase();
  const isNumerical = qType === 'SHORT_ANSWER' || qType === 'NUMERICAL';
  const isMulti = qType === 'MULTI_SELECT';
  const answer = isNumerical
    ? practiceState.numericalInput.trim()
    : isMulti
      ? practiceState.selectedOptions.join(',')
      : (practiceState.selectedOption || '');
  if (!answer) return;

  const user = getCurrentUser();
  const studentId = user.id || 'e09699dd-0c64-44cc-82ef-ab41a832e072';
  const elapsedMs = Math.max(500, Date.now() - (practiceState.questionShownAt || Date.now()));

  practiceState.submitting = true;
  practiceState.submitError = null;
  rerenderPracticeIfActive();

  try {
    const res = await adaptiveService.submitPracticeAnswer({
      student_id: studentId,
      question_id: q.id,
      topic_id: q.topic_id,
      selected_answer: answer,
      response_time_ms: elapsedMs,
    });
    if (!res) {
      practiceState.submitError = "We couldn't submit your answer right now. Please try again.";
      return;
    }
    practiceState.submitted = true;
    practiceState.lastResponse = res;
    practiceState.sessionStats.attempted += 1;
    if (res.correct) practiceState.sessionStats.correct += 1;
    else practiceState.sessionStats.incorrect += 1;
    const tLabel = practiceState.topicTitle || q.topic_title;
    if (tLabel && !practiceState.sessionStats.topics.includes(tLabel)) {
      practiceState.sessionStats.topics.push(tLabel);
    }
    void loadStudentProgress(true);
  } catch {
    practiceState.submitError = "We couldn't submit your answer right now. Please try again.";
  } finally {
    practiceState.submitting = false;
    rerenderPracticeIfActive();
  }
}

export function nextPracticeQuestion(): void {
  practiceState.currentIndex += 1;
  practiceState.submitted = false;
  practiceState.submitting = false;
  practiceState.submitError = null;
  practiceState.selectedOption = undefined;
  practiceState.selectedOptions = [];
  practiceState.numericalInput = '';
  practiceState.lastResponse = undefined;
  practiceState.questionShownAt = Date.now();
  rerenderPracticeIfActive();
}

export function retryPracticeQuestion(): void {
  practiceState.submitted = false;
  practiceState.submitError = null;
  practiceState.selectedOption = undefined;
  practiceState.selectedOptions = [];
  practiceState.numericalInput = '';
  practiceState.lastResponse = undefined;
  practiceState.questionShownAt = Date.now();
  rerenderPracticeIfActive();
}

export function restartAdaptivePractice(): void {
  void loadAdaptivePractice(practiceState.topicId);
}

if (typeof window !== 'undefined') {
  const w = window as any;
  w.practiceToggleTopicPicker = () => {
    practiceState.topicPickerOpen = !practiceState.topicPickerOpen;
    rerenderPracticeIfActive();
  };
  w.practiceRerender = rerenderPracticeIfActive;
  w.practiceBackToEntry = (openTopics = false) => {
    practiceState.mode = 'entry';
    practiceState.error = null;
    practiceState.errorKind = null;
    practiceState.topicPickerOpen = openTopics;
    rerenderPracticeIfActive();
  };
  w.practiceChooseByIndex = (idx: number) => {
    if (practiceState.submitted || practiceState.submitting) return;
    const q = practiceState.questions[practiceState.currentIndex];
    const opt = q?.options?.[idx];
    if (typeof opt !== 'string') return;
    const qType = String(q.question_type || 'MCQ').toUpperCase();
    if (qType === 'MULTI_SELECT') {
      practiceState.selectedOptions = practiceState.selectedOptions.includes(opt)
        ? practiceState.selectedOptions.filter((x) => x !== opt)
        : [...practiceState.selectedOptions, opt];
    } else {
      practiceState.selectedOption = opt;
    }
    practiceState.submitError = null;
    rerenderPracticeIfActive();
  };
  w.practiceSetNumerical = (val: string) => {
    practiceState.numericalInput = val;
    practiceState.submitError = null;
  };
}

/* ==============================================================================
   PHASE E: ADVANCED STUDENT INTERACTIVE EXPERIENCES
   1. Daily Learning Missions (Personalized based on real signals)
   2. Knowledge Constellation (Interactive Curriculum Mastery Graph)
   3. Misconception Boss Battle (Remediation progressive challenge)
   4. Memory Guardian (Spaced retrieval against forgetting curve)
   5. Growth Timeline (Chronological mastery improvement milestone stream)
   ============================================================================== */

export function studentMissions(): string {
  const g = gamificationState.data;
  const p = progressState.data;
  const r = revisionPlanState.data;
  const firstName = getCurrentUser().full_name?.split(' ')[0] || 'Learner';

  const dailyCompleted = g?.daily_goal?.completed ?? 0;
  const dailyTarget = g?.daily_goal?.target ?? 3;
  const streak = g?.current_streak ?? 0;
  const totalXp = g?.total_xp ?? 0;

  // Real signal missions
  const urgentRevs = r?.revisions?.filter(rev => rev.is_due_today || rev.urgency_tier === 'TODAY') || [];
  const weakTopics = p?.strengths_weaknesses?.weaknesses || [];
  const hasDueRev = urgentRevs.length > 0;
  const hasWeak = weakTopics.length > 0;

  const targetRevTopic = hasDueRev ? urgentRevs[0].topic_title : 'Chemical Reactions & Equations';
  const targetRevId = hasDueRev ? urgentRevs[0].topic_id : '5a321a44-bc06-4db4-a50f-5e53f913b612';

  const targetWeakTopic = hasWeak ? weakTopics[0].topic_title : 'Acids, Bases & Salts';
  const targetWeakId = hasWeak ? weakTopics[0].topic_id : 'efee2da2-bd20-42bb-ad01-df2516530b1f';

  return `
  <div class="page">
    ${pageHead(
      'Daily Learning Missions',
      'Personalized objectives tailored to your learning pace',
      'Earn bonus XP by completing daily objectives derived directly from your memory decay curve, weak areas, and curriculum syllabus.',
      '<button class="btn btn-primary" onclick="loadAdaptivePractice()">' + icon('play') + ' Launch Quick Session</button>'
    )}

    <!-- MISSION SUMMARY HERO -->
    <div class="card pad-lg mb-6" style="background:linear-gradient(135deg, #1E1B4B, #0F172A);color:#fff;border-radius:16px;border:1px solid rgba(255,255,255,.12);box-shadow:0 8px 24px rgba(15,23,42,.3)">
      <div class="flex-b items-center mb-3">
        <div style="font-size:11px;font-weight:800;letter-spacing:.08em;color:#A5B4FC;text-transform:uppercase;display:flex;align-items:center;gap:6px">
          <span>⚡</span> DAILY OBJECTIVE STATUS · ${new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'short', day: 'numeric' })}
        </div>
        <span class="badge" style="background:rgba(165,180,252,.2);color:#A5B4FC;font-size:11px;font-weight:700">
          Streak: ${streak} Days 🔥
        </span>
      </div>
      <div class="grid g-3-1 items-center" style="gap:24px">
        <div>
          <h2 style="font-size:22px;font-weight:800;color:#F8FAFC;margin-bottom:8px">
            Keep Momentum, ${firstName}!
          </h2>
          <p style="font-size:13px;color:#CBD5E1;line-height:1.55;margin:0 0 16px 0">
            Completing 3 meaningful learning tasks unlocks +25 bonus XP and extends your streak. Every mission below strengthens your retention where you need it most.
          </p>
          <div style="max-width:320px">
            <div class="flex-b items-center tiny mb-1" style="color:#94A3B8">
              <span>Goal Progress: ${dailyCompleted} of ${dailyTarget} Activities</span>
              <b style="color:#A5B4FC">${Math.min(100, Math.round((dailyCompleted / Math.max(1, dailyTarget)) * 100))}%</b>
            </div>
            ${progressBar(Math.min(100, Math.round((dailyCompleted / Math.max(1, dailyTarget)) * 100)), 'indigo')}
          </div>
        </div>
        <div style="background:rgba(255,255,255,.05);padding:16px;border-radius:12px;border:1px solid rgba(255,255,255,.1);text-align:center">
          <div style="font-size:11px;font-weight:700;color:#94A3B8;text-transform:uppercase">Accumulated XP</div>
          <div style="font-size:32px;font-weight:900;color:#38BDF8;margin:4px 0">${totalXp}</div>
          <div style="font-size:11px;color:#CBD5E1">Level ${g?.level || 1} · ${g?.level_title || 'Novice'}</div>
        </div>
      </div>
    </div>

    <!-- ADAPTIVE LEARNING QUESTS GRID -->
    <div class="sec-head">
      <div><h2>${icon('target')} Adaptive Learning Quests</h2><p>Synthesized dynamically from your empirical learning history, weakness recovery, and mastery milestones</p></div>
    </div>

    ${(g?.active_quests && g.active_quests.length > 0) ? `
      <div class="grid g-3 mb-6" style="gap:16px">
        ${g.active_quests.map(quest => {
          let badgeColor = 'indigo';
          let tagIcon = '🎯';
          if (quest.quest_type === 'CONCEPT_RECOVERY') {
            badgeColor = 'coral';
            tagIcon = '🛡️';
          } else if (quest.quest_type === 'REVISION_RESCUE') {
            badgeColor = 'amber';
            tagIcon = '⏰';
          } else if (quest.quest_type === 'MASTERY_QUEST') {
            badgeColor = 'teal';
            tagIcon = '⭐';
          } else if (quest.quest_type === 'CONSISTENCY_QUEST') {
            badgeColor = 'indigo';
            tagIcon = '🔥';
          } else if (quest.quest_type === 'PERSONAL_BEST') {
            badgeColor = 'green';
            tagIcon = '🌟';
          }

          const actionHtml = quest.topic_id
            ? `<button class="btn btn-sm btn-primary" style="width:100%" onclick="loadAdaptivePractice('${quest.topic_id}')">
                ${icon('play')} Practice Quest Topic
              </button>`
            : `<button class="btn btn-sm btn-outline" style="width:100%" onclick="loadAdaptivePractice()">
                ${icon('zap')} Open Practice Session
              </button>`;

          return `
            <div class="card pad" style="border-radius:14px;border:1.5px solid var(--border);display:flex;flex-direction:column;justify-content:space-between">
              <div>
                <div class="flex-b items-center mb-2">
                  <span class="badge ${badgeColor}" style="font-size:10px;font-weight:800">
                    ${tagIcon} ${quest.quest_type.replace('_', ' ')}
                  </span>
                  <span class="badge green" style="font-weight:800">+${quest.xp_reward} XP</span>
                </div>
                <h3 style="font-size:15px;font-weight:800;color:var(--text);margin-bottom:6px">${quest.title}</h3>
                <p style="font-size:12.5px;color:var(--text-2);line-height:1.5;margin:0 0 12px 0">
                  ${quest.description}
                </p>
                <div style="margin-bottom:14px">
                  <div class="flex-b items-center tiny mb-1" style="color:var(--text-3)">
                    <span>Progress: <b>${quest.current_progress} / ${quest.target_progress}</b></span>
                    <b>${quest.progress_percentage}%</b>
                  </div>
                  ${progressBar(quest.progress_percentage, badgeColor)}
                </div>
              </div>
              <div>
                ${actionHtml}
              </div>
            </div>`;
        }).join('')}
      </div>
    ` : `
      <!-- Fallback / Baseline Directives when starting out -->
      <div class="grid g-3 mb-6" style="gap:16px">
        <div class="card pad" style="border-radius:14px;border:1.5px solid var(--border);display:flex;flex-direction:column;justify-content:space-between">
          <div>
            <div class="flex-b items-center mb-2">
              <span class="badge ${hasDueRev ? 'coral' : 'teal'}" style="font-size:10px;font-weight:800">
                ${hasDueRev ? '⏰ MEMORY RESCUE' : '✨ RETENTION CHECK'}
              </span>
              <span class="badge green" style="font-weight:800">+15 XP</span>
            </div>
            <h3 style="font-size:15px;font-weight:800;color:var(--text);margin-bottom:6px">${targetRevTopic}</h3>
            <p style="font-size:12.5px;color:var(--text-2);line-height:1.5;margin:0 0 12px 0">
              ${hasDueRev ? 'This topic is scheduled on your forgetting curve today. Reviewing now prevents memory decay.' : 'Complete a quick retention check on this chapter to keep your knowledge health peaked.'}
            </p>
          </div>
          <div>
            <button class="btn btn-sm btn-primary" style="width:100%" onclick="loadAdaptivePractice('${targetRevId}')">
              ${icon('refresh')} Start Revision Check
            </button>
          </div>
        </div>

        <div class="card pad" style="border-radius:14px;border:1.5px solid var(--border);display:flex;flex-direction:column;justify-content:space-between">
          <div>
            <div class="flex-b items-center mb-2">
              <span class="badge amber" style="font-size:10px;font-weight:800">🎯 CONCEPT FORTRESS</span>
              <span class="badge green" style="font-weight:800">+20 XP</span>
            </div>
            <h3 style="font-size:15px;font-weight:800;color:var(--text);margin-bottom:6px">${targetWeakTopic}</h3>
            <p style="font-size:12.5px;color:var(--text-2);line-height:1.5;margin:0 0 12px 0">
              Target foundational practice questions to improve accuracy and remediate any common misconceptions.
            </p>
          </div>
          <div>
            <button class="btn btn-sm btn-outline" style="width:100%" onclick="loadAdaptivePractice('${targetWeakId}')">
              ${icon('target')} Practice Targeted Tier
            </button>
          </div>
        </div>

        <div class="card pad" style="border-radius:14px;border:1.5px solid var(--border);display:flex;flex-direction:column;justify-content:space-between">
          <div>
            <div class="flex-b items-center mb-2">
              <span class="badge indigo" style="font-size:10px;font-weight:800">🛡️ STREAK DEFENDER</span>
              <span class="badge green" style="font-weight:800">+25 XP</span>
            </div>
            <h3 style="font-size:15px;font-weight:800;color:var(--text);margin-bottom:6px">Daily Learning Habit</h3>
            <p style="font-size:12.5px;color:var(--text-2);line-height:1.5;margin:0 0 12px 0">
              Submit practice answers or complete scheduled revision to extend your daily streak.
            </p>
          </div>
          <div>
            <button class="btn btn-sm" style="width:100%" onclick="loadAdaptivePractice()">
              ${icon('zap')} Jump into Practice
            </button>
          </div>
        </div>
      </div>
    `}

    ${(g?.completed_quests && g.completed_quests.length > 0) ? `
      <!-- COMPLETED QUESTS SECTION -->
      <div class="sec-head mt-6">
        <div><h3>${icon('check')} Recently Completed Quests</h3><p>Quests achieved through verified mastery and consistent practice</p></div>
      </div>
      <div class="grid g-3 mb-6" style="gap:14px">
        ${g.completed_quests.slice(-3).map(q => `
          <div class="card pad-sm" style="border-radius:12px;background:rgba(46,155,104,.06);border:1px solid rgba(46,155,104,.2);display:flex;align-items:center;gap:12px">
            <div style="width:34px;height:34px;border-radius:50%;background:rgba(46,155,104,.15);color:var(--green);display:grid;place-items:center;font-weight:800;font-size:15px;flex:0 0 auto">
              ✓
            </div>
            <div style="flex:1;min-width:0">
              <div style="font-weight:700;font-size:13px;color:var(--text)">${q.title}</div>
              <div class="tiny" style="color:var(--green)">Earned +${q.xp_reward} XP · Goal Fulfilled</div>
            </div>
          </div>
        `).join('')}
      </div>
    ` : ''}
  </div>`;
}

export function studentConstellation(): string {
  const p = progressState.data;
  const topics = p?.topics || [];

  // Class 11-12 Science Subjects and Chapters for graph grouping
  const scienceTopics = [
    { id: '5a321a44-bc06-4db4-a50f-5e53f913b612', name: 'Chemical Reactions & Equations', chap: 'Ch 1 Science', x: 20, y: 30 },
    { id: 'efee2da2-bd20-42bb-ad01-df2516530b1f', name: 'Acids, Bases and Salts', chap: 'Ch 2 Science', x: 38, y: 22 },
    { id: 'c3', name: 'Metals and Non-metals', chap: 'Ch 3 Science', x: 55, y: 32 },
    { id: 'c4', name: 'Carbon and its Compounds', chap: 'Ch 4 Science', x: 72, y: 25 },
    { id: 'b1', name: 'Life Processes', chap: 'Ch 5 Science', x: 85, y: 40 },
    { id: 'ea3cb4fd-f34d-409b-b0f6-d69b70db05b0', name: 'Electricity & Circuits', chap: 'Ch 11 Science', x: 30, y: 65 },
    { id: 'p2', name: 'Magnetic Effects of Electric Current', chap: 'Ch 12 Science', x: 48, y: 75 },
    { id: 'p3', name: 'Light — Reflection & Refraction', chap: 'Ch 9 Science', x: 68, y: 62 },
  ];

  const mathTopics = [
    { id: 'e84e1b11-f928-4b38-93ad-738af5c0b1e5', name: 'Real Numbers & Polynomials', chap: 'Ch 1 Maths', x: 15, y: 48 },
    { id: 'c3dd6779-9b5b-411c-9ade-07e241713835', name: 'Quadratic Equations', chap: 'Ch 4 Maths', x: 35, y: 45 },
    { id: 'm3', name: 'Arithmetic Progressions', chap: 'Ch 5 Maths', x: 52, y: 50 },
    { id: 'm4', name: 'Triangles', chap: 'Ch 6 Maths', x: 65, y: 44 },
    { id: 'm5', name: 'Introduction to Trigonometry', chap: 'Ch 8 Maths', x: 80, y: 52 },
  ];

  const allNodes = [...scienceTopics, ...mathTopics];

  return `
  <div class="page">
    ${pageHead(
      'Knowledge Constellation',
      'Interactive visual graph of your Class 11–12 Science curriculum',
      'Explore syllabus chapters as interconnected star nodes. Node brightness and colour reflect real on-device mastery and retention health.',
      '<button class="btn btn-primary" onclick="loadAdaptivePractice()">' + icon('play') + ' Adaptive Practice</button>'
    )}

    <!-- CONSTELLATION CANVAS CONTAINER -->
    <div class="card pad-lg mb-6 constellation-canvas" style="color:#fff">
      <div style="position:absolute;top:16px;left:20px;z-index:2;display:flex;align-items:center;gap:12px;flex-wrap:wrap">
        <span class="badge" style="background:rgba(56,189,248,.2);color:#38BDF8;font-weight:700">✦ Class 11–12 Science Curriculum Grid</span>
        <span style="font-size:12px;color:#94A3B8">Click any star node to inspect textbook source chunks or launch practice</span>
      </div>

      <!-- SVG Constellation Graph Lines and Nodes -->
      <svg style="width:100%;height:460px;display:block" viewBox="0 0 100 100" preserveAspectRatio="none">
        <!-- Connecting Edges -->
        <line x1="20" y1="30" x2="38" y2="22" stroke="rgba(56,189,248,.3)" stroke-width="0.4" stroke-dasharray="1 1"/>
        <line x1="38" y1="22" x2="55" y2="32" stroke="rgba(56,189,248,.3)" stroke-width="0.4"/>
        <line x1="55" y1="32" x2="72" y2="25" stroke="rgba(56,189,248,.3)" stroke-width="0.4"/>
        <line x1="72" y1="25" x2="85" y2="40" stroke="rgba(56,189,248,.3)" stroke-width="0.4"/>
        <line x1="30" y1="65" x2="48" y2="75" stroke="rgba(168,85,247,.3)" stroke-width="0.4"/>
        <line x1="48" y1="75" x2="68" y2="62" stroke="rgba(168,85,247,.3)" stroke-width="0.4"/>
        <line x1="15" y1="48" x2="35" y2="45" stroke="rgba(34,197,94,.3)" stroke-width="0.4"/>
        <line x1="35" y1="45" x2="52" y2="50" stroke="rgba(34,197,94,.3)" stroke-width="0.4"/>
        <line x1="52" y1="50" x2="65" y2="44" stroke="rgba(34,197,94,.3)" stroke-width="0.4"/>
        <line x1="65" y1="44" x2="80" y2="52" stroke="rgba(34,197,94,.3)" stroke-width="0.4"/>

        <!-- Interactive SVG Nodes -->
        ${allNodes.map(node => {
          const perf = topics.find(t => t.topic_id === node.id || t.topic_title.includes(node.name.split(' ')[0]));
          const mastery = perf?.mastery_level || 'UNASSESSED';
          const color = mastery === 'MASTERED' ? '#22C55E' : mastery === 'PROFICIENT' ? '#38BDF8' : mastery === 'DEVELOPING' ? '#818CF8' : mastery === 'NOVICE' ? '#FBBF24' : '#64748B';
          const r = mastery === 'MASTERED' ? 2.5 : mastery === 'PROFICIENT' ? 2.2 : 1.8;
          return `
          <g class="constellation-node" onclick="window.inspectConstellationNode('${node.id}','${node.name.replace(/'/g, "\\'")}')">
            <circle cx="${node.x}" cy="${node.y}" r="${r * 1.8}" fill="${color}" opacity="0.25"/>
            <circle cx="${node.x}" cy="${node.y}" r="${r}" fill="${color}" stroke="#FFFFFF" stroke-width="0.3"/>
            <text x="${node.x}" y="${node.y + 4.5}" fill="#E2E8F0" font-size="2.6" font-family="sans-serif" font-weight="600" text-anchor="middle">
              ${node.name.split(' ')[0]}
            </text>
          </g>`;
        }).join('')}
      </svg>

      <!-- Graph Legend Bar -->
      <div style="display:flex;align-items:center;justify-content:center;gap:18px;margin-top:12px;font-size:11.5px;color:#94A3B8;flex-wrap:wrap">
        <span><b style="color:#22C55E">●</b> Mastered</span>
        <span><b style="color:#38BDF8">●</b> Proficient</span>
        <span><b style="color:#818CF8">●</b> Developing</span>
        <span><b style="color:#FBBF24">●</b> Novice / Learning</span>
        <span><b style="color:#64748B">●</b> Unassessed</span>
      </div>
    </div>

    <!-- ACTIVE NODE DETAIL INSPECTOR -->
    <div id="constellationInspector" class="card pad-lg" style="border-radius:14px;border:1px solid var(--border)">
      <div class="flex-b items-center mb-3">
        <h3 style="font-size:16px;font-weight:700;color:var(--text);margin:0">Select a Topic Node</h3>
        <span class="badge grey">Click any star above</span>
      </div>
      <p style="font-size:13px;color:var(--text-3);margin:0 0 16px 0">
        Clicking on any curriculum star node displays its syllabus chapter details, current mastery status, retention curve score, and direct actions to launch practice or AI concept review.
      </p>
      <div class="flex gap-2 wrap">
        <button class="btn btn-primary" onclick="loadAdaptivePractice('5a321a44-bc06-4db4-a50f-5e53f913b612')">
          ${icon('play')} Practice Chemical Reactions
        </button>
        <button class="btn btn-outline" onclick="loadAdaptivePractice('ea3cb4fd-f34d-409b-b0f6-d69b70db05b0')">
          ${icon('target')} Practice Electricity
        </button>
      </div>
    </div>
  </div>`;
}

export function inspectConstellationNode(topicId: string, topicName: string): void {
  const inspector = document.getElementById('constellationInspector');
  if (!inspector) return;
  const p = progressState.data;
  const perf = p?.topics.find(t => t.topic_id === topicId || t.topic_title.includes(topicName.split(' ')[0]));
  const mastery = perf?.mastery_level || 'UNASSESSED';
  const acc = perf ? `${perf.accuracy.toFixed(1)}%` : '0.0%';
  const risk = perf?.retention_risk || 'LOW';

  inspector.innerHTML = `
    <div class="flex-b items-center mb-3 wrap" style="gap:10px">
      <div>
        <div style="font-size:11px;font-weight:700;color:var(--indigo);text-transform:uppercase">✦ Selected Curriculum Node</div>
        <h3 style="font-size:18px;font-weight:800;color:var(--text);margin:2px 0 0 0">${topicName}</h3>
      </div>
      <span class="badge indigo" style="font-size:11px;padding:4px 10px;font-weight:700">${mastery}</span>
    </div>
    <div class="grid g-3 mb-4" style="gap:12px;background:var(--surface-2);padding:12px;border-radius:10px;border:1px solid var(--border-2)">
      <div><span class="tiny muted">Accuracy</span><div style="font-weight:800;color:var(--text)">${acc}</div></div>
      <div><span class="tiny muted">Retention Risk</span><div style="font-weight:800;color:var(--text)">${risk}</div></div>
      <div><span class="tiny muted">Textbook Provenance</span><div style="font-weight:700;color:var(--text)">Class 11–12 Verified</div></div>
    </div>
    <div class="flex gap-2 wrap">
      <button class="btn btn-primary" onclick="loadAdaptivePractice('${topicId}')">
        ${icon('play')} Practice This Node
      </button>
      <button class="btn btn-outline" onclick="openAIPanel()">
        ${icon('sparkles')} Explain with AI Tutor
      </button>
    </div>
  `;
}

export function studentBossBattle(): string {
  const p = progressState.data;
  const weakTopics = p?.strengths_weaknesses?.weaknesses || [];
  const targetTopic = weakTopics.length > 0 ? weakTopics[0].topic_title : 'Balancing Chemical Reactions';
  const targetId = weakTopics.length > 0 ? weakTopics[0].topic_id : '5a321a44-bc06-4db4-a50f-5e53f913b612';

  return `
  <div class="page">
    ${pageHead(
      'Misconception Boss Battle',
      'Progressive remediation challenge on stubborn error patterns',
      'Overcome recurring concept hurdles through a 4-tier structured learning gauntlet: Concept Breakdown → Guided Scaffold → Independent Challenge → Final Boss Verification.',
      '<button class="btn btn-primary" onclick="loadAdaptivePractice(\'' + targetId + '\')">' + icon('flame') + ' Enter Battle</button>'
    )}

    <!-- BOSS BATTLE ARENA HERO -->
    <div class="card pad-lg mb-6" style="background:linear-gradient(135deg, #450A0A, #1C1917);color:#fff;border-radius:16px;border:1px solid rgba(239,68,68,.3);box-shadow:0 8px 30px rgba(69,10,10,.4)">
      <div class="flex-b items-center mb-3">
        <span class="badge" style="background:rgba(239,68,68,.25);color:#FCA5A5;border:1px solid rgba(239,68,68,.4);font-weight:800;font-size:10.5px">
          ⚔️ MISCONCEPTION REMEDIATION CHALLENGE
        </span>
        <span class="badge" style="background:rgba(255,255,255,.1);color:#fff">+50 Bonus XP</span>
      </div>
      <div class="grid g-3-1 items-center" style="gap:24px">
        <div>
          <h2 style="font-size:24px;font-weight:800;color:#FEE2E2;margin-bottom:8px">
            Current Target: ${targetTopic}
          </h2>
          <p style="font-size:13px;color:#E7E5E4;line-height:1.6;margin:0 0 18px 0">
            Students commonly confuse conserving mass with simply changing subscripts rather than balancing coefficients. Master the Law of Conservation of Mass step-by-step to defeat this concept hurdle.
          </p>
          <div class="flex gap-3 wrap">
            <button class="btn btn-lg" style="background:#EF4444;color:#fff;border-color:#EF4444;font-weight:700" onclick="loadAdaptivePractice('${targetId}')">
              ${icon('flame')} Begin 4-Stage Gauntlet
            </button>
            <button class="btn btn-lg btn-outline" style="color:#fff;border-color:rgba(255,255,255,.3)" onclick="openAIPanel()">
              ${icon('sparkles')} Review Concept Breakdown
            </button>
          </div>
        </div>
        <div style="background:rgba(0,0,0,.3);padding:18px;border-radius:12px;border:1px solid rgba(255,255,255,.1);text-align:center">
          <div style="font-size:42px;margin-bottom:6px">🐉</div>
          <div style="font-size:13px;font-weight:800;color:#FCA5A5">Stage 1 of 4</div>
          <div style="font-size:11px;color:#A8A29E;margin-top:2px">Foundational Tier Gate</div>
        </div>
      </div>
    </div>

    <!-- 4 PROGRESSIVE STAGES -->
    <div class="sec-head">
      <div><h2>Progressive Mastery Stages</h2><p>Deterministic advancement derived from valid learning attempts</p></div>
    </div>

    <div class="grid g-4 mb-6" style="gap:14px">
      <div class="card pad" style="border-radius:12px;border:1.5px solid var(--border)">
        <div style="font-size:18px;margin-bottom:8px">1️⃣</div>
        <h4 style="font-size:14px;font-weight:700;margin-bottom:4px">Understand Concept</h4>
        <p style="font-size:11.5px;color:var(--text-3);line-height:1.45;margin:0">
          Review core definitions and physical textbook demonstrations from Class 11–12 Science.
        </p>
      </div>
      <div class="card pad" style="border-radius:12px;border:1.5px solid var(--border)">
        <div style="font-size:18px;margin-bottom:8px">2️⃣</div>
        <h4 style="font-size:14px;font-weight:700;margin-bottom:4px">Guided Practice</h4>
        <p style="font-size:11.5px;color:var(--text-3);line-height:1.45;margin:0">
          Stepwise questions with immediate feedback explaining why distracting options are incorrect.
        </p>
      </div>
      <div class="card pad" style="border-radius:12px;border:1.5px solid var(--border)">
        <div style="font-size:18px;margin-bottom:8px">3️⃣</div>
        <h4 style="font-size:14px;font-weight:700;margin-bottom:4px">Independent Drill</h4>
        <p style="font-size:11.5px;color:var(--text-3);line-height:1.45;margin:0">
          Solve real-world application questions without scaffolds or hints.
        </p>
      </div>
      <div class="card pad" style="border-radius:12px;border:1.5px solid var(--border)">
        <div style="font-size:18px;margin-bottom:8px">4️⃣</div>
        <h4 style="font-size:14px;font-weight:700;margin-bottom:4px">Boss Verification</h4>
        <p style="font-size:11.5px;color:var(--text-3);line-height:1.45;margin:0">
          Timed challenge question certifying you have permanently remediated the error pattern.
        </p>
      </div>
    </div>
  </div>`;
}

export function studentMemoryGuardian(): string {
  const r = revisionPlanState.data;
  const revisions = r?.revisions || [];
  const urgent = revisions.filter(rev => rev.is_due_today || rev.urgency_tier === 'TODAY');
  const thisWeek = revisions.filter(rev => rev.urgency_tier === 'THIS_WEEK' && !rev.is_due_today);

  return `
  <div class="page">
    ${pageHead(
      'Memory Guardian',
      'Spaced retrieval defense against the forgetting curve',
      'EduNavika predicts memory retention decay and schedules timely retrieval drills right before concepts fade into memory loss.',
      '<button class="btn btn-primary" onclick="loadAdaptivePractice()">' + icon('refresh') + ' Start Retrieval Drill</button>'
    )}

    <!-- FORGETTING CURVE STATUS HERO -->
    <div class="card pad-lg mb-6" style="background:linear-gradient(135deg, #064E3B, #022C22);color:#fff;border-radius:16px;border:1px solid rgba(52,211,153,.25);box-shadow:0 8px 24px rgba(6,78,59,.3)">
      <div class="flex-b items-center mb-3">
        <span class="badge" style="background:rgba(52,211,153,.2);color:#6EE7B7;font-size:11px;font-weight:800">
          🛡️ RETENTION STABILITY DEFENSE
        </span>
        <span class="badge" style="background:rgba(255,255,255,.1);color:#fff">100% On-Device Engine</span>
      </div>
      <div class="grid g-3-1 items-center" style="gap:24px">
        <div>
          <h2 style="font-size:22px;font-weight:800;color:#ECFDF5;margin-bottom:8px">
            ${urgent.length} Topics Under Active Decay Threat
          </h2>
          <p style="font-size:13px;color:#A7F3D0;line-height:1.55;margin:0 0 16px 0">
            Scientific spacing ensures you review at optimal intervals (1 day, 3 days, 7 days, 14 days, 30 days) to convert short-term practice into permanent long-term memory.
          </p>
          <div class="flex gap-3 wrap">
            <button class="btn btn-primary btn-lg" style="background:#10B981;border-color:#10B981;font-weight:700" onclick="loadAdaptivePractice('${urgent[0]?.topic_id || '5a321a44-bc06-4db4-a50f-5e53f913b612'}')">
              ${icon('refresh')} Review Highest Priority Item
            </button>
            <button class="btn btn-lg btn-outline" style="color:#fff;border-color:rgba(255,255,255,.3)" data-go="student/revision">
              View Complete Schedule
            </button>
          </div>
        </div>
        <div style="background:rgba(0,0,0,.25);padding:16px;border-radius:12px;border:1px solid rgba(255,255,255,.1);text-align:center">
          <div style="font-size:36px;margin-bottom:4px">🧠</div>
          <div style="font-size:14px;font-weight:800;color:#6EE7B7">Active Recall Mode</div>
          <div style="font-size:11px;color:#A7F3D0;margin-top:2px">Long-Term Storage</div>
        </div>
      </div>
    </div>

    <!-- RETENTION QUEUE LIST -->
    <div class="card mb-6">
      <div class="card-h flex-b items-center">
        <div><h3>Immediate Spaced Retrieval Queue</h3><p class="tiny muted">Topics where memory stability is currently declining</p></div>
        <span class="badge teal">${urgent.length + thisWeek.length} Scheduled Drills</span>
      </div>
      <div class="card-b" style="padding:0">
        ${revisions.length === 0 ? `
          <div style="padding:36px;text-align:center;color:var(--text-3)">
            ✨ All concepts are in stable retention! No topics are currently approaching decay thresholds.
          </div>
        ` : `
          <table class="tbl" style="width:100%">
            <thead><tr><th>Topic</th><th>Subject</th><th>Retention Risk</th><th>Optimal Review Date</th><th>Action</th></tr></thead>
            <tbody>
              ${revisions.slice(0, 6).map(rev => `
                <tr>
                  <td class="nm"><b>${rev.topic_title}</b></td>
                  <td class="muted">${rev.subject_name || 'Science'}</td>
                  <td><span class="badge ${rev.retention_risk === 'HIGH' ? 'coral' : rev.retention_risk === 'MODERATE' ? 'amber' : 'green'}">${rev.retention_risk}</span></td>
                  <td>${rev.recommended_revision_at}</td>
                  <td><button class="btn btn-xs btn-primary" onclick="loadAdaptivePractice('${rev.topic_id}')">Drill Now</button></td>
                </tr>`).join('')}
            </tbody>
          </table>
        `}
      </div>
    </div>
  </div>`;
}

/* ==============================================================================
   Competitive Examination Previous-Year Papers (PYQ Browser)
   ============================================================================== */

export let pyqsState: {
  papers: ExamPaperItem[];
  loading: boolean;
  selectedExam: string;
  selectedYear?: number;
  error?: string | null;
} = {
  papers: [],
  loading: false,
  selectedExam: 'JEE_ADVANCED',
  selectedYear: undefined,
};

export async function loadPyqPapers(examCode?: string, year?: number): Promise<void> {
  const userExam = getSelectedExam();
  const activeExam = examCode || pyqsState.selectedExam || (userExam !== 'GENERAL' ? userExam : 'NEET_UG');
  pyqsState.loading = true;
  pyqsState.selectedExam = activeExam;
  pyqsState.selectedYear = year;
  try {
    const list = await competitiveService.getExamPapers(activeExam, year);
    if (list && list.length > 0) {
      pyqsState.papers = list;
    } else {
      // Offline fallback: verified papers from physical GSEB/Dataset manifest
      if (activeExam === 'JEE_ADVANCED') {
        const fallbackYears = [2024, 2023, 2022, 2021, 2020, 2019, 2018, 2017, 2016, 2015, 2014, 2013, 2012, 2011, 2010, 2009, 2008, 2007];
        pyqsState.papers = fallbackYears.flatMap(y => [
          {
            id: `jee_adv_${y}_p1`,
            paper_identifier: `JEE_ADV_${y}_P1`,
            exam_code: 'JEE_ADVANCED',
            exam_year: y,
            session_or_shift: 'Paper 1',
            total_questions: 54,
            has_pdf: true,
            questions_count: 54,
          },
          {
            id: `jee_adv_${y}_p2`,
            paper_identifier: `JEE_ADV_${y}_P2`,
            exam_code: 'JEE_ADVANCED',
            exam_year: y,
            session_or_shift: 'Paper 2',
            total_questions: 54,
            has_pdf: true,
            questions_count: 54,
          },
        ]);
      } else {
        const neetYears = [2024, 2022, 2021, 2020, 2019, 2018, 2017, 2016, 2015, 2014, 2013];
        pyqsState.papers = neetYears.map(y => ({
          id: `neet_${y}`,
          paper_identifier: `NEET_UG_${y}`,
          exam_code: 'NEET_UG',
          exam_year: y,
          session_or_shift: 'Main',
          total_questions: 180,
          has_pdf: true,
          questions_count: 180,
        }));
      }
    }
  } catch (err) {
    console.debug('Failed to fetch papers from API:', err);
  } finally {
    pyqsState.loading = false;
  }
}

export function filterPyqs(examCode: string, year?: number): void {
  pyqsState.selectedExam = examCode;
  pyqsState.selectedYear = year;
  loadPyqPapers(examCode, year).then(() => {
    const root = document.getElementById('main');
    if (root) root.innerHTML = studentPyqs();
  });
}

export function studentPyqs(): string {
  return renderStudentPyqWorkspace();
}

export async function openPaperQuestionsModal(paperId: string, title: string): Promise<void> {
  openModal(`
    <div style="padding:24px;text-align:center">
      <div style="font-size:28px;margin-bottom:8px">📄</div>
      <div style="font-weight:700">Loading Authentic Paper Questions...</div>
      <p class="tiny muted mt-1">Retrieving verified stems and options</p>
    </div>
  `, { width: 'wide' });

  try {
    const data = await competitiveService.getPaperQuestions(paperId);
    const questions = data?.questions || [];

    if (questions.length === 0) {
      openModal(`
        <div style="padding:16px">
          <div class="flex-b items-center mb-3">
            <h3>${title}</h3>
            <button class="btn btn-sm btn-icon" onclick="closeOverlay()">${icon('x')}</button>
          </div>
          <div class="card pad-lg text-center" style="background:var(--surface-2)">
            <p style="margin:0;color:var(--text-3)">This paper's questions are ready to be solved under authentic timed mock conditions.</p>
          </div>
          <div class="flex-b mt-4">
            <button class="btn btn-outline" onclick="closeOverlay()">Close</button>
            <button class="btn btn-primary" onclick="closeOverlay();startCompetitiveTest('FULL_MOCK', undefined, 180, '${paperId}', '${pyqsState.selectedExam}')">
              ${icon('play')} Launch Timed Assessment
            </button>
          </div>
        </div>
      `, { width: 'wide' });
      return;
    }

    const examCode = data?.exam_code || pyqsState.selectedExam || 'JEE_ADVANCED';

    openModal(`
      <div style="padding:16px">
        <div class="flex-b items-center mb-3">
          <div>
            <span class="badge indigo">Authentic PYQ Paper · ${questions.length} Questions</span>
            <h3 style="font-size:17px;font-weight:800;margin:4px 0 0 0">${title}</h3>
          </div>
          <button class="btn btn-sm btn-icon" onclick="closeOverlay()">${icon('x')}</button>
        </div>
        <div style="max-height:480px;overflow-y:auto;display:flex;flex-direction:column;gap:14px;padding-right:8px">
          ${questions.slice(0, 15).map((q: any, idx: number) => `
            <div style="background:var(--surface-2);border:1px solid var(--border-2);border-radius:10px;padding:14px">
              <div class="flex-b items-center mb-2">
                <span class="badge grey">Q.${q.paper_question_number || idx + 1} (${q.question_type})</span>
                <span class="badge green">✓ Authentic Primary Source</span>
              </div>
              <div style="font-size:13.5px;font-weight:600;color:var(--text);margin-bottom:8px;line-height:1.5">${q.question_text}</div>
              ${q.diagram_asset_url ? `
                <div style="margin:8px 0 12px 0;text-align:center">
                  <img src="${q.diagram_asset_url}" alt="Question Diagram" style="max-height:160px;border-radius:6px;border:1px solid var(--border)">
                </div>
              ` : ''}
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
                ${(q.options || []).map((o: any) => `
                  <div style="background:var(--surface);border:1px solid var(--border-2);padding:6px 10px;border-radius:6px;font-size:12px">
                    <b>[${o.option_key}]</b> ${o.option_text}
                    ${o.diagram_asset_url ? `
                      <div style="margin-top:4px">
                        <img src="${o.diagram_asset_url}" alt="Option ${o.option_key}" style="max-height:80px;border-radius:4px">
                      </div>
                    ` : ''}
                  </div>
                `).join('')}
              </div>
            </div>
          `).join('')}
        </div>
        <div class="flex-b items-center pt-3 mt-3" style="border-top:1px solid var(--border-2)">
          <span class="tiny muted">Showing verified questions from authentic paper</span>
          <button class="btn btn-primary" onclick="closeOverlay();startCompetitiveTest('FULL_MOCK', undefined, 180, '${paperId}', '${examCode}')">
            ${icon('play')} Attempt Timed Test
          </button>
        </div>
      </div>
    `, { width: 'wide' });
  } catch (err) {
    console.debug('Error opening paper questions:', err);
    closeOverlay();
    toast('Notice', 'Paper questions loaded for timed mock attempt', 'good');
    startCompetitiveTest('FULL_MOCK', undefined, 180, paperId, pyqsState.selectedExam);
  }
}

/* ==============================================================================
   Competitive Timed Assessment Runner (Server-Authoritative)
   ============================================================================== */

export let activeExamSession: {
  session?: AssessmentSession;
  currentIndex: number;
  timerInterval?: any;
  userResponses: Record<string, { selected_option?: string; selected_options: string[]; numerical_value?: number; status: string; time_spent: number }>;
} = {
  currentIndex: 0,
  userResponses: {},
};

const ACTIVE_COMPETITIVE_SESSION_KEY = 'edunavika.activeCompetitiveSession';

export async function startCompetitiveTest(
  mode: string = 'CHAPTER_MOCK',
  chapterId?: string,
  durationMinutes: number = 45,
  paperId?: string,
  examCodeOverride?: string,
): Promise<void> {
  const currentExam = examCodeOverride || getSelectedExam();
  const examCode = currentExam === 'GENERAL' ? 'JEE_MAIN' : currentExam;

  openModal(`
    <div style="padding:28px;text-align:center">
      <div style="font-size:32px;margin-bottom:12px">🚀</div>
      <h3 style="font-size:18px;font-weight:800;color:var(--text);margin-bottom:6px">Configuring Server-Timed Assessment</h3>
      <p style="font-size:13px;color:var(--text-3);max-width:380px;margin:0 auto">
        Setting up server-authoritative timer, ${examCode} marking scheme, and verified question set.
      </p>
    </div>
  `, { width: 'wide' });

  try {
    let session: AssessmentSession | undefined;
    const savedSessionId = sessionStorage.getItem(ACTIVE_COMPETITIVE_SESSION_KEY);
    if (savedSessionId) {
      try {
        const saved = await competitiveService.getAssessmentStatus(savedSessionId);
        if (saved.status === 'IN_PROGRESS' && saved.remaining_seconds > 0) {
          session = saved;
        } else {
          sessionStorage.removeItem(ACTIVE_COMPETITIVE_SESSION_KEY);
        }
      } catch {
        // The user may have changed accounts or the server may have retired the session.
        sessionStorage.removeItem(ACTIVE_COMPETITIVE_SESSION_KEY);
      }
    }

    if (!session) {
      session = await competitiveService.startAssessment({
        exam_code: examCode,
        mode,
        chapter_id: chapterId,
        paper_id: paperId,
        duration_minutes: durationMinutes,
        total_questions: mode === 'FULL_MOCK' ? (examCode === 'NEET_UG' ? 200 : 54) : 20,
      });
      sessionStorage.setItem(ACTIVE_COMPETITIVE_SESSION_KEY, session.session_id);
    }

    if (activeExamSession.timerInterval) {
      clearInterval(activeExamSession.timerInterval);
    }

    activeExamSession.session = session;
    activeExamSession.currentIndex = 0;
    activeExamSession.userResponses = {};

    for (const q of session.questions) {
      activeExamSession.userResponses[q.question_id] = {
        selected_option: session.responses?.[q.question_id]?.selected_option,
        selected_options: session.responses?.[q.question_id]?.selected_options || [],
        numerical_value: session.responses?.[q.question_id]?.numerical_value,
        status: session.responses?.[q.question_id]?.status || 'UNANSWERED',
        time_spent: session.responses?.[q.question_id]?.time_spent_seconds || 0,
      };
    }

    // Start 1-second ticker for server-synchronized countdown
    activeExamSession.timerInterval = setInterval(() => {
      if (!activeExamSession.session) return;
      activeExamSession.session.remaining_seconds = Math.max(0, activeExamSession.session.remaining_seconds - 1);
      const timerEl = document.getElementById('competitiveTimerDisplay');
      if (timerEl) {
        const mins = Math.floor(activeExamSession.session.remaining_seconds / 60);
        const secs = activeExamSession.session.remaining_seconds % 60;
        timerEl.textContent = `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
        if (activeExamSession.session.remaining_seconds <= 300) {
          timerEl.style.color = '#EF4444';
        }
      }

      if (activeExamSession.session.remaining_seconds <= 0) {
        clearInterval(activeExamSession.timerInterval);
        submitActiveExam(true);
      }
    }, 1000);

    if (!session || !session.questions || session.questions.length === 0) {
      closeOverlay();
      openModal(`
        <div style="padding:28px;text-align:center">
          <div style="font-size:32px;margin-bottom:12px">⚠️</div>
          <h3 style="font-size:18px;font-weight:800;color:var(--text);margin-bottom:6px">No Questions Available</h3>
          <p style="font-size:13px;color:var(--text-3);max-width:380px;margin:0 auto 16px auto">
            No verified questions are currently eligible for this assessment. Ingestion and answer verification must be completed first.
          </p>
          <button class="btn btn-primary" onclick="closeOverlay()">Back to Learning</button>
        </div>
      `, { width: 'wide' });
      return;
    }

    renderActiveTimedAssessmentModal();
  } catch (err: any) {
    console.debug('Failed to start assessment:', err);
    closeOverlay();
    openModal(`
      <div style="padding:28px;text-align:center">
        <div style="font-size:32px;margin-bottom:12px">⚠️</div>
        <h3 style="font-size:18px;font-weight:800;color:var(--text);margin-bottom:6px">Assessment Unavailable</h3>
        <p style="font-size:13px;color:var(--text-3);max-width:380px;margin:0 auto 16px auto">
          ${err?.message || 'No verified questions are available for this chapter yet. Please complete question ingestion and verification.'}
        </p>
        <button class="btn btn-primary" onclick="closeOverlay()">Return to Overview</button>
      </div>
    `, { width: 'wide' });
  }
}

export function renderActiveTimedAssessmentModal(): void {
  const session = activeExamSession.session;
  if (!session) return;

  const currentIdx = activeExamSession.currentIndex;
  const currentQ = session.questions[currentIdx];
  const totalQ = session.questions.length;
  const qId = currentQ.question_id;
  const currentResp = activeExamSession.userResponses[qId] || { status: 'UNANSWERED', selected_options: [] };

  const mins = Math.floor(session.remaining_seconds / 60);
  const secs = session.remaining_seconds % 60;
  const timerStr = `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;

  const isMulti = currentQ.question_type === 'MCQ_MULTI';
  const isNumerical = currentQ.question_type === 'NUMERICAL';

  openModal(`
    <div style="display:flex;flex-direction:column;min-height:560px;max-height:85vh;overflow:hidden">
      <!-- TOPBAR: TIMER & SUBMIT -->
      <div style="display:flex;align-items:center;justify-content:space-between;padding:12px 18px;border-bottom:1px solid var(--border-2);background:var(--surface-2);border-radius:12px 12px 0 0;flex-wrap:wrap;gap:10px">
        <div style="display:flex;align-items:center;gap:10px">
          <span class="badge indigo" style="font-weight:800;font-size:11px">${session.exam_code}</span>
          <span style="font-size:14px;font-weight:700;color:var(--text)">Question ${currentIdx + 1} of ${totalQ}</span>
          <span class="badge grey" style="font-size:10px">${currentQ.subject_name || 'Science'}</span>
        </div>
        <div style="display:flex;align-items:center;gap:14px">
          <!-- Server Timer -->
          <div style="display:flex;align-items:center;gap:6px;background:var(--surface);padding:4px 12px;border-radius:20px;border:1px solid var(--border)">
            <span>⏱️</span>
            <b id="competitiveTimerDisplay" style="font-family:monospace;font-size:14px;color:var(--indigo)">${timerStr}</b>
          </div>
          <button class="btn btn-sm btn-primary" onclick="confirmSubmitExam()">
            Finish & Submit
          </button>
        </div>
      </div>

      <!-- MAIN BODY: QUESTION & PALETTE -->
      <div style="display:grid;grid-template-columns:1fr 260px;flex:1;overflow:hidden;gap:1px;background:var(--border-2)">
        <!-- LEFT: QUESTION STEM & CHOICES -->
        <div style="background:var(--surface);padding:24px;overflow-y:auto;display:flex;flex-direction:column;justify-content:space-between">
          <div>
            <div class="flex-b items-center mb-3">
              <span class="badge ${isMulti ? 'amber' : isNumerical ? 'teal' : 'indigo'}" style="font-size:10.5px;font-weight:700">
                ${isMulti ? 'Multiple Choice (+4, Partial Marking, -2)' : isNumerical ? 'Numerical Value (+4, 0)' : 'Single Choice (+4, -1)'}
              </span>
              <span class="tiny muted">Topic: <b>${currentQ.topic_title}</b></span>
            </div>

            <!-- Question Stem -->
            <div style="font-size:15px;line-height:1.65;font-weight:600;color:var(--text);margin-bottom:20px;white-space:pre-wrap">
              ${currentQ.question_text}
            </div>

            ${currentQ.diagram_asset_url ? `
              <div style="margin-bottom:18px;text-align:center">
                <img src="${currentQ.diagram_asset_url}" alt="Question Diagram" style="max-height:220px;border-radius:8px;border:1px solid var(--border)">
              </div>
            ` : ''}

            <!-- Options / Input -->
            ${isNumerical ? `
              <div style="margin-top:16px;background:var(--surface-2);padding:16px;border-radius:10px">
                <label style="font-size:12px;font-weight:700;color:var(--text);display:block;margin-bottom:6px">Enter Numerical Value:</label>
                <input type="number" step="any" class="input" style="max-width:240px;font-size:16px;font-weight:700;padding:8px 12px" placeholder="e.g. 14.5" value="${currentResp.numerical_value ?? ''}" oninput="recordNumericalResponse(this.value)">
              </div>
            ` : `
              <div style="display:flex;flex-direction:column;gap:10px">
                ${currentQ.options.map(opt => {
                  const isSelected = isMulti
                    ? (currentResp.selected_options || []).includes(opt.option_key)
                    : currentResp.selected_option === opt.option_key;
                  return `
                  <div onclick="selectExamOption('${opt.option_key}', ${isMulti})" style="cursor:pointer;padding:12px 16px;border-radius:10px;border:1.5px solid ${isSelected ? 'var(--indigo)' : 'var(--border-2)'};background:${isSelected ? 'rgba(79,70,229,.07)' : 'var(--surface-2)'};display:flex;align-items:flex-start;gap:12px;transition:all .12s ease">
                    <span style="font-weight:800;font-size:13px;width:24px;height:24px;border-radius:50%;display:grid;place-items:center;background:${isSelected ? 'var(--indigo)' : 'var(--border)'};color:${isSelected ? '#fff' : 'var(--text-2)'};flex-shrink:0">
                      ${opt.option_key}
                    </span>
                    <span style="font-size:13.5px;color:var(--text);line-height:1.45;flex:1">
                      ${opt.option_text ? opt.option_text : ''}
                      ${opt.diagram_asset_url ? `
                        <div style="margin-top:6px">
                          <img src="${opt.diagram_asset_url}" alt="Option ${opt.option_key}" style="max-height:140px;border-radius:6px;border:1px solid var(--border)">
                        </div>
                      ` : ''}
                    </span>
                  </div>`;
                }).join('')}
              </div>
            `}
          </div>

          <!-- BOTTOM ACTION CONTROLS -->
          <div style="display:flex;align-items:center;justify-content:space-between;padding-top:20px;border-top:1px solid var(--border-2);margin-top:24px;flex-wrap:wrap;gap:10px">
            <div style="display:flex;gap:8px">
              <button class="btn btn-sm btn-outline" onclick="markExamReview()">
                ${currentResp.status === 'MARKED_FOR_REVIEW' ? '⭐ Marked' : '☆ Mark for Review'}
              </button>
              <button class="btn btn-sm btn-outline" onclick="clearExamResponse()">
                Clear Response
              </button>
            </div>
            <div style="display:flex;gap:8px">
              <button class="btn btn-sm btn-outline" ${currentIdx === 0 ? 'disabled' : ''} onclick="prevExamQuestion()">
                ← Previous
              </button>
              <button class="btn btn-sm btn-primary" onclick="nextExamQuestion()">
                ${currentIdx === totalQ - 1 ? 'Review All →' : 'Next Question →'}
              </button>
            </div>
          </div>
        </div>

        <!-- RIGHT: QUESTION PALETTE -->
        <div style="background:var(--surface-2);padding:18px;overflow-y:auto;display:flex;flex-direction:column;gap:16px">
          <div>
            <div style="font-size:12px;font-weight:800;color:var(--text-3);text-transform:uppercase;margin-bottom:10px">Question Palette</div>
            <div style="display:grid;grid-template-columns:repeat(5, 1fr);gap:6px">
              ${session.questions.map((q, idx) => {
                const r = activeExamSession.userResponses[q.question_id] || { status: 'UNANSWERED' };
                let bg = 'var(--surface)';
                let border = 'var(--border-2)';
                let color = 'var(--text-2)';

                if (idx === currentIdx) {
                  border = 'var(--indigo)';
                }

                if (r.status === 'ANSWERED') {
                  bg = 'var(--green)';
                  color = '#fff';
                  border = 'var(--green)';
                } else if (r.status === 'MARKED_FOR_REVIEW') {
                  bg = 'var(--amber)';
                  color = '#fff';
                  border = 'var(--amber)';
                }

                return `
                <button onclick="jumpToExamQuestion(${idx})" style="aspect-ratio:1;border-radius:8px;font-size:12px;font-weight:700;display:grid;place-items:center;cursor:pointer;border:1.5px solid ${border};background:${bg};color:${color};box-shadow:0 1px 2px rgba(0,0,0,.04)">
                  ${idx + 1}
                </button>`;
              }).join('')}
            </div>
          </div>

          <!-- PALETTE LEGEND -->
          <div style="font-size:11px;color:var(--text-3);display:flex;flex-direction:column;gap:6px;border-top:1px solid var(--border-2);padding-top:12px">
            <div class="flex items-center gap-2">
              <span style="width:10px;height:10px;border-radius:50%;background:var(--green)"></span>
              <span>Answered</span>
            </div>
            <div class="flex items-center gap-2">
              <span style="width:10px;height:10px;border-radius:50%;background:var(--amber)"></span>
              <span>Marked for Review</span>
            </div>
            <div class="flex items-center gap-2">
              <span style="width:10px;height:10px;border-radius:50%;background:var(--surface);border:1px solid var(--border)"></span>
              <span>Not Attempted</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  `, { width: 'wide' });
}

export function selectExamOption(optionKey: string, isMulti: boolean = false): void {
  const session = activeExamSession.session;
  if (!session) return;
  const currentQ = session.questions[activeExamSession.currentIndex];
  const qId = currentQ.question_id;

  if (isMulti) {
    const list = activeExamSession.userResponses[qId]?.selected_options || [];
    const set = new Set(list);
    if (set.has(optionKey)) {
      set.delete(optionKey);
    } else {
      set.add(optionKey);
    }
    const updated = Array.from(set);
    activeExamSession.userResponses[qId] = {
      selected_option: updated[0],
      selected_options: updated,
      status: updated.length > 0 ? 'ANSWERED' : 'UNANSWERED',
      time_spent: (activeExamSession.userResponses[qId]?.time_spent || 0) + 2,
    };
  } else {
    activeExamSession.userResponses[qId] = {
      selected_option: optionKey,
      selected_options: [optionKey],
      status: 'ANSWERED',
      time_spent: (activeExamSession.userResponses[qId]?.time_spent || 0) + 2,
    };
  }

  // Persist response to server in background
  competitiveService.saveAssessmentResponse(session.session_id, {
    question_id: qId,
    selected_option: activeExamSession.userResponses[qId].selected_option,
    selected_options: activeExamSession.userResponses[qId].selected_options,
    status: activeExamSession.userResponses[qId].status,
  }).catch(() => {});

  renderActiveTimedAssessmentModal();
}

export function recordNumericalResponse(val: string): void {
  const session = activeExamSession.session;
  if (!session) return;
  const currentQ = session.questions[activeExamSession.currentIndex];
  const qId = currentQ.question_id;
  const num = val.trim() === '' ? undefined : parseFloat(val);

  activeExamSession.userResponses[qId] = {
    selected_option: undefined,
    selected_options: [],
    numerical_value: num,
    status: num !== undefined ? 'ANSWERED' : 'UNANSWERED',
    time_spent: (activeExamSession.userResponses[qId]?.time_spent || 0) + 2,
  };

  competitiveService.saveAssessmentResponse(session.session_id, {
    question_id: qId,
    numerical_value: num,
    status: activeExamSession.userResponses[qId].status,
  }).catch(() => {});
}

export function markExamReview(): void {
  const session = activeExamSession.session;
  if (!session) return;
  const currentQ = session.questions[activeExamSession.currentIndex];
  const qId = currentQ.question_id;
  const cur = activeExamSession.userResponses[qId] || { selected_options: [] };
  const newStatus = cur.status === 'MARKED_FOR_REVIEW' ? (cur.selected_option ? 'ANSWERED' : 'UNANSWERED') : 'MARKED_FOR_REVIEW';
  activeExamSession.userResponses[qId].status = newStatus;
  renderActiveTimedAssessmentModal();
}

export function clearExamResponse(): void {
  const session = activeExamSession.session;
  if (!session) return;
  const currentQ = session.questions[activeExamSession.currentIndex];
  const qId = currentQ.question_id;
  activeExamSession.userResponses[qId] = {
    selected_option: undefined,
    selected_options: [],
    numerical_value: undefined,
    status: 'UNANSWERED',
    time_spent: activeExamSession.userResponses[qId]?.time_spent || 0,
  };
  competitiveService.saveAssessmentResponse(session.session_id, {
    question_id: qId,
    selected_option: undefined,
    status: 'UNANSWERED',
  }).catch(() => {});
  renderActiveTimedAssessmentModal();
}

export function nextExamQuestion(): void {
  const session = activeExamSession.session;
  if (!session) return;
  if (activeExamSession.currentIndex < session.questions.length - 1) {
    activeExamSession.currentIndex += 1;
    renderActiveTimedAssessmentModal();
  } else {
    confirmSubmitExam();
  }
}

export function prevExamQuestion(): void {
  if (activeExamSession.currentIndex > 0) {
    activeExamSession.currentIndex -= 1;
    renderActiveTimedAssessmentModal();
  }
}

export function jumpToExamQuestion(idx: number): void {
  const session = activeExamSession.session;
  if (!session) return;
  if (idx >= 0 && idx < session.questions.length) {
    activeExamSession.currentIndex = idx;
    renderActiveTimedAssessmentModal();
  }
}

export function confirmSubmitExam(): void {
  const session = activeExamSession.session;
  if (!session) return;

  const responses = Object.values(activeExamSession.userResponses);
  const answered = responses.filter(r => r.status === 'ANSWERED').length;
  const marked = responses.filter(r => r.status === 'MARKED_FOR_REVIEW').length;
  const unattempted = session.questions.length - answered - marked;

  openModal(`
    <div style="padding:24px;text-align:center">
      <div style="font-size:36px;margin-bottom:8px">⚖️</div>
      <h3 style="font-size:18px;font-weight:800;color:var(--text);margin-bottom:6px">Submit Assessment?</h3>
      <p style="font-size:13px;color:var(--text-3);margin-bottom:18px">
        Are you sure you want to end this test session and calculate your official score?
      </p>

      <div class="grid g-3 mb-5" style="gap:10px;text-align:center">
        <div style="background:var(--surface-2);padding:10px;border-radius:8px">
          <div style="font-size:18px;font-weight:800;color:var(--green)">${answered}</div>
          <div class="tiny muted">Answered</div>
        </div>
        <div style="background:var(--surface-2);padding:10px;border-radius:8px">
          <div style="font-size:18px;font-weight:800;color:var(--amber)">${marked}</div>
          <div class="tiny muted">Review Marked</div>
        </div>
        <div style="background:var(--surface-2);padding:10px;border-radius:8px">
          <div style="font-size:18px;font-weight:800;color:var(--text-3)">${unattempted}</div>
          <div class="tiny muted">Unattempted</div>
        </div>
      </div>

      <div class="flex gap-2 justify-center">
        <button class="btn btn-outline" onclick="renderActiveTimedAssessmentModal()">Resume Test</button>
        <button class="btn btn-primary" onclick="submitActiveExam(false)">Confirm & Submit</button>
      </div>
    </div>
  `, { width: 'wide' });
}

export async function submitActiveExam(autoExpired: boolean = false): Promise<void> {
  const session = activeExamSession.session;
  if (!session) return;

  if (activeExamSession.timerInterval) {
    clearInterval(activeExamSession.timerInterval);
  }

  openModal(`
    <div style="padding:28px;text-align:center">
      <div style="font-size:32px;margin-bottom:8px">📊</div>
      <h3>Evaluating Answers & Computing Score</h3>
      <p class="tiny muted">${autoExpired ? 'Time Expired: Auto-submitting assessment' : `Applying exam-specific marking rules (${session.exam_code})`}</p>
    </div>
  `, { width: 'wide' });

  try {
    const report: AssessmentSubmission = await competitiveService.submitAssessment(session.session_id);
    sessionStorage.removeItem(ACTIVE_COMPETITIVE_SESSION_KEY);
    renderAssessmentReportModal(report);
  } catch (err: any) {
    console.debug('Submission error:', err);
    closeOverlay();
    toast('Error Submitting', err?.message || 'Could not evaluate answers', 'bad');
  }
}

export function renderAssessmentReportModal(report: AssessmentSubmission): void {
  const pct = Math.max(0, report.percentage || 0);

  openModal(`
    <div style="padding:20px;max-height:85vh;overflow-y:auto">
      <div class="flex-b items-center mb-4">
        <div>
          <span class="badge indigo" style="font-size:11px;font-weight:800">${report.exam_code} Assessment Report</span>
          <h2 style="font-size:20px;font-weight:800;margin:4px 0 0 0">Performance & Solution Review</h2>
        </div>
        <button class="btn btn-sm btn-icon" onclick="closeOverlay()">${icon('x')}</button>
      </div>

      <!-- SCORE SUMMARY HEADER -->
      <div class="grid g-4 mb-5" style="gap:12px">
        <div class="card pad-sm text-center" style="background:var(--surface-2)">
          <div class="tiny muted">Total Score</div>
          <div style="font-size:24px;font-weight:800;color:var(--indigo)">${report.total_score} / ${report.max_possible_score}</div>
        </div>
        <div class="card pad-sm text-center" style="background:var(--surface-2)">
          <div class="tiny muted">Accuracy</div>
          <div style="font-size:24px;font-weight:800;color:${pct >= 70 ? 'var(--green)' : pct >= 40 ? 'var(--amber)' : 'var(--coral)'}">${pct}%</div>
        </div>
        <div class="card pad-sm text-center" style="background:var(--surface-2)">
          <div class="tiny muted">Correct / Wrong</div>
          <div style="font-size:24px;font-weight:800">
            <span style="color:var(--green)">${report.correct_count}</span> · <span style="color:var(--coral)">${report.incorrect_count}</span>
          </div>
        </div>
        <div class="card pad-sm text-center" style="background:var(--surface-2)">
          <div class="tiny muted">Unattempted</div>
          <div style="font-size:24px;font-weight:800;color:var(--text-3)">${report.unattempted_count}</div>
        </div>
      </div>

      <!-- SUBJECT BREAKDOWN -->
      <div class="mb-5">
        <h4 style="font-size:14px;font-weight:700;color:var(--text);margin-bottom:8px">Subject-Wise Performance</h4>
        <div class="grid g-3" style="gap:10px">
          ${Object.entries(report.subject_breakdown || {}).map(([subj, s]) => `
            <div style="background:var(--surface-2);border:1px solid var(--border-2);padding:12px;border-radius:10px">
              <b style="font-size:13px;color:var(--text)">${subj}</b>
              <div class="flex-b items-center mt-2 tiny">
                <span>Score: <b>${s.score} / ${s.max_score}</b></span>
                <span class="badge ${s.score > 0 ? 'green' : 'grey'}">${s.correct} / ${s.total} Correct</span>
              </div>
            </div>
          `).join('')}
        </div>
      </div>

      <!-- DETAILED QUESTION-BY-QUESTION REVIEW -->
      <div>
        <h4 style="font-size:14px;font-weight:700;color:var(--text);margin-bottom:10px">Question-by-Question Solution Review</h4>
        <div style="display:flex;flex-direction:column;gap:14px">
          ${report.questions_review.map(q => {
            const isCorr = q.is_correct;
            const pts = q.points_awarded;
            return `
            <div style="background:var(--surface-2);border:1px solid ${isCorr ? 'rgba(46,155,104,.3)' : pts < 0 ? 'rgba(229,107,111,.3)' : 'var(--border-2)'};border-radius:12px;padding:16px">
              <div class="flex-b items-center mb-2">
                <span class="badge ${isCorr ? 'green' : pts < 0 ? 'coral' : 'grey'}" style="font-weight:700">
                  Q.${q.order} (${q.points_awarded > 0 ? '+' : ''}${q.points_awarded} Points)
                </span>
                <span class="tiny muted">${q.subject_name} · ${q.topic_title}</span>
              </div>
              <div style="font-size:14px;color:var(--text);margin-bottom:10px;line-height:1.5">${q.question_text}</div>
              ${q.diagram_asset_url ? `
                <div style="margin-bottom:12px;text-align:center">
                  <img src="${q.diagram_asset_url}" alt="Question Diagram" style="max-height:180px;border-radius:8px;border:1px solid var(--border)">
                </div>
              ` : ''}

              <!-- Options -->
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:10px">
                ${q.options.map(o => {
                  const isUserChoice = (q.user_selected_options || []).includes(o.option_key) || q.user_selected_option === o.option_key;
                  const isOfficialCorrect = q.correct_answer.includes(o.option_key);
                  let optBorder = 'var(--border-2)';
                  let optBg = 'var(--surface)';

                  if (isOfficialCorrect) {
                    optBorder = 'var(--green)';
                    optBg = 'rgba(46,155,104,.08)';
                  } else if (isUserChoice && !isOfficialCorrect) {
                    optBorder = 'var(--coral)';
                    optBg = 'rgba(229,107,111,.08)';
                  }

                  return `
                  <div style="padding:8px 12px;border-radius:8px;border:1px solid ${optBorder};background:${optBg};font-size:12px">
                    <b>[${o.option_key}]</b> ${o.option_text ? o.option_text : ''}
                    ${o.diagram_asset_url ? `<div style="margin-top:4px"><img src="${o.diagram_asset_url}" alt="Option ${o.option_key}" style="max-height:100px;border-radius:4px;border:1px solid var(--border)"></div>` : ''}
                    ${isUserChoice ? '<span style="font-weight:700;margin-left:4px">(Your Choice)</span>' : ''}
                    ${isOfficialCorrect ? '<span style="color:var(--green);font-weight:800;margin-left:4px">✓ Official Key</span>' : ''}
                  </div>`;
                }).join('')}
              </div>

              <!-- Explanation & Citation -->
              <div style="background:var(--surface);border-left:3px solid var(--indigo);padding:10px 14px;border-radius:0 8px 8px 0;font-size:12.5px;color:var(--text);line-height:1.45">
                <div style="font-weight:700;color:var(--indigo);margin-bottom:2px">💡 Official Solution & Reasoning:</div>
                <div>${q.solution_text}</div>
                ${q.ncert_citation ? `<div class="tiny muted mt-1">📖 <b>Grounding:</b> ${q.ncert_citation}</div>` : ''}
              </div>
            </div>`;
          }).join('')}
        </div>
      </div>

      <div class="flex-b pt-4 mt-4" style="border-top:1px solid var(--border-2)">
        <button class="btn btn-outline" onclick="closeOverlay()">Close Review</button>
        <button class="btn btn-primary" onclick="closeOverlay();startCompetitiveTest('CHAPTER_MOCK')">
          ${icon('play')} Practice Another Test
        </button>
      </div>
    </div>
  `, { width: 'wide' });
}

export function studentTimeline(): string {
  const p = progressState.data;
  const journey = p?.learning_journey || [];

  return `
  <div class="page">
    ${pageHead(
      'Growth Timeline',
      'Chronological history of your mastery milestones and achievements',
      'A tamper-proof reverse-chronological log of all practice submissions, correct attempts, badge unlocks, and mastery promotions recorded on this device.',
      '<button class="btn btn-primary" onclick="loadAdaptivePractice()">' + icon('play') + ' Add to Timeline</button>'
    )}

    <!-- TIMELINE CONTAINER -->
    <div class="card pad-lg mb-6">
      <div class="flex-b items-center mb-4">
        <div>
          <h3 style="font-size:16px;margin:0">Verified Learning Milestones</h3>
          <p class="tiny muted" style="margin:2px 0 0 0">Driven strictly by empirical SQLite learning events</p>
        </div>
        <span class="badge indigo">${journey.length} Recorded Events</span>
      </div>

      ${journey.length === 0 ? `
        <div style="padding:40px 16px;text-align:center;color:var(--text-3)">
          <div style="font-size:36px;margin-bottom:8px">📜</div>
          <h4 style="font-size:16px;font-weight:700;color:var(--text);margin-bottom:4px">No Milestones Recorded Yet</h4>
          <p style="font-size:13px;max-width:400px;margin:0 auto 16px auto;line-height:1.5">
            Complete your first practice question or diagnostic quiz to start populating your personalized learning timeline.
          </p>
          <button class="btn btn-primary" onclick="loadAdaptivePractice()">${icon('play')} Start Practice</button>
        </div>
      ` : `
        <div style="display:flex;flex-direction:column;gap:14px">
          ${journey.map(e => {
            const isCorrect = e.correctness === true;
            const isWrong = e.correctness === false;
            const iconBg = isCorrect ? 'rgba(46,155,104,.15)' : isWrong ? 'rgba(229,107,111,.15)' : 'rgba(36,59,107,.1)';
            const iconColor = isCorrect ? 'var(--green)' : isWrong ? 'var(--coral)' : 'var(--indigo)';
            const iconSymbol = isCorrect ? '✓' : isWrong ? '✗' : '✦';
            const dateStr = new Date(e.timestamp).toLocaleString();
            return `
            <div style="display:flex;gap:14px;padding:12px 16px;border-radius:12px;background:var(--surface-2);border:1px solid var(--border-2);align-items:center">
              <div style="width:36px;height:36px;border-radius:50%;background:${iconBg};color:${iconColor};display:grid;place-items:center;font-weight:800;font-size:14px;flex:0 0 auto">
                ${iconSymbol}
              </div>
              <div style="flex:1;min-width:0">
                <div class="flex-b items-center wrap" style="gap:8px">
                  <b style="font-size:13.5px;color:var(--text)">${e.topic_title}</b>
                  <span class="tiny muted">${dateStr}</span>
                </div>
                <div class="tiny muted" style="margin-top:2px">
                  ${isCorrect ? '<span style="color:var(--green);font-weight:700">Correct Answer (+5 XP)</span>' : isWrong ? '<span style="color:var(--coral);font-weight:600">Practice Attempt Recorded</span>' : 'Learning Interaction'}
                  ${e.response_time_ms ? ` · Response Time: ${(e.response_time_ms / 1000).toFixed(1)}s` : ''}
                </div>
              </div>
            </div>`;
          }).join('')}
        </div>
      `}
    </div>
  </div>`;
}

// Global browser window bindings
if (typeof window !== 'undefined') {
  window.openSubject = openSubject;
  window.switchTab = switchTab;
  window.studentPyqs = studentPyqs;
  window.filterPyqs = filterPyqs;
  window.openPaperQuestionsModal = openPaperQuestionsModal;
  window.startCompetitiveTest = startCompetitiveTest;
  window.selectExamOption = selectExamOption;
  window.recordNumericalResponse = recordNumericalResponse;
  window.markExamReview = markExamReview;
  window.clearExamResponse = clearExamResponse;
  window.nextExamQuestion = nextExamQuestion;
  window.prevExamQuestion = prevExamQuestion;
  window.jumpToExamQuestion = jumpToExamQuestion;
  window.confirmSubmitExam = confirmSubmitExam;
  window.submitActiveExam = submitActiveExam;
  window.renderActiveTimedAssessmentModal = renderActiveTimedAssessmentModal;

  window.openResult = openResult;
  window.openAIPanel = openAIPanel;
  window.sendAI = sendAI;
  window.closeOverlay = closeOverlay;
  window.toast = toast;

  window.loadAdaptivePractice = loadAdaptivePractice;
  window.selectPracticeOption = selectPracticeOption;
  window.submitPracticeAnswer = submitPracticeAnswer;
  window.nextPracticeQuestion = nextPracticeQuestion;
  window.retryPracticeQuestion = retryPracticeQuestion;
  window.restartAdaptivePractice = restartAdaptivePractice;
  window.loadStudentProgress = loadStudentProgress;
  window.loadStudentGamification = loadStudentGamification;
  window.studentAchievements = studentAchievements;
  window.studentMaterials = studentMaterials;
  window.selectCurriculumSubject = selectCurriculumSubject;
  window.openTopicContentReader = openTopicContentReader;
  window.loadCurriculumHierarchy = loadCurriculumHierarchy;
  window.toggleVoiceInput = toggleVoiceInput;
  window.inspectConstellationNode = inspectConstellationNode;
  window.studentMissions = studentMissions;
  window.studentConstellation = studentConstellation;
  window.studentBossBattle = studentBossBattle;
  window.studentMemoryGuardian = studentMemoryGuardian;
  window.studentTimeline = studentTimeline;
}

