// Student Unified Chapter & Combined-Chapter CBT Examination Workspace (Sprint 1 — Batch 3)

import {
  chapterExamService,
  CatalogStandardItem,
  CatalogSubjectItem,
  CatalogChapterItem,
  ExamAvailabilityResponse,
  ExamSessionResponse,
  ExamSessionSummary,
  ExamResultsResponse,
  ExamPublicQuestion,
} from '../../services/chapterExamService';
import { escapeHtml } from '../../utils/sanitize';
import { hydrateProtectedAssetImages } from '../../services/api';
import { bindCopilotWidgetEvents, renderCopilotWidget } from './CopilotDrawer';
import { resetMistakeAndHubCache } from './MistakeNotebook';
import { resetConceptMapCache } from './ConceptPerformanceMap';

const STORAGE_ACTIVE_EXAM_SESSION = 'edunavika_active_chapter_exam_session_id';

export type ExamWorkspacePhase = 'DASHBOARD' | 'ACTIVE_CBT' | 'RESULTS';
export type SaveSyncStatus = 'IDLE' | 'SAVING' | 'SAVED' | 'FAILED';

export interface ExamWorkspaceUIState {
  phase: ExamWorkspacePhase;
  loading: boolean;
  actionBusy: boolean;
  error: string | null;
  standards: CatalogStandardItem[];
  sessions: ExamSessionSummary[];
  selectedStandardId: string;
  selectedSubjectId: string;
  examMode: 'SINGLE_CHAPTER' | 'COMBINED_CHAPTERS' | 'FULL_SUBJECT';
  examCode: string;
  selectedChapterIds: string[];
  questionCount: number;
  durationMinutes: number;
  allowRepeat: boolean;
  availability: ExamAvailabilityResponse | null;
  availabilityLoading: boolean;
  activeSession: ExamSessionResponse | null;
  currentQuestionIdx: number;
  saveStatus: SaveSyncStatus;
  saveStatusText: string;
  lastSavedUtc: string | null;
  remainingSeconds: number;
  confirmSubmitOpen: boolean;
  instructionsOpen: boolean;
  instructionsAcknowledged: boolean;
  mobilePaletteOpen: boolean;
  lastFailedSaveStatus: 'ANSWERED' | 'MARKED_FOR_REVIEW' | 'ANSWERED_AND_MARKED' | 'UNANSWERED' | null;
  questionStartMs: number;
  results: ExamResultsResponse | null;
  reviewFilter: 'all' | 'incorrect' | 'unattempted';
}

export const examWorkspaceState: ExamWorkspaceUIState = {
  phase: 'DASHBOARD',
  loading: false,
  actionBusy: false,
  error: null,
  standards: [],
  sessions: [],
  selectedStandardId: '',
  selectedSubjectId: '',
  examMode: 'SINGLE_CHAPTER',
  examCode: 'NCERT_CHAPTER',
  selectedChapterIds: [],
  questionCount: 5,
  durationMinutes: 20,
  allowRepeat: false,
  availability: null,
  availabilityLoading: false,
  activeSession: null,
  currentQuestionIdx: 0,
  saveStatus: 'IDLE',
  saveStatusText: 'Not yet saved',
  lastSavedUtc: null,
  remainingSeconds: 0,
  confirmSubmitOpen: false,
  instructionsOpen: false,
  instructionsAcknowledged: false,
  mobilePaletteOpen: false,
  lastFailedSaveStatus: null,
  questionStartMs: Date.now(),
  results: null,
  reviewFilter: 'all',
};

let countdownInterval: ReturnType<typeof setInterval> | null = null;
let workspaceLoadedOnce = false;

function stopCountdown(): void {
  if (countdownInterval !== null) {
    clearInterval(countdownInterval);
    countdownInterval = null;
  }
}

function startCountdown(onTick: () => void): void {
  stopCountdown();
  countdownInterval = setInterval(() => {
    if (examWorkspaceState.phase !== 'ACTIVE_CBT' || !examWorkspaceState.activeSession) {
      stopCountdown();
      return;
    }
    const expiresMs = Date.parse(examWorkspaceState.activeSession.expires_at);
    const secs = Number.isFinite(expiresMs)
      ? Math.max(0, Math.floor((expiresMs - Date.now()) / 1000))
      : Math.max(0, examWorkspaceState.remainingSeconds - 1);
    examWorkspaceState.remainingSeconds = secs;
    const timerEl = document.getElementById('examCbtCountdown');
    if (timerEl) {
      timerEl.textContent = formatDuration(secs);
      if (secs <= 60) {
        timerEl.style.color = 'var(--danger, #dc2626)';
      }
    }
    if (secs === 0) {
      stopCountdown();
      onTick();
    }
  }, 1000);
}

export function formatDuration(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const hrs = Math.floor(s / 3600);
  const mins = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  const pad = (n: number) => String(n).padStart(2, '0');
  return hrs > 0 ? `${pad(hrs)}:${pad(mins)}:${pad(rem)}` : `${pad(mins)}:${pad(rem)}`;
}

function getStoredSessionId(): string | null {
  try {
    return typeof localStorage !== 'undefined' ? localStorage.getItem(STORAGE_ACTIVE_EXAM_SESSION) : null;
  } catch {
    return null;
  }
}

function setStoredSessionId(sessionId: string | null): void {
  try {
    if (typeof localStorage === 'undefined') return;
    if (sessionId) {
      localStorage.setItem(STORAGE_ACTIVE_EXAM_SESSION, sessionId);
    } else {
      localStorage.removeItem(STORAGE_ACTIVE_EXAM_SESSION);
    }
  } catch {
    // ignore storage quota errors
  }
}

function getSelectedStandard(): CatalogStandardItem | undefined {
  return (
    examWorkspaceState.standards.find((s) => s.standard_id === examWorkspaceState.selectedStandardId) ||
    examWorkspaceState.standards[0]
  );
}

function getSelectedSubject(): CatalogSubjectItem | undefined {
  const std = getSelectedStandard();
  if (!std) return undefined;
  return (
    std.subjects.find((sub) => sub.subject_id === examWorkspaceState.selectedSubjectId) ||
    std.subjects[0]
  );
}

function syncDefaultSelections(): void {
  const std = getSelectedStandard();
  if (std) {
    examWorkspaceState.selectedStandardId = std.standard_id;
    const sub =
      std.subjects.find((s) => s.subject_id === examWorkspaceState.selectedSubjectId) || std.subjects[0];
    if (sub) {
      examWorkspaceState.selectedSubjectId = sub.subject_id;
      const validIds = new Set(sub.chapters.map((c) => c.chapter_id));
      examWorkspaceState.selectedChapterIds = examWorkspaceState.selectedChapterIds.filter((id) =>
        validIds.has(id)
      );
      if (examWorkspaceState.selectedChapterIds.length === 0 && sub.chapters.length > 0) {
        const withQs = sub.chapters.find((c) => c.approved_question_count > 0) || sub.chapters[0];
        examWorkspaceState.selectedChapterIds = [withQs.chapter_id];
      }
    }
  }
}

async function refreshAvailability(): Promise<void> {
  if (examWorkspaceState.selectedChapterIds.length === 0) {
    examWorkspaceState.availability = null;
    return;
  }
  examWorkspaceState.availabilityLoading = true;
  try {
    examWorkspaceState.availability = await chapterExamService.checkAvailability(
      examWorkspaceState.selectedChapterIds
    );
  } catch (err: any) {
    examWorkspaceState.availability = null;
    examWorkspaceState.error = err?.message || 'Unable to verify question capacity.';
  } finally {
    examWorkspaceState.availabilityLoading = false;
  }
}

