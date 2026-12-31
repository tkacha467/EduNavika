// Intelligent Mistake Notebook & EduNavika Intelligence Hub (Sprint 4 — Batches 4 & 5)

import {
  chapterExamService,
  MistakeEntry,
  RecommendedActionsResponse,
} from '../../services/chapterExamService';
import { escapeHtml } from '../../utils/sanitize';
import { bindCopilotWidgetEvents, renderCopilotWidget } from './CopilotDrawer';

declare const window: any;

export const mistakeNotebookState = {
  loading: false,
  error: null as string | null,
  subjectFilter: '',
  statusFilter: 'ALL' as 'ALL' | 'UNRESOLVED' | 'RESOLVED' | 'REPEATED',
  summary: {
    total_entries: 0,
    unresolved_count: 0,
    resolved_count: 0,
    repeated_count: 0,
    unattempted_count: 0,
  },
  entries: [] as MistakeEntry[],
  governanceNote:
    'Derived from submitted examination responses only. Entries are never marked resolved merely by viewing explanations.',
};

export const intelligenceHubState = {
  loading: false,
  error: null as string | null,
  data: null as RecommendedActionsResponse | null,
};

let mnLoadedOnce = false;
let hubLoadedOnce = false;
let mistakeHubEpoch = 0;

export function resetMistakeAndHubCache(): void {
  mistakeHubEpoch += 1;
  mnLoadedOnce = false;
  hubLoadedOnce = false;
  mistakeNotebookState.loading = false;
  mistakeNotebookState.error = null;
  mistakeNotebookState.entries = [];
  mistakeNotebookState.summary = {
    total_entries: 0,
    unresolved_count: 0,
    resolved_count: 0,
    repeated_count: 0,
    unattempted_count: 0,
  };
  intelligenceHubState.loading = false;
  intelligenceHubState.error = null;
  intelligenceHubState.data = null;
}

export async function loadMistakeNotebook(force = false): Promise<void> {
  if (mistakeNotebookState.loading) return;
  if (mnLoadedOnce && !force) return;
  const epoch = mistakeHubEpoch;
  mistakeNotebookState.loading = true;
  mistakeNotebookState.error = null;
  try {
    const res = await chapterExamService.getMistakeNotebook();
    if (epoch !== mistakeHubEpoch) return;
    mistakeNotebookState.summary = res.summary || mistakeNotebookState.summary;
    mistakeNotebookState.entries = res.entries || [];
    mistakeNotebookState.governanceNote = res.governance_note || mistakeNotebookState.governanceNote;
    mnLoadedOnce = true;
  } catch (err: any) {
    if (epoch !== mistakeHubEpoch) return;
    mistakeNotebookState.error = err?.message || 'Unable to load Mistake Notebook.';
  } finally {
    if (epoch === mistakeHubEpoch) {
      mistakeNotebookState.loading = false;
    }
  }
}

export async function loadIntelligenceHub(force = false): Promise<void> {
  if (intelligenceHubState.loading) return;
  if (hubLoadedOnce && !force) return;
  const epoch = mistakeHubEpoch;
  intelligenceHubState.loading = true;
  intelligenceHubState.error = null;
  try {
    const data = await chapterExamService.getRecommendedActions();
    if (epoch !== mistakeHubEpoch) return;
    intelligenceHubState.data = data;
    hubLoadedOnce = true;
  } catch (err: any) {
    if (epoch !== mistakeHubEpoch) return;
    intelligenceHubState.data = null;
    intelligenceHubState.error = err?.message || 'Unable to load Learning Navigator recommendation.';
  } finally {
    if (epoch === mistakeHubEpoch) {
      intelligenceHubState.loading = false;
    }
  }
}

