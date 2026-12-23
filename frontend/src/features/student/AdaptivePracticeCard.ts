// EI-6C — Explainable Adaptive Practice Card (Signed Token Selection & Submission)
// Zero answer leakage before submission; honest INSUFFICIENT_QUESTION_BANK states.

import { request } from '../../services/api';
import { escapeHtml } from '../../utils/sanitize';
import { loadLearningProfile } from './LearningProfileCard';

export interface AdaptiveNextResponse {
  policy_version: string;
  topic_id: string;
  topic_title: string;
  target_difficulty: string;
  mapped_item_difficulty: string;
  is_empirically_calibrated: boolean;
  is_exploration_stretch: boolean;
  selection_mode: string;
  reason_codes: string[];
  human_readable_reason: string;
  reserved_formal_items_excluded: number;
  selection_token?: string;
  selected_question: {
    id: string;
    topic_id: string;
    question_text: string;
    options: { A: string; B: string; C: string; D: string };
    intended_difficulty: string;
    calibrated_difficulty: string | null;
    is_empirically_calibrated: boolean;
    prior_exposure_count: number;
  } | null;
}

export interface AdaptiveSubmitResponse {
  event_id: string;
  duplicate_submission: boolean;
  question_id: string;
  topic_id: string;
  is_correct: boolean;
  correct_option: string;
  explanation: string | null;
  verified_difficulty: string;
  selection_mode: string;
  is_exploration_stretch: boolean;
  policy_version: string;
}

export const adaptivePracticeCardState = {
  loading: false,
  submitting: false,
  error: null as string | null,
  current: null as AdaptiveNextResponse | null,
  feedback: null as AdaptiveSubmitResponse | null,
  selectedOption: '' as string,
  startedAtMs: 0,
};

let adaptiveEpoch = 0;

export function resetAdaptivePracticeCardCache(): void {
  adaptiveEpoch += 1;
  adaptivePracticeCardState.loading = false;
  adaptivePracticeCardState.submitting = false;
  adaptivePracticeCardState.error = null;
  adaptivePracticeCardState.current = null;
  adaptivePracticeCardState.feedback = null;
  adaptivePracticeCardState.selectedOption = '';
  adaptivePracticeCardState.startedAtMs = 0;
}

export async function fetchNextAdaptiveMcq(topicId?: string): Promise<void> {
  if (adaptivePracticeCardState.loading) return;
  const myEpoch = adaptiveEpoch;
  adaptivePracticeCardState.loading = true;
  adaptivePracticeCardState.error = null;
  adaptivePracticeCardState.feedback = null;
  adaptivePracticeCardState.selectedOption = '';
  try {
    const body: Record<string, any> = {};
    if (topicId) body.topic_id = topicId;
    const res = await request<AdaptiveNextResponse>('/students/me/adaptive-mcq/next', {
      method: 'POST',
      body: JSON.stringify(body),
    });
    if (myEpoch !== adaptiveEpoch) return;
    adaptivePracticeCardState.current = res;
    adaptivePracticeCardState.startedAtMs = Date.now();
  } catch (err: any) {
    if (myEpoch !== adaptiveEpoch) return;
    adaptivePracticeCardState.error = err?.message || 'Unable to fetch adaptive question.';
  } finally {
    if (myEpoch === adaptiveEpoch) {
      adaptivePracticeCardState.loading = false;
    }
  }
}

export async function submitCurrentAdaptiveMcq(option: string): Promise<void> {
  const cur = adaptivePracticeCardState.current;
  if (!cur?.selection_token || adaptivePracticeCardState.submitting) return;
  const myEpoch = adaptiveEpoch;
  adaptivePracticeCardState.submitting = true;
  adaptivePracticeCardState.error = null;
  const elapsed = adaptivePracticeCardState.startedAtMs > 0 ? Math.max(0, Date.now() - adaptivePracticeCardState.startedAtMs) : undefined;
  try {
    const res = await request<AdaptiveSubmitResponse>('/students/me/adaptive-mcq/submit', {
      method: 'POST',
      body: JSON.stringify({
        selection_token: cur.selection_token,
        selected_option: option,
        response_time_ms: elapsed,
        hint_used: false,
      }),
    });
    if (myEpoch !== adaptiveEpoch) return;
    adaptivePracticeCardState.feedback = res;
    adaptivePracticeCardState.selectedOption = option;
    await loadLearningProfile(true);
  } catch (err: any) {
    if (myEpoch !== adaptiveEpoch) return;
    adaptivePracticeCardState.error = err?.message || 'Failed to submit adaptive answer.';
  } finally {
    if (myEpoch === adaptiveEpoch) {
      adaptivePracticeCardState.submitting = false;
    }
  }
}