export async function loadExamWorkspace(force = false): Promise<void> {
  if (examWorkspaceState.loading) return;
  if (workspaceLoadedOnce && !force && examWorkspaceState.standards.length > 0) return;

  examWorkspaceState.loading = true;
  examWorkspaceState.error = null;
  try {
    const [catalog, sessions] = await Promise.all([
      chapterExamService.getCurriculumCatalog(),
      chapterExamService.listSessions(),
    ]);
    examWorkspaceState.standards = catalog.standards || [];
    examWorkspaceState.sessions = sessions || [];
    workspaceLoadedOnce = true;

    // Prefer Standard 11 or 12 if available, else first standard
    if (!examWorkspaceState.selectedStandardId && examWorkspaceState.standards.length > 0) {
      const preferred =
        examWorkspaceState.standards.find((s) => s.grade_number >= 11) || examWorkspaceState.standards[0];
      examWorkspaceState.selectedStandardId = preferred.standard_id;
    }
    syncDefaultSelections();
    await refreshAvailability();

    // Reload recovery for active CBT session
    const storedId = getStoredSessionId();
    if (storedId && examWorkspaceState.phase === 'DASHBOARD') {
      try {
        const sess = await chapterExamService.getSession(storedId);
        if (sess.status === 'IN_PROGRESS' && sess.time_remaining_seconds > 0) {
          examWorkspaceState.activeSession = sess;
          examWorkspaceState.remainingSeconds = sess.time_remaining_seconds;
          examWorkspaceState.currentQuestionIdx = 0;
          examWorkspaceState.questionStartMs = Date.now();
          examWorkspaceState.phase = 'ACTIVE_CBT';
          examWorkspaceState.saveStatus = 'SAVED';
          examWorkspaceState.saveStatusText = 'Session recovered from server';
        } else {
          setStoredSessionId(null);
        }
      } catch {
        setStoredSessionId(null);
      }
    }
  } catch (err: any) {
    examWorkspaceState.error = err?.message || 'Failed to load examination workspace.';
  } finally {
    examWorkspaceState.loading = false;
  }
}

function renderPaletteStatusClass(status: string): string {
  switch (status) {
    case 'ANSWERED':
      return 'background:#16a34a;color:#fff;border-color:#15803d';
    case 'MARKED_FOR_REVIEW':
      return 'background:#7c3aed;color:#fff;border-color:#6d28d9';
    case 'ANSWERED_AND_MARKED':
      return 'background:#2563eb;color:#fff;border-color:#1d4ed8';
    default:
      return 'background:var(--surface-2,#f1f5f9);color:var(--text,#0f172a);border-color:var(--border-2,#cbd5e1)';
  }
}

function renderEvidenceBadge(status: string): string {
  if (status === 'NEEDS_PRACTICE') {
    return '<span class="badge amber" style="background:#fef3c7;color:#92400e">Needs Practice</span>';
  }
  if (status === 'ADEQUATE_OBSERVED_PERFORMANCE') {
    return '<span class="badge green" style="background:#dcfce7;color:#166534">Adequate Observed</span>';
  }
  return '<span class="badge grey" style="background:#f1f5f9;color:#475569">Insufficient Evidence (&lt;2 items)</span>';
}