export function renderIntelligenceHubCard(): string {
  const hub: any = intelligenceHubState.data;
  const primary = hub?.primary_action;
  const alt = hub?.alternative_action;
  const isLoading = intelligenceHubState.loading && !hub;
  const errMsg = intelligenceHubState.error;
  const readinessState = primary?.content_availability?.primary_readiness_state;
  const isContentRestricted =
    primary?.action_type === 'EXPLORE_CURRICULUM' ||
    readinessState === 'STRUCTURE_ONLY' ||
    readinessState === 'REVIEW_REQUIRED';

  const evidenceEntries = primary?.supporting_evidence
    ? Object.entries(primary.supporting_evidence as Record<string, unknown>)
    : [];

  return `
  <section class="card pad-lg mb-5 nav-hub-card edu-fade-in" id="intelligenceHubCard" aria-label="EduNavika Learning Navigator">
    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:14px;margin-bottom:14px">
      <div style="flex:1;min-width:240px">
        <div class="tiny" style="font-weight:700;color:#38BDF8;text-transform:uppercase;letter-spacing:.06em;margin-bottom:4px">
          Learning Navigator · Recommended Next Action
        </div>
        ${
          isLoading
            ? `<h2 class="h3" style="margin:4px 0;color:#F8FAFC">Loading your personalized learning pathway…</h2>
               <p class="tiny" style="color:#94A3B8;margin:4px 0 0 0">Checking observed assessment evidence, due revisions, and approved content availability.</p>`
            : errMsg && !primary
            ? `<h2 class="h3" style="margin:4px 0;color:#F8FAFC">Learning Navigator Unavailable</h2>
               <p class="tiny" style="color:#FCA5A5;margin:4px 0 0 0">${escapeHtml(errMsg)}</p>`
            : `<h2 class="h3" style="margin:4px 0;color:#F8FAFC;font-size:22px">${
                primary ? escapeHtml(primary.target_title) : 'Start Your Learning Journey'
              }</h2>
               <p style="font-size:13.5px;color:#CBD5E1;margin:6px 0 0 0;line-height:1.55">${
                 primary
                   ? escapeHtml(primary.reason)
                   : 'Complete a chapter check or explore Concept Lab to generate observed learning evidence.'
               }</p>
               ${
                 primary?.completion_criteria
                   ? `<div class="tiny" style="color:#E2E8F0;margin-top:8px"><strong>Completion criteria:</strong> ${escapeHtml(
                       primary.completion_criteria
                     )}</div>`
                   : ''
               }`
        }
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        ${
          primary?.action_type
            ? `<span class="status-pill ${isContentRestricted ? 'pending' : 'ready'}">${escapeHtml(
                primary.action_type.replace(/_/g, ' ')
              )}</span>`
            : ''
        }
        ${
          primary?.evidence_sufficiency
            ? `<span class="status-pill ${
                primary.evidence_sufficiency === 'SUFFICIENT_OBSERVED_EVIDENCE' ? 'ready' : 'unavailable'
              }">${escapeHtml(primary.evidence_sufficiency.replace(/_/g, ' '))}</span>`
            : ''
        }
      </div>
    </div>

    ${
      isContentRestricted
        ? `<div style="padding:10px 12px;border-radius:8px;background:rgba(245,158,11,.14);border:1px solid rgba(245,158,11,.35);color:#FDE68A;font-size:12px;margin-bottom:12px">
             <strong>Academic Content Notice:</strong> Some chapters currently have staged or pending-review materials (${escapeHtml(
               readinessState || 'REVIEW_REQUIRED'
             )}). Only academically approved items are offered for practice and assessment.
           </div>`
        : ''
    }

    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
      <button type="button" class="btn btn-sm btn-primary" data-go="${escapeHtml(
        primary?.route || 'student/learning'
      )}">${primary ? 'Continue Recommended Action' : 'Explore Curriculum'}</button>
      ${
        alt
          ? `<button type="button" class="btn btn-sm" style="background:rgba(255,255,255,.12);color:#F8FAFC;border:1px solid rgba(255,255,255,.22)" data-go="${escapeHtml(
              alt.route
            )}">Alternative: ${escapeHtml(alt.target_title)}</button>`
          : ''
      }
      <button type="button" class="btn btn-sm" style="background:rgba(255,255,255,.08);color:#E2E8F0;border:1px solid rgba(255,255,255,.16)" data-go="student/learning">Learn by Chapter</button>
      <button type="button" class="btn btn-sm" style="background:rgba(255,255,255,.08);color:#E2E8F0;border:1px solid rgba(255,255,255,.16)" data-go="student/concept-lab">Concept Lab</button>
    </div>

    ${
      primary
        ? `<div style="font-size:12px;color:#94A3B8;padding-top:10px;border-top:1px solid rgba(255,255,255,.1);display:flex;gap:12px;flex-wrap:wrap;align-items:center">
             <span>Evidence Basis: <strong style="color:#E2E8F0">${escapeHtml(primary.evidence_basis)}</strong></span>
             ${
               evidenceEntries.length > 0
                 ? `<span>Observed Signals: <strong style="color:#E2E8F0">${evidenceEntries
                     .map(([k, v]) => `${escapeHtml(k.replace(/_/g, ' '))}: ${escapeHtml(String(v))}`)
                     .join(' · ')}</strong></span>`
                 : ''
             }
             ${hub?.governance_note ? `<span>${escapeHtml(hub.governance_note)}</span>` : ''}
           </div>`
        : ''
    }
  </section>`;
}

export function studentMistakeNotebook(): string {
  const subjects = Array.from(new Set(mistakeNotebookState.entries.map((e) => e.subject_name))).sort();
  const filtered = mistakeNotebookState.entries.filter((e) => {
    if (mistakeNotebookState.subjectFilter && e.subject_name !== mistakeNotebookState.subjectFilter) return false;
    if (mistakeNotebookState.statusFilter === 'UNRESOLVED' && e.resolved) return false;
    if (mistakeNotebookState.statusFilter === 'RESOLVED' && !e.resolved) return false;
    if (mistakeNotebookState.statusFilter === 'REPEATED' && e.classification !== 'REPEATED_INCORRECT') return false;
    return true;
  });

  return `
  <div class="page" id="mistakeNotebookContainer">
    <div class="page-head mb-5">
      <div class="tiny" style="color:var(--text-3);font-weight:700">Evidence-Based Error Review</div>
      <h1 class="h2" style="margin:2px 0">Mistake Notebook</h1>
      <p style="font-size:13.5px;color:var(--text-2);margin:0">
        Review incorrect and unattempted examination questions. Items are marked resolved only after a subsequent correct attempt.
      </p>
    </div>

    <div class="mn-summary-grid mb-5">
      <div class="card pad"><div class="tiny">Total Recorded</div><div class="h2">${mistakeNotebookState.summary.total_entries}</div></div>
      <div class="card pad"><div class="tiny">Unresolved</div><div class="h2">${mistakeNotebookState.summary.unresolved_count}</div></div>
      <div class="card pad"><div class="tiny">Repeated Incorrect</div><div class="h2">${mistakeNotebookState.summary.repeated_count}</div></div>
      <div class="card pad"><div class="tiny">Resolved by Evidence</div><div class="h2">${mistakeNotebookState.summary.resolved_count}</div></div>
    </div>

    <div class="card pad mb-4" style="background:var(--surface-2,#f8fafc);font-size:12.5px;color:var(--text-2)">
      ${escapeHtml(mistakeNotebookState.governanceNote)}
    </div>

    ${
      mistakeNotebookState.error
        ? `<div class="card pad mb-4" style="border-left:4px solid #dc2626;color:#991b1b;background:#fef2f2">${escapeHtml(
            mistakeNotebookState.error
          )}</div>`
        : ''
    }

    <div class="mn-filter-row mb-4">
      <select id="mnSubjectFilter" class="inp" style="max-width:200px" aria-label="Filter mistakes by subject">
        <option value="">All Subjects</option>
        ${subjects
          .map(
            (s) =>
              `<option value="${escapeHtml(s)}" ${
                mistakeNotebookState.subjectFilter === s ? 'selected' : ''
              }>${escapeHtml(s)}</option>`
          )
          .join('')}
      </select>
      <select id="mnStatusFilter" class="inp" style="max-width:220px" aria-label="Filter mistakes by status">
        <option value="ALL" ${mistakeNotebookState.statusFilter === 'ALL' ? 'selected' : ''}>All Items</option>
        <option value="UNRESOLVED" ${mistakeNotebookState.statusFilter === 'UNRESOLVED' ? 'selected' : ''}>Unresolved Only</option>
        <option value="REPEATED" ${mistakeNotebookState.statusFilter === 'REPEATED' ? 'selected' : ''}>Repeated Incorrect</option>
        <option value="RESOLVED" ${mistakeNotebookState.statusFilter === 'RESOLVED' ? 'selected' : ''}>Resolved</option>
      </select>
    </div>

    ${
      mistakeNotebookState.entries.length === 0
        ? `<div class="card pad-lg" style="text-align:center">
             <h3 class="h4 mb-1">No mistakes recorded yet</h3>
             <p class="tiny muted" style="margin:0">Incorrect answers from your submitted tests will appear here for easy review.</p>
           </div>`
        : filtered.length === 0
        ? `<div class="card pad-lg">No mistake entries match the current filter.</div>`
        : filtered
            .map(
              (e) => {
                const statusBadgeLabel = e.resolved ? 'Practised Correctly' : 'Needs Review';
                return `
          <div class="card pad mb-3">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:6px">
              <strong>${escapeHtml(e.subject_name)} · ${escapeHtml(e.chapter_title)} · ${escapeHtml(e.topic_title)}</strong>
              <div style="display:flex;gap:6px;flex-wrap:wrap">
                <span class="badge ${e.classification === 'REPEATED_INCORRECT' ? 'coral' : 'amber'}" data-classification="${escapeHtml(e.classification)}">${escapeHtml(e.classification)}</span>
                <span class="badge ${e.resolved ? 'green' : 'grey'}">${statusBadgeLabel}</span>
              </div>
            </div>
            <div style="font-size:14px;margin-bottom:6px">${escapeHtml(e.question_text)}</div>
            <div class="tiny" style="color:var(--text-2);margin-bottom:6px">
              Your Response: <strong>${escapeHtml(e.submitted_response)}</strong> ·
              Correct Answer: <strong>${escapeHtml(e.correct_answer || 'N/A')}</strong> ·
              Incorrect Count: <strong>${e.incorrect_count}</strong>
            </div>
            ${
              e.solution
                ? `<div class="tiny" style="background:var(--surface-2,#f8fafc);padding:8px 10px;border-radius:8px;margin-bottom:8px"><strong>Explanation:</strong> ${escapeHtml(
                    e.solution
                  )}</div>`
                : `<div class="tiny muted" style="margin-bottom:8px">No explanation available for this question.</div>`
            }
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              ${
                e.topic_id
                  ? `<button type="button" class="btn btn-xs btn-primary" data-go="student/concept-lab?topic=${escapeHtml(
                      e.topic_id
                    )}">Open in Concept Lab</button>`
                  : ''
              }
              <button type="button" class="btn btn-xs btn-outline" data-go="student/exams">Practice Chapter Exam</button>
              <button type="button" class="btn btn-xs btn-outline" data-go="student/pyqs">Related PYQs</button>
            </div>
          </div>`;
              }
            )
            .join('')
    }
    ${renderCopilotWidget({
      title: 'Mistake Notebook & Intelligence Hub Copilot',
      suggestions: [
        'Explain my recent mistake',
        'Which chapter should I revise next?',
        'Show related verified PYQs',
      ],
    })}
  </div>`;
}

