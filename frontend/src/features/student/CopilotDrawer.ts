// Reusable Grounded AI Learning Copilot Drawer (Sprint 5 — Batch 4)

import { request } from '../../services/api';
import { escapeHtml } from '../../utils/sanitize';

export interface CopilotSourceItem {
  content_id: string;
  title: string;
  source_document: string;
  source_page: number | null;
  source_reference: string;
  excerpt: string;
}

export interface CopilotResponse {
  provider_status:
    | 'LOCAL_GENERATIVE_GROUNDED'
    | 'GENERATIVE_GROUNDED'
    | 'DETERMINISTIC_GROUNDED'
    | 'INSUFFICIENT_APPROVED_EVIDENCE'
    | 'MODEL_UNAVAILABLE';
  model_status: 'MODEL_UNAVAILABLE' | 'MODEL_LOADING' | 'MODEL_READY' | 'INFERENCE_FAILED' | string;
  abstention: boolean;
  intent: string;
  explanation: string;
  sources: CopilotSourceItem[];
  related_pyqs: Array<{ question_id: string; paper_question_number: number; question_type: string; question_text: string }>;
  eligible_practice_count: number;
  recommended_next_actions: Array<{ label: string; route: string }>;
}

export interface CopilotContext {
  title: string;
  topicId?: string;
  chapterId?: string;
  sessionId?: string;
  questionId?: string;
  contextLabel?: string;
  activeFormalAssessment?: boolean;
  suggestions: string[];
}

const copilotState: {
  open: boolean;
  loading: boolean;
  error: string | null;
  prompt: string;
  response: CopilotResponse | null;
  context: CopilotContext | null;
  abortController: AbortController | null;
} = {
  open: false,
  loading: false,
  error: null,
  prompt: '',
  response: null,
  context: null,
  abortController: null,
};

export function openCopilotWithContext(ctx: CopilotContext, rerender: () => void): void {
  copilotState.context = ctx;
  copilotState.open = true;
  copilotState.error = null;
  if (!copilotState.prompt && ctx.suggestions.length > 0) {
    copilotState.prompt = ctx.suggestions[0];
  }
  rerender();
}

export function renderCopilotWidget(defaultContext: CopilotContext): string {
  const ctx = copilotState.context || defaultContext;
  if (!copilotState.open) {
    return `
    <div class="mt-4" style="display:flex;justify-content:flex-end">
      <button type="button" class="btn btn-sm btn-outline" id="btnOpenCopilot" aria-expanded="false" aria-label="Open EduNavika Learning Copilot">
        Ask Learning Copilot
      </button>
    </div>`;
  }

  const resp = copilotState.response;
  const contextBadge =
    ctx.contextLabel ||
    (ctx.topicId
      ? 'Topic Context'
      : ctx.chapterId
      ? 'Chapter Context'
      : ctx.sessionId
      ? 'Session Context'
      : 'General Curriculum');
  const isInsufficientEvidence =
    Boolean(resp?.abstention) || resp?.provider_status === 'INSUFFICIENT_APPROVED_EVIDENCE';
  const blockedDuringAssessment = Boolean(ctx.activeFormalAssessment);

  return `
  <aside class="card pad-lg mt-4 edu-fade-in" id="copilotDrawer" role="region" aria-label="EduNavika Grounded Learning Copilot"
    style="border-left:4px solid var(--indigo);background:var(--surface)">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px">
      <div>
        <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Grounded Curriculum Copilot · ${escapeHtml(
          contextBadge
        )}</div>
        <h4 class="h4" style="margin:2px 0">${escapeHtml(ctx.title)}</h4>
      </div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <span class="status-pill ${resp?.abstention ? 'pending' : 'ready'}">${escapeHtml(
          resp?.provider_status || 'DETERMINISTIC_GROUNDED'
        )}</span>
        <span class="status-pill unavailable">${escapeHtml(resp?.model_status || 'MODEL_UNAVAILABLE')}</span>
        <button type="button" class="btn btn-xs btn-outline" id="btnCloseCopilot" aria-expanded="true" aria-label="Close Copilot">Close (Esc)</button>
      </div>
    </div>

    ${
      blockedDuringAssessment
        ? `<div style="padding:10px 12px;border-radius:8px;background:var(--coral-50);border:1px solid var(--coral);color:#9B2C2C;font-size:12.5px;margin-bottom:10px">
             <strong>Active Scored Assessment:</strong> Learning Copilot is restricted during an active formal assessment to prevent answer leakage.
           </div>`
        : `
    <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">
      ${ctx.suggestions
        .map(
          (s) =>
            `<button type="button" class="btn btn-xs btn-outline" data-copilot-suggest="${escapeHtml(s)}">${escapeHtml(
              s
            )}</button>`
        )
        .join('')}
    </div>

    <div style="display:flex;gap:8px;align-items:center;margin-bottom:10px">
      <input id="copilotPromptInput" class="inp" style="flex:1" placeholder="Ask a concept or mistake question..."
        value="${escapeHtml(copilotState.prompt)}" aria-label="Learning Copilot prompt" />
      ${
        copilotState.loading
          ? `<button type="button" class="btn btn-sm btn-outline" id="btnCancelCopilot">Cancel</button>`
          : `<button type="button" class="btn btn-sm btn-primary" id="btnSendCopilot">Ask</button>`
      }
    </div>`
    }

    ${
      copilotState.error
        ? `<div class="tiny" role="alert" style="color:#b91c1c;margin-bottom:8px">${escapeHtml(copilotState.error)}</div>`
        : ''
    }

    ${
      resp
        ? `<div class="card pad" style="background:var(--surface-2,#f8fafc)">
            <div class="tiny" style="color:var(--text-3);margin-bottom:6px">
              Provider: <strong>${escapeHtml(resp.provider_status)}</strong> · Model Runtime: <strong>${escapeHtml(
                resp.model_status
              )}</strong>
            </div>
            ${
              isInsufficientEvidence
                ? `<div class="tiny" style="padding:8px 10px;border-radius:6px;background:var(--amber-50);color:#9A5B00;margin-bottom:8px">
                     <strong>Insufficient Approved Evidence:</strong> No fabricated explanation is shown. Only verified curriculum sources are cited.
                   </div>`
                : ''
            }
            <div style="font-size:13.5px;line-height:1.55;white-space:pre-line;margin-bottom:10px">${escapeHtml(
              resp.explanation
            )}</div>
            ${
              resp.sources.length > 0
                ? `<div class="tiny" style="margin-bottom:8px">
                    <strong>Approved Sources:</strong>
                    ${resp.sources
                      .map(
                        (src) =>
                          `<div style="margin-top:4px;padding:6px 8px;border:1px solid var(--border-2);border-radius:6px;background:#fff">
                            <strong>${escapeHtml(src.title)}</strong> (${escapeHtml(src.source_document)}${
                              src.source_page ? `, p.${src.source_page}` : ''
                            })
                          </div>`
                      )
                      .join('')}
                  </div>`
                : ''
            }
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
              ${resp.recommended_next_actions
                .map(
                  (act) =>
                    `<button type="button" class="btn btn-xs btn-outline" data-go="${escapeHtml(act.route)}">${escapeHtml(
                      act.label
                    )}</button>`
                )
                .join('')}
            </div>
          </div>`
        : ''
    }
  </aside>`;
}