function renderActiveCbtView(): string {
  const sess = examWorkspaceState.activeSession;
  if (!sess) return '';
  const questions = sess.questions || [];
  const idx = Math.min(Math.max(0, examWorkspaceState.currentQuestionIdx), Math.max(0, questions.length - 1));
  const q: ExamPublicQuestion | undefined = questions[idx];

  const answeredCount = questions.filter(
    (item) =>
      item.saved_response.status === 'ANSWERED' || item.saved_response.status === 'ANSWERED_AND_MARKED'
  ).length;
  const markedCount = questions.filter(
    (item) =>
      item.saved_response.status === 'MARKED_FOR_REVIEW' ||
      item.saved_response.status === 'ANSWERED_AND_MARKED'
  ).length;
  const unansweredCount = Math.max(0, questions.length - answeredCount);
  const timerUrgencyClass =
    examWorkspaceState.remainingSeconds <= 60
      ? 'exam-timer-critical'
      : examWorkspaceState.remainingSeconds <= 300
      ? 'exam-timer-warn'
      : '';

  const saveBadgeStyle =
    examWorkspaceState.saveStatus === 'SAVED'
      ? 'color:#15803d;background:#dcfce7'
      : examWorkspaceState.saveStatus === 'FAILED'
      ? 'color:#b91c1c;background:#fee2e2'
      : examWorkspaceState.saveStatus === 'SAVING'
      ? 'color:#92400e;background:#fef3c7'
      : 'color:#475569;background:#f1f5f9';

  return `
  <div class="page" id="examCbtContainer">
    <div class="card pad mb-4 exam-cbt-topbar">
      <div>
        <div style="font-size:12px;font-weight:700;color:var(--text-3);text-transform:uppercase">${escapeHtml(
          sess.exam_code.replace(/_/g, ' ')
        )} · ${escapeHtml(sess.mode.replace(/_/g, ' '))}</div>
        <h2 class="h3" style="margin:2px 0">Question ${idx + 1} of ${questions.length}</h2>
      </div>
      <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
        <span id="examSaveIndicator" data-save-status="${escapeHtml(
          examWorkspaceState.saveStatus
        )}" style="padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700;${saveBadgeStyle}">
          ${escapeHtml(examWorkspaceState.saveStatusText)}
        </span>
        ${
          examWorkspaceState.saveStatus === 'FAILED'
            ? `<button type="button" class="btn btn-xs btn-outline" id="btnRetrySave">Retry Save</button>`
            : ''
        }
        <div style="text-align:right">
          <div style="font-size:11px;color:var(--text-3);font-weight:600">Time Remaining</div>
          <div id="examCbtCountdown" class="exam-cbt-timer ${timerUrgencyClass}">${formatDuration(
            examWorkspaceState.remainingSeconds
          )}</div>
        </div>
        <button class="btn btn-primary" id="btnOpenSubmitConfirm" ${
          examWorkspaceState.actionBusy ? 'disabled' : ''
        }>Submit Exam</button>
      </div>
    </div>

    ${
      examWorkspaceState.remainingSeconds <= 0
        ? `<div class="card pad mb-4" role="status" style="border-left:4px solid #b45309;color:#92400e;background:#fffbeb">
            Time expired — submitting your saved answers...
          </div>`
        : ''
    }

    ${
      examWorkspaceState.error
        ? `<div class="card pad mb-4" role="alert" style="border-left:4px solid #dc2626;color:#991b1b;background:#fef2f2">${escapeHtml(
            examWorkspaceState.error
          )}</div>`
        : ''
    }

    ${
      examWorkspaceState.confirmSubmitOpen
        ? `
    <div class="card pad mb-4" id="examSubmitConfirmBox" style="border:2px solid var(--primary,#4f46e5);background:var(--surface)">
      <div class="h4 mb-2">Confirm Examination Submission</div>
      <p style="font-size:13px;color:var(--text-2);margin-bottom:12px">
        Answered: <strong>${answeredCount}</strong> / ${questions.length} ·
        Unanswered: <strong>${unansweredCount}</strong> ·
        Marked for Review: <strong>${markedCount}</strong>.
        Once submitted, answers cannot be modified.
      </p>
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn btn-primary" id="btnConfirmFinalSubmit" ${
          examWorkspaceState.actionBusy ? 'disabled' : ''
        }>${examWorkspaceState.actionBusy ? 'Submitting...' : 'Confirm & Submit'}</button>
        <button class="btn btn-outline" id="btnCancelSubmitConfirm" ${
          examWorkspaceState.actionBusy ? 'disabled' : ''
        }>Continue Exam</button>
      </div>
    </div>`
        : ''
    }

    <div class="exam-cbt-grid">
      <div class="card pad-lg">
        ${
          q
            ? `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;gap:8px;flex-wrap:wrap">
            <span class="badge indigo">${escapeHtml(q.chapter_title || 'Chapter')}</span>
            <span class="tiny" style="color:var(--text-3)">${escapeHtml(q.question_type)}</span>
          </div>
          <div class="exam-question-stem" style="font-size:15.5px;line-height:1.6;font-weight:500;margin-bottom:18px">
            ${escapeHtml(q.question_text)}
            ${
              q.diagram_asset_url
                ? `<div class="exam-diagram-wrap" style="margin-top:12px">
                    <img data-protected-src="${escapeHtml(q.diagram_asset_url)}" alt="Diagram for question ${
                      idx + 1
                    }" class="exam-diagram-img" data-zoomable-diagram="true" style="display:none;max-width:100%;max-height:320px;border-radius:8px;border:1px solid var(--border-2);cursor:zoom-in;background:#fff;padding:4px" />
                    <div class="tiny" style="color:var(--text-3);margin-top:4px">Click diagram to enlarge</div>
                  </div>`
                : ''
            }
          </div>
          ${
            q.question_type === 'NUMERICAL'
              ? `
            <div class="mb-4">
              <label class="tiny" for="examNumericalInput" style="display:block;margin-bottom:6px;font-weight:600">Numerical Answer</label>
              <input id="examNumericalInput" type="number" step="any" class="inp" style="max-width:240px"
                value="${
                  q.saved_response.numerical_value !== null && q.saved_response.numerical_value !== undefined
                    ? escapeHtml(String(q.saved_response.numerical_value))
                    : ''
                }" placeholder="Enter numerical value" />
            </div>`
              : `
            <div class="exam-options-list" style="display:flex;flex-direction:column;gap:10px;margin-bottom:20px">
              ${q.options
                .map((opt) => {
                  const optKey = opt.option_key ?? opt.key ?? '';
                  const optText = opt.option_text ?? opt.text ?? '';
                  const checked = q.saved_response.selected_options.includes(optKey);
                  const inputType = q.question_type === 'MCQ_MULTIPLE' ? 'checkbox' : 'radio';
                  return `
                  <label class="exam-option-row" style="display:flex;align-items:flex-start;gap:10px;padding:12px 14px;border:1.5px solid ${
                    checked ? 'var(--primary,#4f46e5)' : 'var(--border-2,#e2e8f0)'
                  };border-radius:10px;cursor:pointer;background:${checked ? 'rgba(79,70,229,0.06)' : 'var(--surface)'}">
                    <input type="${inputType}" name="exam_q_${escapeHtml(q.question_id)}" value="${escapeHtml(
                    optKey
                  )}" data-exam-option="true" ${checked ? 'checked' : ''} style="margin-top:3px" />
                    <div>
                      <strong style="margin-right:6px">${escapeHtml(optKey)}.</strong>
                      <span>${escapeHtml(optText)}</span>
                      ${
                        opt.diagram_asset_url
                          ? `<div style="margin-top:6px"><img data-protected-src="${escapeHtml(
                              opt.diagram_asset_url
                            )}" alt="Option ${escapeHtml(optKey)} diagram" data-zoomable-diagram="true" style="display:none;max-width:220px;max-height:140px;border-radius:6px;border:1px solid var(--border-2);cursor:zoom-in;background:#fff;padding:2px" /></div>`
                          : ''
                      }
                    </div>
                  </label>`;
                })
                .join('')}
            </div>`
          }
          <div class="exam-cbt-actions">
            <div class="exam-cbt-actions-left">
              <button class="btn btn-outline" id="btnExamPrev" ${idx === 0 ? 'disabled' : ''}>Previous</button>
              <button class="btn btn-outline" id="btnExamClear">Clear Response</button>
              <button class="btn btn-outline" id="btnExamMarkReview">Mark for Review &amp; Next</button>
            </div>
            <button class="btn btn-primary" id="btnExamSaveNext" ${
              examWorkspaceState.actionBusy ? 'disabled' : ''
            }>${idx + 1 < questions.length ? 'Save & Next' : 'Save Answer'}</button>
          </div>`
            : `<p>No questions found in this session.</p>`
        }
      </div>

      <div class="card pad exam-palette-card ${examWorkspaceState.mobilePaletteOpen ? '' : 'is-collapsed'}">
        <button type="button" class="btn btn-sm btn-outline exam-mobile-palette-toggle" id="btnToggleMobilePalette" aria-expanded="${
          examWorkspaceState.mobilePaletteOpen ? 'true' : 'false'
        }">
          <span>Question Palette (${answeredCount}/${questions.length} answered)</span>
          <span>${examWorkspaceState.mobilePaletteOpen ? 'Hide' : 'Show'}</span>
        </button>
        <div class="exam-palette-body">
          <div class="h4 mb-3">Question Palette</div>
        ${(() => {
          const seenSubj = new Map<string, number>();
          questions.forEach((it, qIdx) => {
            const sName = String((it as any).subject_name || '').trim();
            if (sName && !seenSubj.has(sName)) seenSubj.set(sName, qIdx);
          });
          if (seenSubj.size <= 1) return '';
          return `<div class="flex gap-1 mb-3" style="flex-wrap:wrap" aria-label="Subject section navigation">
            ${Array.from(seenSubj.entries())
              .map(
                ([sName, firstIdx]) =>
                  `<button type="button" class="btn btn-xs btn-outline" data-palette-idx="${firstIdx}">${escapeHtml(sName)}</button>`
              )
              .join('')}
          </div>`;
        })()}
        <div style="display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin-bottom:14px">
          ${questions
            .map((item, qIdx) => {
              const activeBorder = qIdx === idx ? 'outline:2px solid #0f172a;outline-offset:1px;' : '';
              return `<button type="button" class="btn btn-xs" data-palette-idx="${qIdx}" style="height:34px;border-radius:8px;font-weight:700;border:1px solid;${renderPaletteStatusClass(
                item.saved_response.status
              )};${activeBorder}">${qIdx + 1}</button>`;
            })
            .join('')}
        </div>
        <div style="font-size:11.5px;color:var(--text-3);display:grid;grid-template-columns:1fr 1fr;gap:6px">
          <span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:#16a34a;margin-right:4px"></span>Answered</span>
          <span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:#f1f5f9;border:1px solid #cbd5e1;margin-right:4px"></span>Unanswered</span>
          <span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:#7c3aed;margin-right:4px"></span>Marked</span>
          <span><span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:#2563eb;margin-right:4px"></span>Answered &amp; Marked</span>
        </div>
        </div>
      </div>
    </div>
  </div>`;
}

function renderResultsView(): string {
  const res = examWorkspaceState.results;
  if (!res) return '';
  const pct = res.accuracy !== null ? `${Math.round(res.accuracy * 100)}%` : 'N/A';
  const maxScore = Number(res.max_possible_score ?? 0);
  const totalScore = Number(res.total_score ?? 0);
  const scorePctText = maxScore > 0 ? `${Math.round((totalScore / maxScore) * 100)}%` : 'N/A';
  const submissionStatusLabel = res.status === 'EXPIRED' ? 'Auto-Submitted (Time Expired)' : 'Confirmed Submission';
  const filteredReview = (res.question_review || []).filter((item) => {
    const attempted = (item.selected_options && item.selected_options.length > 0) || item.numerical_value !== null;
    if (examWorkspaceState.reviewFilter === 'incorrect') return attempted && !item.is_correct;
    if (examWorkspaceState.reviewFilter === 'unattempted') return !attempted;
    return true;
  });

  return `
  <div class="page" id="examResultsContainer">
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:18px">
      <div>
        <div class="tiny" style="color:var(--text-3);font-weight:700">${escapeHtml(res.exam_code.replace(/_/g, ' '))} · ${escapeHtml(
    res.mode.replace(/_/g, ' ')
  )} · <span class="badge ${res.status === 'EXPIRED' ? 'amber' : 'green'}">${submissionStatusLabel}</span></div>
        <h1 class="h2" style="margin:4px 0 0 0">Examination Results</h1>
      </div>
      <button class="btn btn-primary" id="btnBackToExamDashboard">Back to Exam Builder</button>
    </div>

    <div class="prog-overview-grid mb-5">
      <div class="card pad"><div class="tiny">Authoritative Score</div><div class="h2" style="${
        totalScore < 0 ? 'color:var(--coral,#dc2626)' : ''
      }">${totalScore} / ${maxScore}</div><div class="tiny muted">Percentage of Max Marks: ${scorePctText}</div></div>
      <div class="card pad"><div class="tiny">Accuracy (Attempted)</div><div class="h2">${pct}</div><div class="tiny muted">Excludes skipped questions</div></div>
      <div class="card pad"><div class="tiny">Correct / Incorrect / Skipped</div><div class="h3">${res.correct_count} / ${
    res.incorrect_count
  } / ${res.unattempted_count}</div></div>
      <div class="card pad"><div class="tiny">Time Consumed</div><div class="h2">${formatDuration(
        res.time_consumed_seconds
      )}</div></div>
    </div>

    ${(() => {
      const negLoss = res.question_review.reduce((acc, it) => {
        const pts = Number((it as any).points_awarded ?? (it as any).marks_awarded ?? 0);
        return acc + (pts < 0 ? Math.abs(pts) : 0);
      }, 0);
      const attemptedCnt = res.correct_count + res.incorrect_count;
      const avgSec = attemptedCnt > 0 ? Math.round(res.time_consumed_seconds / attemptedCnt) : 0;
      return `<div class="grid g-2 mb-5" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px">
        <div class="card pad"><div class="tiny">Negative Marking Impact</div><div class="h3" style="color:var(--coral,#dc2626)">-${negLoss.toFixed(1)} marks</div></div>
        <div class="card pad"><div class="tiny">Avg. Time / Attempted Question</div><div class="h3">${formatDuration(avgSec)}</div></div>
      </div>`;
    })()}

    <div class="card pad mb-5" style="background:var(--surface-2,#f8fafc);font-size:12.5px;color:var(--text-2)">
      ${escapeHtml(res.analytics_note)}
    </div>

    <div class="grid g-2 mb-5" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px">
      <div class="card pad">
        <h3 class="h4 mb-3">Chapter Performance</h3>
        ${(res.chapter_performance || [])
          .map(
            (ch) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border-2);gap:8px">
            <div>
              <div style="font-weight:600;font-size:13.5px">${escapeHtml(ch.chapter_title)}</div>
              <div class="tiny">${ch.correct}/${ch.attempted} correct</div>
            </div>
            ${renderEvidenceBadge(ch.evidence_status)}
          </div>`
          )
          .join('')}
      </div>

      <div class="card pad">
        <h3 class="h4 mb-3">Concept Performance</h3>
        ${
          (res.concept_performance || []).length === 0
            ? `<div class="tiny">No mapped concept breakdown for this session.</div>`
            : (res.concept_performance || [])
                .map(
                  (cp) => `
              <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border-2);gap:8px">
                <div>
                  <div style="font-weight:600;font-size:13.5px">${escapeHtml(cp.concept_title)}</div>
                  <div class="tiny">${cp.correct}/${cp.attempted} correct</div>
                </div>
                ${renderEvidenceBadge(cp.evidence_status)}
              </div>`
                )
                .join('')
        }
      </div>
    </div>

    ${
      res.recommendations && res.recommendations.length > 0
        ? `<div class="card pad mb-5"><h3 class="h4 mb-2">Recommended Next Steps</h3><ul style="margin:0;padding-left:18px">${res.recommendations
            .map((r) => `<li style="font-size:13.5px;margin-bottom:4px">${escapeHtml(r)}</li>`)
            .join('')}</ul></div>`
        : ''
    }

    <div class="card pad">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px">
        <h3 class="h4" style="margin:0">Question &amp; Mistake Review</h3>
        <div style="display:flex;gap:6px">
          <button class="btn btn-xs ${examWorkspaceState.reviewFilter === 'all' ? 'btn-primary' : 'btn-outline'}" data-review-filter="all">All (${
    res.question_review.length
  })</button>
          <button class="btn btn-xs ${
            examWorkspaceState.reviewFilter === 'incorrect' ? 'btn-primary' : 'btn-outline'
          }" data-review-filter="incorrect">Incorrect (${res.incorrect_count})</button>
          <button class="btn btn-xs ${
            examWorkspaceState.reviewFilter === 'unattempted' ? 'btn-primary' : 'btn-outline'
          }" data-review-filter="unattempted">Skipped (${res.unattempted_count})</button>
        </div>
      </div>

      ${
        filteredReview.length === 0
          ? `<p class="tiny">No questions match this filter.</p>`
          : filteredReview
              .map((item) => {
                const yours =
                  item.numerical_value !== null && item.numerical_value !== undefined
                    ? String(item.numerical_value)
                    : item.selected_options.length > 0
                    ? item.selected_options.join(', ')
                    : 'Skipped';
                return `
              <div style="padding:14px;border:1px solid var(--border-2);border-radius:10px;margin-bottom:12px">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:8px">
                  <span style="font-weight:700;font-size:13px">Q${item.order} · ${escapeHtml(
                  item.chapter_title || ''
                )}</span>
                  <span class="badge ${item.is_correct ? 'green' : 'amber'}">${
                  item.is_correct ? 'Correct' : 'Review'
                } (${item.points_awarded >= 0 ? '+' : ''}${item.points_awarded})</span>
                </div>
                <div style="font-size:14px;margin-bottom:8px">${escapeHtml(item.question_text)}</div>
                <div style="font-size:12.5px;color:var(--text-2);margin-bottom:6px">
                  Your Answer: <strong>${escapeHtml(yours)}</strong> · Correct Answer: <strong>${escapeHtml(
                  item.correct_answer || 'N/A'
                )}</strong>
                </div>
                ${
                  item.solution
                    ? `<div style="font-size:12.5px;background:var(--surface-2,#f8fafc);padding:8px 10px;border-radius:8px;margin-top:6px"><strong>Explanation:</strong> ${escapeHtml(
                        item.solution
                      )}</div>`
                    : ''
                }
                ${
                  item.ncert_citation
                    ? `<div class="tiny" style="margin-top:4px;color:var(--text-3)">Source: ${escapeHtml(
                        item.ncert_citation
                      )}</div>`
                    : ''
                }
              </div>`;
              })
              .join('')
      }
    </div>
    ${renderCopilotWidget({
      title: 'Post-Exam Review Copilot',
      sessionId: res.session_id,
      suggestions: [
        'Explain the concepts I missed in this exam',
        'What should I practice next?',
      ],
    })}
  </div>`;
}