export function renderAdaptivePracticeSection(): string {
  const st = adaptivePracticeCardState;
  const cur = st.current;
  const fb = st.feedback;
  const q = cur?.selected_question;

  return `
  <div class="card pad mt-4" id="ei6cAdaptivePracticeCard" style="border:1px solid var(--border-2)">
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
      <div>
        <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Adaptive Practice (Policy ei6b-adaptive-v1.0)</div>
        <div class="tiny" style="color:var(--text-2)">Server-verified selection token · zero answer leakage · formal R1–R5 items excluded</div>
      </div>
      <button type="button" class="btn btn-sm btn-primary" id="btnFetchAdaptiveMcq" ${st.loading ? 'disabled' : ''}>
        ${st.loading ? 'Selecting…' : cur ? 'Next Adaptive Question' : 'Start Adaptive Practice'}
      </button>
    </div>

    ${
      st.error
        ? `<div class="tiny mb-2" style="color:#991b1b;background:#fef2f2;padding:8px;border-radius:8px">${escapeHtml(st.error)}</div>`
        : ''
    }

    ${
      !cur
        ? `<div class="tiny" style="color:var(--text-3)">Click <b>Start Adaptive Practice</b> to receive an explainable, evidence-aware MCQ tailored to your observed profile.</div>`
        : !q
        ? `<div class="tiny" data-testid="adaptive-empty-bank" style="padding:10px;border-radius:8px;background:var(--surface-2, rgba(99,102,241,.05))">
             <b>${escapeHtml(cur.selection_mode)}</b> — ${escapeHtml(cur.human_readable_reason)}
           </div>`
        : `
          <div class="tiny mb-2" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">
            <span class="badge indigo" data-testid="adaptive-target-diff">${escapeHtml(cur.target_difficulty)} (${escapeHtml(q.intended_difficulty)})</span>
            <span class="badge grey">${escapeHtml(cur.selection_mode)}</span>
            <span class="badge grey">Policy: ${escapeHtml(cur.policy_version)}</span>
            <span class="muted">Not empirically calibrated</span>
          </div>
          <div class="tiny mb-2" style="color:var(--text-2)" data-testid="adaptive-reason">${escapeHtml(cur.human_readable_reason)}</div>
          <p class="small mb-2" data-testid="adaptive-question-text"><b>${escapeHtml(q.question_text)}</b></p>
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin-bottom:10px">
            ${(['A', 'B', 'C', 'D'] as const)
              .map(
                (opt) => `
              <button type="button" class="btn btn-sm ${st.selectedOption === opt ? 'btn-primary' : 'btn-outline'}"
                data-adaptive-opt="${opt}" ${st.submitting || fb ? 'disabled' : ''}
                style="justify-content:flex-start;text-align:left">
                <b>${opt}.</b>&nbsp;${escapeHtml(q.options[opt])}
              </button>`
              )
              .join('')}
          </div>
          ${
            fb
              ? `<div class="tiny" data-testid="adaptive-feedback" style="padding:10px;border-radius:8px;border-left:4px solid ${fb.is_correct ? '#16a34a' : '#dc2626'};background:${fb.is_correct ? '#f0fdf4' : '#fef2f2'};color:${fb.is_correct ? '#166534' : '#991b1b'}">
                   <b>${fb.is_correct ? 'Correct!' : `Incorrect — Correct answer: ${escapeHtml(fb.correct_option)}`}</b>
                   ${fb.duplicate_submission ? ' (Duplicate submission ignored)' : ''}
                   <div style="margin-top:4px">${escapeHtml(fb.explanation || '')}</div>
                 </div>`
              : ''
          }
        `
    }
  </div>`;
}

let adaptiveDelegationBound = false;
let adaptiveRerenderRef: (() => void) | null = null;
let adaptiveGetTopicRef: (() => string) | undefined;

export function bindAdaptivePracticeEvents(rerender: () => void, getTopicId?: () => string): void {
  adaptiveRerenderRef = rerender;
  adaptiveGetTopicRef = getTopicId;
  if (adaptiveDelegationBound || typeof document === 'undefined') return;
  adaptiveDelegationBound = true;
  document.addEventListener('click', async (ev) => {
    const target = ev.target as HTMLElement | null;
    if (!target) return;
    const btnNext = target.closest('#btnFetchAdaptiveMcq') as HTMLButtonElement | null;
    if (btnNext && !btnNext.disabled) {
      await fetchNextAdaptiveMcq(adaptiveGetTopicRef ? adaptiveGetTopicRef() || undefined : undefined);
      adaptiveRerenderRef?.();
      return;
    }
    const btnOpt = target.closest('button[data-adaptive-opt]') as HTMLButtonElement | null;
    if (btnOpt && !btnOpt.disabled) {
      const opt = btnOpt.getAttribute('data-adaptive-opt');
      if (!opt) return;
      await submitCurrentAdaptiveMcq(opt);
      adaptiveRerenderRef?.();
    }
  });
}
