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
  answer_state?: string;
  retrieval_mode_used?: string;
  fallback_triggered?: boolean;
  retry_eligible?: boolean;
  question_route?: string;
  exact_math_result?: string | null;
  math_verification_state?: string;
  math_steps?: string[];
  math_units?: string | null;
  math_assumptions?: string[];
  formula_verification_status?: string | null;
  llm_used?: boolean;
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
  copied: boolean;
  response: CopilotResponse | null;
  context: CopilotContext | null;
  abortController: AbortController | null;
} = {
  open: false,
  loading: false,
  error: null,
  prompt: '',
  copied: false,
  response: null,
  context: null,
  abortController: null,
};

export function resetCopilotCache(): void {
  if (copilotState.abortController) {
    copilotState.abortController.abort();
    copilotState.abortController = null;
  }
  copilotState.open = false;
  copilotState.loading = false;
  copilotState.error = null;
  copilotState.prompt = '';
  copilotState.copied = false;
  copilotState.response = null;
  copilotState.context = null;
}

export function formatSafeTutorMarkdown(rawText: string): string {
  const escaped = escapeHtml(String(rawText || '').trim());
  if (!escaped) return '';
  return escaped
    .replace(/\$\$([\s\S]+?)\$\$/g, (_m, expr) => `<code class="ai-math-block">${expr.trim()}</code>`)
    .replace(/\$([^$\n]{1,160}?)\$/g, (_m, expr) => `<code class="ai-math-inline">${expr.trim()}</code>`)
    .replace(/\*\*([^*]+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br />');
}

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
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap" data-provider-status="${escapeHtml(
        resp?.provider_status || 'DETERMINISTIC_GROUNDED'
      )}" data-model-status="${escapeHtml(resp?.model_status || 'MODEL_UNAVAILABLE')}" data-answer-state="${escapeHtml(
        resp?.answer_state || ''
      )}">
        <span class="status-pill ${resp?.abstention || resp?.fallback_triggered ? 'pending' : 'ready'}">${escapeHtml(
          resp?.answer_state === 'RESOURCE_LIMITED'
            ? 'Resource Limited'
            : resp?.answer_state === 'GENERATION_TIMEOUT'
            ? 'Timed Out'
            : resp?.abstention
            ? 'Limited Evidence'
            : resp?.fallback_triggered
            ? 'Fallback Sources'
            : 'Textbook-Grounded'
        )}</span>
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

    <div class="ai-composer-row" style="margin-bottom:10px">
      <textarea id="copilotPromptInput" class="inp ai-composer-input" rows="2" maxlength="500"
        placeholder="Ask a question about this topic..." aria-label="Learning Copilot prompt">${escapeHtml(copilotState.prompt)}</textarea>
      ${
        copilotState.loading
          ? `<button type="button" class="btn btn-sm btn-outline" id="btnCancelCopilot">Cancel</button>`
          : `<button type="button" class="btn btn-sm btn-primary" id="btnSendCopilot" style="min-height:44px">Ask</button>`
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
        ? `<div class="ai-response-card">
            <details class="tiny mb-2" style="color:var(--text-3)">
              <summary style="cursor:pointer">Source mode details</summary>
              <div style="margin-top:4px">Provider: <strong>${escapeHtml(resp.provider_status)}</strong> · Model Runtime: <strong>${escapeHtml(
                resp.model_status
              )}</strong></div>
            </details>
            ${
              isInsufficientEvidence
                ? `<div class="ai-abstention-notice">
                     I couldn't find enough verified learning material for this question. Try asking about another topic or opening an available lesson.
                   </div>`
                : ''
            }
            <div style="font-size:13.5px;line-height:1.6;margin-bottom:10px">${formatSafeTutorMarkdown(
              resp.explanation
            )}</div>
            ${
              resp.exact_math_result
                ? `<div class="tiny" style="padding:8px 10px;border-radius:8px;background:var(--surface-2, #f8fafc);border:1px solid var(--border, #e2e8f0);margin-bottom:10px">
                    <div><strong>Verified Math Result:</strong> <code>${escapeHtml(resp.exact_math_result)}</code>${
                      resp.math_units ? ` <span>${escapeHtml(resp.math_units)}</span>` : ''
                    }</div>
                    <div>Route: <strong>${escapeHtml(resp.question_route || '')}</strong> · Status: <strong>${escapeHtml(
                      resp.math_verification_state || ''
                    )}</strong> · LLM Used: <strong>${resp.llm_used ? 'Yes' : 'No (Deterministic)'}</strong></div>
                    ${
                      resp.formula_verification_status
                        ? `<div>Formula Review: <strong>${escapeHtml(resp.formula_verification_status)}</strong></div>`
                        : ''
                    }
                    ${
                      resp.math_steps && resp.math_steps.length > 0
                        ? `<ul style="margin:4px 0 0 16px;padding:0">${resp.math_steps
                            .map((st) => `<li>${escapeHtml(st)}</li>`)
                            .join('')}</ul>`
                        : ''
                    }
                  </div>`
                : ''
            }
            ${
              resp.sources.length > 0
                ? `<div class="tiny" style="margin-bottom:8px">
                    <strong>Textbook References:</strong>
                    ${resp.sources
                      .map(
                        (src) =>
                          `<div class="ai-source-item">
                            <strong>${escapeHtml(src.title)}</strong> (${escapeHtml(src.source_document)}${
                              src.source_page ? `, p.${src.source_page}` : ''
                            })${src.excerpt ? `<div class="tiny muted" style="margin-top:2px">${escapeHtml(src.excerpt)}</div>` : ''}
                          </div>`
                      )
                      .join('')}
                  </div>`
                : ''
            }
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">
              <button type="button" class="btn btn-xs btn-outline" id="btnCopyCopilot">${
                copilotState.copied ? 'Copied' : 'Copy Explanation'
              }</button>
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

  const inp = document.getElementById('copilotPromptInput') as HTMLTextAreaElement | null;
  if (inp) {
    inp.oninput = () => {
      copilotState.prompt = inp.value;
    };
    inp.onkeydown = (ev) => {
      if (ev.key === 'Enter' && !ev.shiftKey) {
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
      const inputEl = document.getElementById('copilotPromptInput') as HTMLTextAreaElement | null;
      if (inputEl) inputEl.value = copilotState.prompt;
    };
  });

  const btnCopy = document.getElementById('btnCopyCopilot');
  if (btnCopy && copilotState.response) {
    btnCopy.onclick = async () => {
      try {
        if (navigator?.clipboard?.writeText) {
          await navigator.clipboard.writeText(copilotState.response?.explanation || '');
        }
        copilotState.copied = true;
        rerender();
      } catch {
        // clipboard unavailable in non-secure context
      }
    };
  }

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
        copilotState.copied = false;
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