export function bindCopilotWidgetEvents(defaultContext: CopilotContext, rerender: () => void): void {
  const btnOpen = document.getElementById('btnOpenCopilot');
  if (btnOpen) {
    btnOpen.onclick = () => openCopilotWithContext(defaultContext, rerender);
  }

  const btnClose = document.getElementById('btnCloseCopilot');
  if (btnClose) {
    btnClose.onclick = () => {
      if (copilotState.abortController) {
        copilotState.abortController.abort();
        copilotState.abortController = null;
      }
      copilotState.open = false;
      copilotState.loading = false;
      rerender();
    };
  }

  const inp = document.getElementById('copilotPromptInput') as HTMLInputElement | null;
  if (inp) {
    inp.oninput = () => {
      copilotState.prompt = inp.value;
    };
    inp.onkeydown = (ev) => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        document.getElementById('btnSendCopilot')?.click();
      } else if (ev.key === 'Escape') {
        document.getElementById('btnCloseCopilot')?.click();
      }
    };
  }

  document.querySelectorAll<HTMLButtonElement>('button[data-copilot-suggest]').forEach((btn) => {
    btn.onclick = () => {
      copilotState.prompt = btn.getAttribute('data-copilot-suggest') || '';
      const inputEl = document.getElementById('copilotPromptInput') as HTMLInputElement | null;
      if (inputEl) inputEl.value = copilotState.prompt;
    };
  });

  const btnCancel = document.getElementById('btnCancelCopilot');
  if (btnCancel) {
    btnCancel.onclick = () => {
      if (copilotState.abortController) {
        copilotState.abortController.abort();
        copilotState.abortController = null;
      }
      copilotState.loading = false;
      copilotState.error = 'Request cancelled.';
      rerender();
    };
  }

  const btnSend = document.getElementById('btnSendCopilot');
  if (btnSend) {
    btnSend.onclick = async () => {
      const ctx = copilotState.context || defaultContext;
      if (ctx.activeFormalAssessment) {
        copilotState.error = 'Copilot is disabled during active scored assessments.';
        rerender();
        return;
      }
      const q = (copilotState.prompt || '').trim();
      if (!q || copilotState.loading) return;

      const controller = new AbortController();
      copilotState.abortController = controller;
      copilotState.loading = true;
      copilotState.error = null;
      rerender();

      try {
        const res = await request<CopilotResponse>('/exams/copilot/ask', {
          method: 'POST',
          signal: controller.signal,
          body: JSON.stringify({
            prompt: q,
            topic_id: ctx.topicId,
            chapter_id: ctx.chapterId,
            session_id: ctx.sessionId,
            question_id: ctx.questionId,
          }),
        });
        copilotState.response = res;
      } catch (err: any) {
        if (err?.name !== 'AbortError') {
          copilotState.error = err?.message || 'Copilot request failed.';
        }
      } finally {
        copilotState.loading = false;
        copilotState.abortController = null;
        rerender();
      }
    };
  }
}
