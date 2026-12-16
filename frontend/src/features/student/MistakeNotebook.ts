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
  data: null as RecommendedActionsResponse | null,
};

let mnLoadedOnce = false;
let hubLoadedOnce = false;

export async function loadMistakeNotebook(force = false): Promise<void> {
  if (mistakeNotebookState.loading) return;
  if (mnLoadedOnce && !force) return;
  mistakeNotebookState.loading = true;
  mistakeNotebookState.error = null;
  try {
    const res = await chapterExamService.getMistakeNotebook();
    mistakeNotebookState.summary = res.summary || mistakeNotebookState.summary;
    mistakeNotebookState.entries = res.entries || [];
    mistakeNotebookState.governanceNote = res.governance_note || mistakeNotebookState.governanceNote;
    mnLoadedOnce = true;
  } catch (err: any) {
    mistakeNotebookState.error = err?.message || 'Unable to load Mistake Notebook.';
  } finally {
    mistakeNotebookState.loading = false;
  }
}

export async function loadIntelligenceHub(force = false): Promise<void> {
  if (intelligenceHubState.loading) return;
  if (hubLoadedOnce && !force) return;
  intelligenceHubState.loading = true;
  try {
    intelligenceHubState.data = await chapterExamService.getRecommendedActions();
    hubLoadedOnce = true;
  } catch {
    intelligenceHubState.data = null;
  } finally {
    intelligenceHubState.loading = false;
  }
}

export function renderIntelligenceHubCard(): string {
  const hub = intelligenceHubState.data;
  const primary = hub?.primary_action;
  return `
  <section class="card pad-lg mb-5" id="intelligenceHubCard" aria-label="EduNavika Intelligence Hub">
    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;margin-bottom:12px">
      <div>
        <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Recommended Next Action</div>
        <h3 class="h3" style="margin:2px 0">${
          primary ? escapeHtml(primary.target_title) : 'Start Your Learning Journey'
        }</h3>
        <p class="tiny" style="color:var(--text-2);margin:4px 0 0 0">${
          primary
            ? escapeHtml(primary.reason)
            : 'Take a chapter examination or explore Concept Lab to generate observed evidence.'
        }</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button type="button" class="btn btn-sm btn-primary" data-go="${escapeHtml(
          primary?.route || 'student/exams'
        )}">${primary ? 'Continue Recommended Action' : 'Start Chapter Exam'}</button>
        <button type="button" class="btn btn-sm btn-outline" data-go="student/mistakes">Mistake Notebook</button>
        <button type="button" class="btn btn-sm btn-outline" data-go="student/concept-lab">Concept Lab</button>
      </div>
    </div>
    ${
      primary
        ? `<div style="font-size:11.5px;color:var(--text-3)">Evidence Basis: <strong>${escapeHtml(
            primary.evidence_basis
          )}</strong> · ${escapeHtml(hub?.governance_note || '')}</div>`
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

    <div class="grid g-4 mb-5" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px">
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

    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px">
      <select id="mnSubjectFilter" class="inp" style="max-width:200px">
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
      <select id="mnStatusFilter" class="inp" style="max-width:220px">
        <option value="ALL" ${mistakeNotebookState.statusFilter === 'ALL' ? 'selected' : ''}>All Items</option>
        <option value="UNRESOLVED" ${mistakeNotebookState.statusFilter === 'UNRESOLVED' ? 'selected' : ''}>Unresolved Only</option>
        <option value="REPEATED" ${mistakeNotebookState.statusFilter === 'REPEATED' ? 'selected' : ''}>Repeated Incorrect</option>
        <option value="RESOLVED" ${mistakeNotebookState.statusFilter === 'RESOLVED' ? 'selected' : ''}>Resolved</option>
      </select>
    </div>

    ${
      filtered.length === 0
        ? `<div class="card pad-lg">No mistake entries match the current filter.</div>`
        : filtered
            .map(
              (e) => `
          <div class="card pad mb-3">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:6px">
              <strong>${escapeHtml(e.subject_name)} · ${escapeHtml(e.chapter_title)} · ${escapeHtml(e.topic_title)}</strong>
              <div style="display:flex;gap:6px">
                <span class="badge ${e.classification === 'REPEATED_INCORRECT' ? 'coral' : 'amber'}">${escapeHtml(e.classification)}</span>
                <span class="badge ${e.resolved ? 'green' : 'grey'}">${e.resolved ? 'Resolved' : 'Unresolved'}</span>
              </div>
            </div>
            <div style="font-size:14px;margin-bottom:6px">${escapeHtml(e.question_text)}</div>
            <div class="tiny" style="color:var(--text-2);margin-bottom:6px">
              Your Response: <strong>${escapeHtml(e.submitted_response)}</strong> ·
              Correct Answer: <strong>${escapeHtml(e.correct_answer || 'N/A')}</strong> ·
              Incorrect Count: <strong>${e.incorrect_count}</strong>${
                (e as any).resolution_type
                  ? ` · Status: <strong>${escapeHtml(String((e as any).resolution_type))}</strong>`
                  : ''
              }
            </div>
            ${
              e.solution
                ? `<div class="tiny" style="background:var(--surface-2,#f8fafc);padding:8px 10px;border-radius:8px;margin-bottom:8px"><strong>Verified Explanation:</strong> ${escapeHtml(
                    e.solution
                  )}</div>`
                : ''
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
          </div>`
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
  bindCopilotWidgetEvents(
    {
      title: 'Mistake Notebook & Intelligence Hub Copilot',
      suggestions: [
        'Explain my recent mistake',
        'Which chapter should I revise next?',
        'Show related verified PYQs',
      ],
    },
    rerender
  );
}