export function renderStudentExamWorkspace(): string {
  if (examWorkspaceState.loading && examWorkspaceState.standards.length === 0) {
    return `<div class="page"><div class="card pad-lg">Loading curriculum catalog and examination workspace...</div></div>`;
  }
  if (examWorkspaceState.phase === 'ACTIVE_CBT' && examWorkspaceState.activeSession) {
    return renderActiveCbtView();
  }
  if (examWorkspaceState.phase === 'RESULTS' && examWorkspaceState.results) {
    return renderResultsView();
  }

  const std = getSelectedStandard();
  const sub = getSelectedSubject();
  const chapters: CatalogChapterItem[] = sub ? sub.chapters : [];
  const avail = examWorkspaceState.availability;

  return `
  <div class="page" id="examDashboardContainer">
    <div class="page-head mb-5">
      <div class="tiny" style="color:var(--text-3);font-weight:700">Timed Practice &amp; Exams</div>
      <h1 class="h2" style="margin:2px 0">Examinations</h1>
      <p style="font-size:13.5px;color:var(--text-2);margin:0">
        Choose your class, subject, and chapters to start a timed test.
      </p>
    </div>

    ${
      examWorkspaceState.error
        ? `<div class="card pad mb-4" style="border-left:4px solid #dc2626;color:#991b1b;background:#fef2f2">${escapeHtml(
            examWorkspaceState.error
          )}</div>`
        : ''
    }

    <div class="exam-dashboard-grid">
      <div class="card pad-lg">
        <h3 class="h4 mb-4">1. Configure Examination Scope</h3>

        <div class="exam-scope-fields mb-4">
          <div>
            <label class="tiny" for="examSelectStandard" style="display:block;font-weight:700;margin-bottom:4px">Standard</label>
            <select id="examSelectStandard" class="inp">
              ${examWorkspaceState.standards
                .map(
                  (s) =>
                    `<option value="${escapeHtml(s.standard_id)}" ${
                      std && std.standard_id === s.standard_id ? 'selected' : ''
                    }>${escapeHtml(s.name)} (Class ${s.grade_number})</option>`
                )
                .join('')}
            </select>
          </div>
          <div>
            <label class="tiny" for="examSelectSubject" style="display:block;font-weight:700;margin-bottom:4px">Subject</label>
            <select id="examSelectSubject" class="inp">
              ${(std?.subjects || [])
                .map(
                  (s) =>
                    `<option value="${escapeHtml(s.subject_id)}" ${
                      sub && sub.subject_id === s.subject_id ? 'selected' : ''
                    }>${escapeHtml(s.name)} (${s.approved_question_count} Qs)</option>`
                )
                .join('')}
            </select>
          </div>
          <div>
            <label class="tiny" for="examSelectMode" style="display:block;font-weight:700;margin-bottom:4px">Test Mode</label>
            <select id="examSelectMode" class="inp">
              <option value="SINGLE_CHAPTER" ${examWorkspaceState.examMode === 'SINGLE_CHAPTER' ? 'selected' : ''}>Single Chapter</option>
              <option value="COMBINED_CHAPTERS" ${examWorkspaceState.examMode === 'COMBINED_CHAPTERS' ? 'selected' : ''}>Combined Chapters</option>
              <option value="FULL_SUBJECT" ${examWorkspaceState.examMode === 'FULL_SUBJECT' ? 'selected' : ''}>Full Subject</option>
            </select>
          </div>
        </div>

        <div class="mb-4">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
            <span class="tiny" style="font-weight:700">Select Chapters (${examWorkspaceState.selectedChapterIds.length} selected)</span>
            ${
              examWorkspaceState.examMode !== 'SINGLE_CHAPTER'
                ? `<button type="button" class="btn btn-xs btn-outline" id="btnExamSelectAllChapters">Select All</button>`
                : ''
            }
          </div>
          <div style="max-height:260px;overflow-y:auto;border:1px solid var(--border-2);border-radius:10px;padding:8px;display:flex;flex-direction:column;gap:6px">
            ${
              chapters.length === 0
                ? `<div class="tiny" style="padding:12px">No chapters available in this subject.</div>`
                : chapters
                    .map((ch) => {
                      const checked = examWorkspaceState.selectedChapterIds.includes(ch.chapter_id);
                      const type = examWorkspaceState.examMode === 'SINGLE_CHAPTER' ? 'radio' : 'checkbox';
                      const flags = ch.readiness_flags || [];
                      const canStudy = flags.includes('LEARNING_AVAILABLE') || ch.validated_learning_content_count > 0;
                      const canPractice = flags.includes('PRACTICE_AVAILABLE') || ch.approved_question_count > 0;
                      const canAssess = flags.includes('ASSESSMENT_AVAILABLE') || (ch.formal_assessment_eligible_count || 0) > 0;
                      const reviewReq = flags.includes('REVIEW_REQUIRED');
                      return `
                      <label style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;border-radius:8px;cursor:pointer;gap:8px;flex-wrap:wrap;background:${
                        checked ? 'rgba(79,70,229,0.06)' : 'transparent'
                      }">
                        <span style="display:flex;align-items:center;gap:8px;font-size:13.5px">
                          <input type="${type}" name="exam_chapter_pick" value="${escapeHtml(
                        ch.chapter_id
                      )}" data-exam-chapter-pick="true" ${checked ? 'checked' : ''} />
                          <span>Ch. ${ch.chapter_number}: ${escapeHtml(ch.title)}</span>
                        </span>
                        <span style="display:flex;gap:4px;flex-wrap:wrap;align-items:center">
                          <span class="badge ${canStudy ? 'green' : 'grey'}" style="font-size:10.5px">${
                            canStudy ? 'Study Ready' : 'Study Pending'
                          }</span>
                          <span class="badge ${canPractice ? 'indigo' : 'grey'}" style="font-size:10.5px">${
                            canPractice ? `Practice (${ch.approved_question_count})` : 'No Practice Qs'
                          }</span>
                          <span class="badge ${canAssess ? 'green' : reviewReq ? 'amber' : 'grey'}" style="font-size:10.5px">${
                            canAssess ? 'Assessment Ready' : reviewReq ? 'Review Required' : 'Structure Only'
                          }</span>
                        </span>
                      </label>`;
                    })
                    .join('')
            }
          </div>
        </div>

        <div class="exam-meta-fields mb-4">
          <div>
            <label class="tiny" for="examInputCount" style="display:block;font-weight:700;margin-bottom:4px">Questions</label>
            <input id="examInputCount" type="number" min="1" max="100" class="inp" value="${
              examWorkspaceState.questionCount
            }" />
          </div>
          <div>
            <label class="tiny" for="examInputDuration" style="display:block;font-weight:700;margin-bottom:4px">Duration (min)</label>
            <input id="examInputDuration" type="number" min="1" max="240" class="inp" value="${
              examWorkspaceState.durationMinutes
            }" />
          </div>
          <div>
            <label class="tiny" for="examSelectPattern" style="display:block;font-weight:700;margin-bottom:4px">Scoring Pattern</label>
            <select id="examSelectPattern" class="inp">
              <option value="NCERT_CHAPTER" ${examWorkspaceState.examCode === 'NCERT_CHAPTER' ? 'selected' : ''}>NCERT Chapter (+4/-1)</option>
              <option value="JEE_MAIN" ${examWorkspaceState.examCode === 'JEE_MAIN' ? 'selected' : ''}>JEE Main (+4/-1)</option>
              <option value="NEET_UG" ${examWorkspaceState.examCode === 'NEET_UG' ? 'selected' : ''}>NEET UG (+4/-1)</option>
              <option value="JEE_ADVANCED" ${examWorkspaceState.examCode === 'JEE_ADVANCED' ? 'selected' : ''}>JEE Advanced (+3/-1)</option>
            </select>
          </div>
        </div>

        <div class="card pad mb-4" style="background:var(--surface-2,#f8fafc);font-size:13px">
          ${
            examWorkspaceState.availabilityLoading
              ? `<span>Checking eligible unseen question capacity...</span>`
              : avail
              ? (() => {
                  const totalEligible = avail.eligible_total ?? avail.total_eligible_questions ?? 0;
                  const unseenAvail = avail.unseen_available ?? avail.unseen_questions ?? 0;
                  const prevAttempted =
                    avail.previously_attempted_questions ?? Math.max(0, totalEligible - unseenAvail);
                  return `<div>
                  Eligible Approved Questions: <strong>${totalEligible}</strong> ·
                  Fresh Unseen Questions: <strong>${unseenAvail}</strong> ·
                  Previously Attempted: <strong>${prevAttempted}</strong>
                  ${
                    unseenAvail < examWorkspaceState.questionCount && !examWorkspaceState.allowRepeat
                      ? `<div style="color:#b45309;margin-top:6px">Not enough unseen questions (${unseenAvail} available vs ${examWorkspaceState.questionCount} requested). Reduce question count or opt into repeat practice below.</div>`
                      : ''
                  }
                </div>`;
                })()
              : `<span>Select at least one chapter to check question capacity.</span>`
          }
          <label style="display:flex;align-items:center;gap:8px;margin-top:8px;font-size:12.5px;cursor:pointer">
            <input type="checkbox" id="examAllowRepeat" ${examWorkspaceState.allowRepeat ? 'checked' : ''} />
            <span>Allow controlled repeat questions if fresh unseen questions are exhausted</span>
          </label>
        </div>

        <button class="btn btn-primary" id="btnStartChapterExam" ${
          examWorkspaceState.actionBusy || examWorkspaceState.selectedChapterIds.length === 0 ? 'disabled' : ''
        }>${examWorkspaceState.actionBusy ? 'Starting Exam...' : 'Continue to Instructions'}</button>

        ${
          examWorkspaceState.instructionsOpen
            ? `
        <div class="card pad mt-4 exam-instructions-box" id="examInstructionsBox">
          <h4 class="h4 mb-2">Examination Instructions</h4>
          <p class="tiny mb-2" style="color:var(--text-2)">
            <strong>${examWorkspaceState.questionCount} Questions</strong> ·
            <strong>${examWorkspaceState.durationMinutes} Minutes</strong> ·
            Scoring: <strong>${escapeHtml(examWorkspaceState.examCode.replace(/_/g, ' '))}</strong>
          </p>
          <ul class="tiny" style="margin:0 0 12px 18px;color:var(--text-2);line-height:1.5">
            <li>The countdown timer runs on the server and automatically submits when time expires.</li>
            <li>Answers are saved when you click <strong>Save &amp; Next</strong>, <strong>Mark for Review</strong>, or <strong>Clear Response</strong>.</li>
            <li>Answers and explanations unlock only after you submit the test.</li>
          </ul>
          <label style="display:flex;align-items:center;gap:8px;font-size:13px;margin-bottom:12px;cursor:pointer">
            <input type="checkbox" id="examInstructionsAck" ${examWorkspaceState.instructionsAcknowledged ? 'checked' : ''} />
            <span>I have read the instructions and am ready to begin.</span>
          </label>
          <div style="display:flex;gap:10px;flex-wrap:wrap">
            <button type="button" class="btn btn-primary" id="btnConfirmStartExam" ${
              !examWorkspaceState.instructionsAcknowledged || examWorkspaceState.actionBusy ? 'disabled' : ''
            }>${examWorkspaceState.actionBusy ? 'Starting Exam...' : 'Begin Timed Test'}</button>
            <button type="button" class="btn btn-outline" id="btnCancelInstructions" ${
              examWorkspaceState.actionBusy ? 'disabled' : ''
            }>Cancel</button>
          </div>
        </div>`
            : ''
        }
      </div>

      <div class="card pad">
        <h3 class="h4 mb-3">Recent Exam Sessions</h3>
        ${
          examWorkspaceState.sessions.length === 0
            ? `<div class="tiny">No examination sessions yet.</div>`
            : examWorkspaceState.sessions
                .map(
                  (s) => `
              <div style="padding:10px 0;border-bottom:1px solid var(--border-2);display:flex;justify-content:space-between;align-items:center;gap:8px">
                <div>
                  <div style="font-size:13px;font-weight:700">${escapeHtml(s.exam_code)} · ${s.total_questions} Qs</div>
                  <div class="tiny">${escapeHtml(s.status)}${
                    s.total_score !== null ? ` · Score ${s.total_score}/${s.max_possible_score}` : ''
                  }</div>
                </div>
                <button class="btn btn-xs btn-outline" data-session-action="${escapeHtml(
                  s.session_id
                )}" data-session-status="${escapeHtml(s.status)}">${
                    s.status === 'IN_PROGRESS' ? 'Resume' : 'Results'
                  }</button>
              </div>`
                )
                .join('')
        }
      </div>
    </div>
  </div>`;
}