export function bindMistakeNotebookEvents(rerender: () => void): void {
  if (document.getElementById('intelligenceHubCard') && !hubLoadedOnce && !intelligenceHubState.loading) {
    loadIntelligenceHub().then(() => rerender());
  }

  if (document.getElementById('btnOpenCopilot') || document.getElementById('copilotDrawer')) {
    bindCopilotWidgetEvents(
      {
        title: 'Learning Copilot',
        suggestions: [
          'Explain what I should study next',
          'Summarize approved sources for my current focus',
          'How do I resolve mistakes in my notebook?',
        ],
      },
      rerender
    );
  }

  if (!document.getElementById('mistakeNotebookContainer')) return;
  if (!mnLoadedOnce && !mistakeNotebookState.loading) {
    loadMistakeNotebook().then(() => rerender());
    return;
  }

  const subSel = document.getElementById('mnSubjectFilter') as HTMLSelectElement | null;
  if (subSel) {
    subSel.onchange = () => {
      mistakeNotebookState.subjectFilter = subSel.value;
      rerender();
    };
  }
  const stSel = document.getElementById('mnStatusFilter') as HTMLSelectElement | null;
  if (stSel) {
    stSel.onchange = () => {
      mistakeNotebookState.statusFilter = stSel.value as any;
      rerender();
    };
  }
}