function collectCurrentQuestionResponse(): {
  selected_options: string[];
  numerical_value: number | null;
} {
  const sess = examWorkspaceState.activeSession;
  if (!sess) return { selected_options: [], numerical_value: null };
  const q = sess.questions[examWorkspaceState.currentQuestionIdx];
  if (!q) return { selected_options: [], numerical_value: null };

  if (q.question_type === 'NUMERICAL') {
    const inp = document.getElementById('examNumericalInput') as HTMLInputElement | null;
    const raw = inp ? inp.value.trim() : '';
    const num = raw === '' ? null : Number(raw);
    return {
      selected_options: [],
      numerical_value: num !== null && Number.isFinite(num) ? num : null,
    };
  }

  const inputs = Array.from(
    document.querySelectorAll<HTMLInputElement>('input[data-exam-option="true"]:checked')
  );
  return {
    selected_options: inputs.map((el) => el.value),
    numerical_value: null,
  };
}

async function persistCurrentQuestion(
  statusOverride: 'ANSWERED' | 'MARKED_FOR_REVIEW' | 'ANSWERED_AND_MARKED' | 'UNANSWERED',
  rerender: () => void
): Promise<boolean> {
  const sess = examWorkspaceState.activeSession;
  if (!sess) return false;
  const q = sess.questions[examWorkspaceState.currentQuestionIdx];
  if (!q) return false;

  const { selected_options, numerical_value } = collectCurrentQuestionResponse();
  const hasAnswer = selected_options.length > 0 || numerical_value !== null;
  let finalStatus = statusOverride;
  if (statusOverride === 'ANSWERED' && !hasAnswer) {
    finalStatus = 'UNANSWERED';
  } else if (statusOverride === 'MARKED_FOR_REVIEW' && hasAnswer) {
    finalStatus = 'ANSWERED_AND_MARKED';
  }

  const elapsed = Math.max(0, Math.round((Date.now() - examWorkspaceState.questionStartMs) / 1000));
  const totalTimeSpent = (q.saved_response.time_spent_seconds || 0) + elapsed;
  examWorkspaceState.questionStartMs = Date.now();

  examWorkspaceState.saveStatus = 'SAVING';
  examWorkspaceState.saveStatusText = 'Saving...';
  rerender();

  try {
    const ack = await chapterExamService.saveResponse(sess.session_id, {
      question_id: q.question_id,
      selected_options,
      numerical_value,
      status: finalStatus,
      time_spent_seconds: totalTimeSpent,
    });
    q.saved_response = {
      selected_options: ack.selected_options,
      numerical_value: ack.numerical_value,
      status: ack.status,
      time_spent_seconds: totalTimeSpent,
    };
    examWorkspaceState.saveStatus = 'SAVED';
    examWorkspaceState.saveStatusText = 'Saved';
    examWorkspaceState.lastFailedSaveStatus = null;
    examWorkspaceState.lastSavedUtc = ack.saved_at_utc;
    examWorkspaceState.error = null;
    return true;
  } catch (err: any) {
    examWorkspaceState.saveStatus = 'FAILED';
    examWorkspaceState.saveStatusText = 'Save failed — retry';
    examWorkspaceState.lastFailedSaveStatus = finalStatus;
    examWorkspaceState.error = err?.message || 'Failed to save response to server.';
    rerender();
    return false;
  }
}

async function submitActiveExam(rerender: () => void): Promise<void> {
  const sess = examWorkspaceState.activeSession;
  if (!sess || examWorkspaceState.actionBusy) return;
  examWorkspaceState.actionBusy = true;
  examWorkspaceState.error = null;
  rerender();
  try {
    const results = await chapterExamService.submitExam(sess.session_id);
    resetMistakeAndHubCache();
    resetConceptMapCache();
    if (typeof window !== 'undefined') {
      (window as any).__eduDashLoads = {};
      (window as any).__eduKnowledgeLoads = {};
    }
    stopCountdown();
    setStoredSessionId(null);
    examWorkspaceState.results = results;
    examWorkspaceState.activeSession = null;
    examWorkspaceState.confirmSubmitOpen = false;
    examWorkspaceState.phase = 'RESULTS';
    examWorkspaceState.sessions = await chapterExamService.listSessions().catch(() => examWorkspaceState.sessions);
  } catch (err: any) {
    const msg = String(err?.message || '');
    if (msg.toLowerCase().includes('already') || msg.toLowerCase().includes('submitted') || err?.status === 409) {
      try {
        const results = await chapterExamService.getResults(sess.session_id);
        stopCountdown();
        setStoredSessionId(null);
        examWorkspaceState.results = results;
        examWorkspaceState.activeSession = null;
        examWorkspaceState.confirmSubmitOpen = false;
        examWorkspaceState.phase = 'RESULTS';
        return;
      } catch {
        // fall through to show error message
      }
    }
    examWorkspaceState.error = err?.message || 'Failed to submit examination.';
  } finally {
    examWorkspaceState.actionBusy = false;
    rerender();
  }
}

export function bindExamWorkspaceEvents(rerender: () => void): void {
  const isExamRoute =
    document.getElementById('examDashboardContainer') ||
    document.getElementById('examCbtContainer') ||
    document.getElementById('examResultsContainer');
  if (!isExamRoute) {
    stopCountdown();
    return;
  }

  if (!workspaceLoadedOnce && !examWorkspaceState.loading) {
    loadExamWorkspace().then(() => rerender());
    return;
  }

  if (examWorkspaceState.phase === 'ACTIVE_CBT' && examWorkspaceState.activeSession) {
    startCountdown(() => {
      submitActiveExam(rerender);
    });
  } else {
    stopCountdown();
  }

  // Dashboard controls
  const stdSel = document.getElementById('examSelectStandard') as HTMLSelectElement | null;
  if (stdSel) {
    stdSel.onchange = async () => {
      examWorkspaceState.selectedStandardId = stdSel.value;
      examWorkspaceState.selectedSubjectId = '';
      examWorkspaceState.selectedChapterIds = [];
      syncDefaultSelections();
      await refreshAvailability();
      rerender();
    };
  }

  const subSel = document.getElementById('examSelectSubject') as HTMLSelectElement | null;
  if (subSel) {
    subSel.onchange = async () => {
      examWorkspaceState.selectedSubjectId = subSel.value;
      examWorkspaceState.selectedChapterIds = [];
      syncDefaultSelections();
      await refreshAvailability();
      rerender();
    };
  }

  const modeSel = document.getElementById('examSelectMode') as HTMLSelectElement | null;
  if (modeSel) {
    modeSel.onchange = async () => {
      examWorkspaceState.examMode = modeSel.value as any;
      if (examWorkspaceState.examMode === 'FULL_SUBJECT') {
        const sub = getSelectedSubject();
        examWorkspaceState.selectedChapterIds = sub ? sub.chapters.map((c) => c.chapter_id) : [];
      } else if (
        examWorkspaceState.examMode === 'SINGLE_CHAPTER' &&
        examWorkspaceState.selectedChapterIds.length > 1
      ) {
        examWorkspaceState.selectedChapterIds = [examWorkspaceState.selectedChapterIds[0]];
      }
      await refreshAvailability();
      rerender();
    };
  }

  document.querySelectorAll<HTMLInputElement>('input[data-exam-chapter-pick="true"]').forEach((el) => {
    el.onchange = async () => {
      if (examWorkspaceState.examMode === 'SINGLE_CHAPTER') {
        examWorkspaceState.selectedChapterIds = [el.value];
      } else {
        const checkedIds = Array.from(
          document.querySelectorAll<HTMLInputElement>('input[data-exam-chapter-pick="true"]:checked')
        ).map((c) => c.value);
        examWorkspaceState.selectedChapterIds = checkedIds;
      }
      await refreshAvailability();
      rerender();
    };
  });

  const btnSelectAll = document.getElementById('btnExamSelectAllChapters');
  if (btnSelectAll) {
    btnSelectAll.onclick = async () => {
      const sub = getSelectedSubject();
      examWorkspaceState.selectedChapterIds = sub ? sub.chapters.map((c) => c.chapter_id) : [];
      await refreshAvailability();
      rerender();
    };
  }

  const countInput = document.getElementById('examInputCount') as HTMLInputElement | null;
  if (countInput) {
    countInput.oninput = () => {
      examWorkspaceState.questionCount = Math.max(1, Math.min(100, Number(countInput.value) || 5));
    };
    countInput.onchange = () => {
      examWorkspaceState.questionCount = Math.max(1, Math.min(100, Number(countInput.value) || 5));
    };
  }

  const durInput = document.getElementById('examInputDuration') as HTMLInputElement | null;
  if (durInput) {
    durInput.onchange = () => {
      examWorkspaceState.durationMinutes = Math.max(1, Math.min(240, Number(durInput.value) || 20));
    };
  }

  const patSel = document.getElementById('examSelectPattern') as HTMLSelectElement | null;
  if (patSel) {
    patSel.onchange = () => {
      examWorkspaceState.examCode = patSel.value;
    };
  }

  const repeatBox = document.getElementById('examAllowRepeat') as HTMLInputElement | null;
  if (repeatBox) {
    repeatBox.onchange = () => {
      examWorkspaceState.allowRepeat = repeatBox.checked;
      rerender();
    };
  }

  const btnStart = document.getElementById('btnStartChapterExam');
  if (btnStart) {
    btnStart.onclick = () => {
      if (examWorkspaceState.actionBusy || examWorkspaceState.selectedChapterIds.length === 0) return;
      const curCountEl = document.getElementById('examInputCount') as HTMLInputElement | null;
      if (curCountEl) {
        examWorkspaceState.questionCount = Math.max(1, Math.min(100, Number(curCountEl.value) || 5));
      }
      const curDurEl = document.getElementById('examInputDuration') as HTMLInputElement | null;
      if (curDurEl) {
        examWorkspaceState.durationMinutes = Math.max(1, Math.min(240, Number(curDurEl.value) || 20));
      }
      examWorkspaceState.instructionsOpen = true;
      examWorkspaceState.instructionsAcknowledged = false;
      examWorkspaceState.error = null;
      rerender();
    };
  }

  const ackCheckbox = document.getElementById('examInstructionsAck') as HTMLInputElement | null;
  if (ackCheckbox) {
    ackCheckbox.onchange = () => {
      examWorkspaceState.instructionsAcknowledged = ackCheckbox.checked;
      rerender();
    };
  }

  const btnCancelInstr = document.getElementById('btnCancelInstructions');
  if (btnCancelInstr) {
    btnCancelInstr.onclick = () => {
      examWorkspaceState.instructionsOpen = false;
      examWorkspaceState.instructionsAcknowledged = false;
      rerender();
    };
  }

  const btnConfirmStart = document.getElementById('btnConfirmStartExam');
  if (btnConfirmStart) {
    btnConfirmStart.onclick = async () => {
      if (
        examWorkspaceState.actionBusy ||
        examWorkspaceState.selectedChapterIds.length === 0 ||
        !examWorkspaceState.instructionsAcknowledged
      ) {
        return;
      }
      examWorkspaceState.actionBusy = true;
      examWorkspaceState.error = null;
      rerender();
      try {
        const sess = await chapterExamService.startExam({
          exam_code: examWorkspaceState.examCode,
          mode: examWorkspaceState.examMode,
          chapter_ids: examWorkspaceState.selectedChapterIds,
          question_count: examWorkspaceState.questionCount,
          duration_minutes: examWorkspaceState.durationMinutes,
          allow_repeat: examWorkspaceState.allowRepeat,
        });
        setStoredSessionId(sess.session_id);
        examWorkspaceState.activeSession = sess;
        examWorkspaceState.remainingSeconds = sess.time_remaining_seconds;
        examWorkspaceState.currentQuestionIdx = 0;
        examWorkspaceState.questionStartMs = Date.now();
        examWorkspaceState.saveStatus = 'IDLE';
        examWorkspaceState.saveStatusText = 'Ready';
        examWorkspaceState.lastFailedSaveStatus = null;
        examWorkspaceState.confirmSubmitOpen = false;
        examWorkspaceState.instructionsOpen = false;
        examWorkspaceState.mobilePaletteOpen = false;
        examWorkspaceState.phase = 'ACTIVE_CBT';
      } catch (err: any) {
        examWorkspaceState.error = err?.message || 'Unable to start examination.';
      } finally {
        examWorkspaceState.actionBusy = false;
        rerender();
      }
    };
  }

  document.querySelectorAll<HTMLButtonElement>('button[data-session-action]').forEach((btn) => {
    btn.onclick = async () => {
      const sid = btn.getAttribute('data-session-action') || '';
      const st = btn.getAttribute('data-session-status') || '';
      if (!sid) return;
      examWorkspaceState.actionBusy = true;
      examWorkspaceState.error = null;
      rerender();
      try {
        if (st === 'IN_PROGRESS') {
          const sess = await chapterExamService.getSession(sid);
          if (sess.status === 'IN_PROGRESS') {
            setStoredSessionId(sess.session_id);
            examWorkspaceState.activeSession = sess;
            examWorkspaceState.remainingSeconds = sess.time_remaining_seconds;
            examWorkspaceState.currentQuestionIdx = 0;
            examWorkspaceState.questionStartMs = Date.now();
            examWorkspaceState.phase = 'ACTIVE_CBT';
          } else {
            examWorkspaceState.results = await chapterExamService.getResults(sid);
            examWorkspaceState.phase = 'RESULTS';
          }
        } else {
          examWorkspaceState.results = await chapterExamService.getResults(sid);
          examWorkspaceState.phase = 'RESULTS';
        }
      } catch (err: any) {
        examWorkspaceState.error = err?.message || 'Unable to open session.';
      } finally {
        examWorkspaceState.actionBusy = false;
        rerender();
      }
    };
  });

  // Active CBT controls
  const btnTogglePalette = document.getElementById('btnToggleMobilePalette');
  if (btnTogglePalette) {
    btnTogglePalette.onclick = () => {
      examWorkspaceState.mobilePaletteOpen = !examWorkspaceState.mobilePaletteOpen;
      rerender();
    };
  }

  const btnRetrySave = document.getElementById('btnRetrySave');
  if (btnRetrySave) {
    btnRetrySave.onclick = async () => {
      const retryStatus = examWorkspaceState.lastFailedSaveStatus || 'ANSWERED';
      await persistCurrentQuestion(retryStatus, rerender);
      rerender();
    };
  }

  document.querySelectorAll<HTMLButtonElement>('button[data-palette-idx]').forEach((btn) => {
    btn.onclick = () => {
      const idx = Number(btn.getAttribute('data-palette-idx') || 0);
      examWorkspaceState.currentQuestionIdx = idx;
      examWorkspaceState.questionStartMs = Date.now();
      rerender();
    };
  });

  const btnPrev = document.getElementById('btnExamPrev');
  if (btnPrev) {
    btnPrev.onclick = () => {
      if (examWorkspaceState.currentQuestionIdx > 0) {
        examWorkspaceState.currentQuestionIdx -= 1;
        examWorkspaceState.questionStartMs = Date.now();
        rerender();
      }
    };
  }

  const btnSaveNext = document.getElementById('btnExamSaveNext');
  if (btnSaveNext) {
    btnSaveNext.onclick = async () => {
      const ok = await persistCurrentQuestion('ANSWERED', rerender);
      const total = examWorkspaceState.activeSession?.questions.length || 0;
      if (ok && examWorkspaceState.currentQuestionIdx + 1 < total) {
        examWorkspaceState.currentQuestionIdx += 1;
      }
      rerender();
    };
  }

  const btnMark = document.getElementById('btnExamMarkReview');
  if (btnMark) {
    btnMark.onclick = async () => {
      const ok = await persistCurrentQuestion('MARKED_FOR_REVIEW', rerender);
      const total = examWorkspaceState.activeSession?.questions.length || 0;
      if (ok && examWorkspaceState.currentQuestionIdx + 1 < total) {
        examWorkspaceState.currentQuestionIdx += 1;
      }
      rerender();
    };
  }

  const btnClear = document.getElementById('btnExamClear');
  if (btnClear) {
    btnClear.onclick = async () => {
      document
        .querySelectorAll<HTMLInputElement>('input[data-exam-option="true"]')
        .forEach((el) => (el.checked = false));
      const numInp = document.getElementById('examNumericalInput') as HTMLInputElement | null;
      if (numInp) numInp.value = '';
      await persistCurrentQuestion('UNANSWERED', rerender);
      rerender();
    };
  }

  const btnOpenConfirm = document.getElementById('btnOpenSubmitConfirm');
  if (btnOpenConfirm) {
    btnOpenConfirm.onclick = () => {
      examWorkspaceState.confirmSubmitOpen = true;
      rerender();
    };
  }

  const btnCancelConfirm = document.getElementById('btnCancelSubmitConfirm');
  if (btnCancelConfirm) {
    btnCancelConfirm.onclick = () => {
      examWorkspaceState.confirmSubmitOpen = false;
      rerender();
    };
  }

  const btnConfirmSubmit = document.getElementById('btnConfirmFinalSubmit');
  if (btnConfirmSubmit) {
    btnConfirmSubmit.onclick = async () => {
      await submitActiveExam(rerender);
    };
  }

  // Results controls
  const btnBack = document.getElementById('btnBackToExamDashboard');
  if (btnBack) {
    btnBack.onclick = async () => {
      examWorkspaceState.phase = 'DASHBOARD';
      examWorkspaceState.results = null;
      await refreshAvailability();
      rerender();
    };
  }

  document.querySelectorAll<HTMLButtonElement>('button[data-review-filter]').forEach((btn) => {
    btn.onclick = () => {
      examWorkspaceState.reviewFilter = (btn.getAttribute('data-review-filter') || 'all') as any;
      rerender();
    };
  });

  if (examWorkspaceState.phase === 'RESULTS' && examWorkspaceState.results) {
    bindCopilotWidgetEvents(
      {
        title: 'Post-Exam Review Copilot',
        sessionId: examWorkspaceState.results.session_id,
        suggestions: [
          'Explain the concepts I missed in this exam',
          'What should I practice next?',
        ],
      },
      rerender
    );
  }

  if (typeof document !== 'undefined') {
    void hydrateProtectedAssetImages(document.body);
    document.querySelectorAll<HTMLImageElement>('img[data-zoomable-diagram="true"]').forEach((img) => {
      img.tabIndex = 0;
      const openZoom = () => {
        if (!img.src) return;
        const overlay = document.createElement('div');
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-label', img.alt || 'Enlarged diagram');
        overlay.style.cssText =
          'position:fixed;inset:0;background:rgba(15,23,42,0.75);display:flex;align-items:center;justify-content:center;z-index:9999;padding:24px;cursor:zoom-out';
        const big = document.createElement('img');
        big.src = img.src;
        big.alt = img.alt;
        big.style.cssText = 'max-width:95vw;max-height:90vh;border-radius:10px;background:#fff;padding:8px';
        const onKey = (kev: KeyboardEvent) => {
          if (kev.key === 'Escape') {
            overlay.remove();
            document.removeEventListener('keydown', onKey);
          }
        };
        document.addEventListener('keydown', onKey);
        overlay.appendChild(big);
        overlay.onclick = () => {
          overlay.remove();
          document.removeEventListener('keydown', onKey);
        };
        document.body.appendChild(overlay);
      };
      img.onclick = (ev) => {
        ev.preventDefault();
        openZoom();
      };
      img.onkeydown = (ev) => {
        if (ev.key === 'Enter' || ev.key === ' ') {
          ev.preventDefault();
          openZoom();
        }
      };
    });
  }
}
