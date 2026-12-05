// Student Five-Round Longitudinal Assessment Feature ("Knowledge Checkpoints") — Phase E.4

import {
  longitudinalService,
  CycleResponse,
  CycleReadinessResponse,
  LongitudinalTopicReadinessItem,
  RoundStartResponse,
  RoundSummaryResponse,
  StudentScheduleResponse,
  SelectionMode,
} from '../../services/longitudinalService';
import { escapeHtml } from '../../utils/sanitize';

declare const window: any;

const STORAGE_ACTIVE_CYCLE_ID = 'edunavika_longitudinal_active_cycle';
const STORAGE_IDEMPOTENCY_PREFIX = 'edunavika_longitudinal_idem_';
const memoryIdempotencyKeys: Record<string, string> = {};
let idemSeq = 0;

export interface LongitudinalUIState {
  loading: boolean;
  error: string | null;
  actionBusy: boolean;
  actionMessage: string | null;
  cycles: CycleResponse[];
  topics: LongitudinalTopicReadinessItem[];
  schedule: StudentScheduleResponse | null;
  activeCycle: CycleResponse | null;
  readiness: CycleReadinessResponse | null;
  activeRoundSession: RoundStartResponse | null;
  currentQuestionIdx: number;
  draftAnswers: Record<string, string>;
  itemStartMs: number;
  selectedTopicId: string;
  selectedMode: SelectionMode;
}

export const longitudinalState: LongitudinalUIState = {
  loading: false,
  error: null,
  actionBusy: false,
  actionMessage: null,
  cycles: [],
  topics: [],
  schedule: null,
  activeCycle: null,
  readiness: null,
  activeRoundSession: null,
  currentQuestionIdx: 0,
  draftAnswers: {},
  itemStartMs: Date.now(),
  selectedTopicId: '',
  selectedMode: 'STRICT_RESEARCH',
};

const ROUND_LABELS: Record<number, { title: string; subtitle: string }> = {
  1: { title: 'Round 1: Diagnostic Baseline', subtitle: 'Independent baseline check (hints disabled)' },
  2: { title: 'Round 2: Guided Practice', subtitle: 'Adaptive practice with explanations & hints' },
  3: { title: 'Round 3: Immediate Assessment', subtitle: 'Independent post-learning check' },
  4: { title: 'Round 4: Delayed Recall', subtitle: 'Scheduled retention check after delay window' },
  5: { title: 'Round 5: Consolidation', subtitle: 'Longer-term retention & stability follow-up' },
};

export function formatLocalDateTime(isoUtc: string | null | undefined): string {
  if (!isoUtc) return 'Pending schedule';
  const d = new Date(isoUtc);
  if (Number.isNaN(d.getTime())) return escapeHtml(isoUtc);
  return d.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function getOrCreateSubmitIdempotencyKey(cycleId: string, roundNumber: number): string {
  const storageKey = `${STORAGE_IDEMPOTENCY_PREFIX}${cycleId}_r${roundNumber}`;
  if (typeof sessionStorage !== 'undefined') {
    const existing = sessionStorage.getItem(storageKey);
    if (existing) return existing;
    idemSeq += 1;
    const fresh = `sub-${cycleId}-r${roundNumber}-${Date.now()}-${idemSeq}-${Math.random().toString(36).slice(2, 8)}`;
    sessionStorage.setItem(storageKey, fresh);
    return fresh;
  }
  if (memoryIdempotencyKeys[storageKey]) return memoryIdempotencyKeys[storageKey];
  idemSeq += 1;
  const fresh = `sub-${cycleId}-r${roundNumber}-${Date.now()}-${idemSeq}-${Math.random().toString(36).slice(2, 8)}`;
  memoryIdempotencyKeys[storageKey] = fresh;
  return fresh;
}

export function clearSubmitIdempotencyKey(cycleId: string, roundNumber: number): void {
  const storageKey = `${STORAGE_IDEMPOTENCY_PREFIX}${cycleId}_r${roundNumber}`;
  if (typeof sessionStorage !== 'undefined') {
    sessionStorage.removeItem(storageKey);
  }
  delete memoryIdempotencyKeys[storageKey];
}

export async function loadLongitudinalOverview(rerender?: () => void): Promise<void> {
  longitudinalState.loading = true;
  longitudinalState.error = null;
  if (rerender) rerender();

  try {
    const [cyclesResp, topicsResp, schedResp] = await Promise.all([
      longitudinalService.listCycles(),
      longitudinalService.listEligibleTopics(),
      longitudinalService.getSchedule(),
    ]);
    longitudinalState.cycles = cyclesResp.cycles || [];
    longitudinalState.topics = topicsResp.topics || [];
    longitudinalState.schedule = schedResp;

    if (!longitudinalState.selectedTopicId && longitudinalState.topics.length > 0) {
      longitudinalState.selectedTopicId = longitudinalState.topics[0].topic_id;
    }

    const savedCycleId =
      typeof sessionStorage !== 'undefined' ? sessionStorage.getItem(STORAGE_ACTIVE_CYCLE_ID) : null;
    const targetCycleId =
      longitudinalState.activeCycle?.cycle_id ||
      savedCycleId ||
      longitudinalState.cycles.find(
        c => !['COMPLETED', 'EXPIRED', 'WITHDRAWN'].includes(c.lifecycle_state)
      )?.cycle_id;

    if (targetCycleId) {
      await selectActiveCycle(targetCycleId, false);
    }
  } catch (err: any) {
    longitudinalState.error = err?.data?.detail || err?.message || 'Unable to load Knowledge Checkpoints.';
  } finally {
    longitudinalState.loading = false;
    if (rerender) rerender();
  }
}

export async function selectActiveCycle(cycleId: string, triggerRender = true): Promise<void> {
  if (typeof sessionStorage !== 'undefined') {
    sessionStorage.setItem(STORAGE_ACTIVE_CYCLE_ID, cycleId);
  }
  const [cycle, readiness] = await Promise.all([
    longitudinalService.getCycleStatus(cycleId),
    longitudinalService.getCycleReadiness(cycleId),
  ]);
  longitudinalState.activeCycle = cycle;
  longitudinalState.readiness = readiness;

  // Recover any server-side IN_PROGRESS/INTERRUPTED formal round automatically after refresh
  const inProgressRound = cycle.rounds.find(
    r => r.round_number !== 2 && (r.lifecycle_state === 'IN_PROGRESS' || r.lifecycle_state === 'INTERRUPTED')
  );
  if (inProgressRound) {
    const started = await longitudinalService.startRound(cycle.cycle_id, inProgressRound.round_number);
    longitudinalState.activeRoundSession = started;
    longitudinalState.draftAnswers = {};
    for (const item of started.items) {
      if (item.selected_option) {
        longitudinalState.draftAnswers[item.question_id] = item.selected_option;
      }
    }
    longitudinalState.currentQuestionIdx = 0;
    longitudinalState.itemStartMs = Date.now();
  } else {
    longitudinalState.activeRoundSession = null;
  }

  if (triggerRender && typeof window !== 'undefined' && typeof window.renderCurrentView === 'function') {
    window.renderCurrentView();
  }
}

function renderRoundStatusBadge(r: RoundSummaryResponse): string {
  if (r.lifecycle_state === 'COMPLETED') {
    const pct = r.normalized_score !== null ? `${Math.round(r.normalized_score * 100)}%` : 'Done';
    return `<span class="badge badge-green">Completed (${pct})</span>`;
  }
  if (r.lifecycle_state === 'EXPIRED' || r.observation_validity === 'CENSORED_MISSING') {
    return `<span class="badge badge-muted">Window missed (not a zero score)</span>`;
  }
  if (r.lifecycle_state === 'IN_PROGRESS' || r.lifecycle_state === 'INTERRUPTED') {
    return `<span class="badge badge-amber">In Progress — Resume</span>`;
  }
  if (r.lifecycle_state === 'AVAILABLE') {
    return `<span class="badge badge-blue">Available</span>`;
  }
  return `<span class="badge badge-muted">Locked</span>`;
}

export function renderKnowledgeCheckpointsCard(): string {
  const s = longitudinalState;
  const activeCycles = s.cycles.filter(c => !['COMPLETED', 'EXPIRED', 'WITHDRAWN'].includes(c.lifecycle_state));
  const selectedTopic = s.topics.find(t => t.topic_id === s.selectedTopicId) || s.topics[0] || null;
  const topicTitleById: Record<string, string> = {};
  for (const t of s.topics) topicTitleById[t.topic_id] = t.topic_title;

  return `
    <div class="card" id="knowledge-checkpoints-section" style="margin-top: 20px;">
      <div class="card-header" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
        <div>
          <h3 class="card-title" style="margin:0;">Knowledge Checkpoints (5-Round Longitudinal Learning)</h3>
          <p style="margin:4px 0 0;font-size:13px;color:var(--text-secondary,#64748b);">
            Track initial baseline, guided learning, immediate check, and delayed retention. Ordinary learning remains available without research consent.
          </p>
        </div>
        <button class="btn btn-secondary btn-sm" id="kc-open-workspace-btn" onclick="window.navigate('student/checkpoints')">
          Open Full Checkpoints
        </button>
      </div>

      ${s.loading ? `<div style="padding:16px;color:var(--text-secondary,#64748b);">Loading longitudinal checkpoints...</div>` : ''}
      ${s.error ? `<div class="alert alert-danger" style="margin-top:12px;padding:12px;border-radius:8px;background:#fef2f2;color:#991b1b;">${escapeHtml(s.error)}</div>` : ''}
      ${s.actionMessage ? `<div class="alert alert-info" style="margin-top:12px;padding:12px;border-radius:8px;background:#eff6ff;color:#1e40af;">${escapeHtml(s.actionMessage)}</div>` : ''}

      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px;margin-top:16px;">
        <div style="padding:14px;border:1px solid var(--border,#e2e8f0);border-radius:10px;">
          <h4 style="margin:0 0 10px;font-size:14px;">Active Checkpoints (${activeCycles.length})</h4>
          ${
            activeCycles.length === 0
              ? `<p style="font-size:13px;color:var(--text-secondary,#64748b);margin:0;">No active cycles yet. Start a topic checkpoint to track delayed recall.</p>`
              : activeCycles
                  .map(c => {
                    const completedCount = c.rounds.filter(r => r.lifecycle_state === 'COMPLETED').length;
                    const tName = topicTitleById[c.topic_id] || c.topic_id;
                    return `
                      <div style="padding:10px;border:1px solid var(--border,#e2e8f0);border-radius:8px;margin-bottom:8px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                          <strong>${escapeHtml(tName)}</strong>
                          <span class="badge badge-blue">Round ${c.current_round}/5</span>
                        </div>
                        <div style="font-size:12px;color:var(--text-secondary,#64748b);margin:4px 0 8px;">
                          Completed rounds: ${completedCount}/5 · Status: ${escapeHtml(c.lifecycle_state)}
                        </div>
                        <button class="btn btn-primary btn-sm kc-resume-cycle-btn" data-cycle-id="${escapeHtml(c.cycle_id)}">
                          Resume Assessment
                        </button>
                      </div>
                    `;
                  })
                  .join('')
          }
        </div>

        <div style="padding:14px;border:1px solid var(--border,#e2e8f0);border-radius:10px;">
          <h4 style="margin:0 0 10px;font-size:14px;">Start New Topic Checkpoint</h4>
          ${
            s.topics.length === 0
              ? `<p style="font-size:13px;color:var(--text-secondary,#64748b);margin:0;">No eligible curriculum topics available.</p>`
              : `
                <label for="kc-topic-select" style="display:block;font-size:12px;font-weight:600;margin-bottom:4px;">Eligible Topic</label>
                <select id="kc-topic-select" class="input" style="width:100%;margin-bottom:10px;">
                  ${s.topics
                    .map(
                      t =>
                        `<option value="${escapeHtml(t.topic_id)}" ${
                          selectedTopic?.topic_id === t.topic_id ? 'selected' : ''
                        }>${escapeHtml(t.subject_name)} — ${escapeHtml(t.topic_title)} (${t.unseen_question_count} unseen)</option>`
                    )
                    .join('')}
                </select>

                <label for="kc-mode-select" style="display:block;font-size:12px;font-weight:600;margin-bottom:4px;">Assessment Mode</label>
                <select id="kc-mode-select" class="input" style="width:100%;margin-bottom:10px;">
                  <option value="STRICT_RESEARCH" ${s.selectedMode === 'STRICT_RESEARCH' ? 'selected' : ''}>STRICT_RESEARCH (Disjoint unseen items)</option>
                  <option value="LEARNING_PRACTICE" ${s.selectedMode === 'LEARNING_PRACTICE' ? 'selected' : ''}>LEARNING_PRACTICE (Controlled practice fallback)</option>
                </select>

                ${
                  selectedTopic && s.selectedMode === 'STRICT_RESEARCH' && !selectedTopic.strict_research_eligible
                    ? `<div id="kc-strict-warning" style="font-size:12px;padding:8px;border-radius:6px;background:#fffbeb;color:#92400e;margin-bottom:10px;">
                         <strong>Strict Research Unavailable:</strong> ${escapeHtml(selectedTopic.strict_research_reason)}. You may explicitly switch to Learning Practice mode.
                       </div>`
                    : ''
                }

                <button id="kc-start-cycle-btn" class="btn btn-primary btn-sm" ${s.actionBusy ? 'disabled' : ''}>
                  ${s.actionBusy ? 'Starting...' : 'Create or Resume Cycle'}
                </button>
              `
          }
        </div>
      </div>
    </div>
  `;
}

export function renderLongitudinalScheduleCard(): string {
  const sched = longitudinalState.schedule;
  const upcoming = sched?.upcoming_rounds || [];
  return `
    <div class="card" id="longitudinal-schedule-section" style="margin-top:20px;">
      <div class="card-header">
        <h3 class="card-title" style="margin:0;">Protocol-Scheduled Recall Checkpoints</h3>
        <p style="margin:4px 0 0;font-size:13px;color:var(--text-secondary,#64748b);">
          Distinct from rule-based revision recommendations. Future ML-based forgetting probabilities and predicted forgetting dates are not yet available.
        </p>
      </div>
      ${
        upcoming.length === 0
          ? `<p style="font-size:13px;color:var(--text-secondary,#64748b);margin:12px 0 0;">No upcoming protocol-scheduled recall rounds.</p>`
          : `<div style="display:flex;flex-direction:column;gap:8px;margin-top:12px;">
              ${upcoming
                .map(
                  u => `
                  <div style="display:flex;justify-content:space-between;align-items:center;padding:10px;border:1px solid var(--border,#e2e8f0);border-radius:8px;flex-wrap:wrap;gap:8px;">
                    <div>
                      <strong>Round ${u.round_number} (${escapeHtml(u.round_type)})</strong>
                      <div style="font-size:12px;color:var(--text-secondary,#64748b);">
                        Opens: ${escapeHtml(formatLocalDateTime(u.available_at))} · Expires: ${escapeHtml(formatLocalDateTime(u.expires_at))}
                      </div>
                    </div>
                    <button class="btn btn-secondary btn-sm kc-resume-cycle-btn" data-cycle-id="${escapeHtml(u.cycle_id)}">Open</button>
                  </div>
                `
                )
                .join('')}
            </div>`
      }
    </div>
  `;
}

function renderActiveRoundRunner(roundSession: RoundStartResponse): string {
  const items = roundSession.items;
  const idx = Math.max(0, Math.min(longitudinalState.currentQuestionIdx, items.length - 1));
  const current = items[idx];
  const answeredCount = items.filter(i => Boolean(longitudinalState.draftAnswers[i.question_id])).length;
  const currentAnswer = longitudinalState.draftAnswers[current.question_id] || '';
  const options = [
    { key: 'A', text: current.content.option_a },
    { key: 'B', text: current.content.option_b },
    { key: 'C', text: current.content.option_c },
    { key: 'D', text: current.content.option_d },
  ];

  return `
    <div class="card" id="kc-round-runner" style="margin-top:16px;border:2px solid var(--primary,#2563eb);">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px;">
        <div>
          <h3 style="margin:0;">${escapeHtml(ROUND_LABELS[roundSession.round_number]?.title || roundSession.round_type)}</h3>
          <div style="font-size:12px;color:var(--text-secondary,#64748b);">
            Hints disabled · Answers withheld until submission · Answered ${answeredCount}/${items.length}
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          ${items
            .map((it, i) => {
              const isDone = Boolean(longitudinalState.draftAnswers[it.question_id]);
              const isCur = i === idx;
              return `<button class="btn btn-sm kc-nav-q-btn ${isCur ? 'btn-primary' : isDone ? 'btn-secondary' : ''}" data-q-idx="${i}" aria-label="Question ${i + 1}">${i + 1}</button>`;
            })
            .join('')}
        </div>
      </div>

      <div style="padding:14px;background:var(--surface-muted,#f8fafc);border-radius:8px;margin-bottom:14px;">
        <div style="font-size:12px;color:var(--text-secondary,#64748b);margin-bottom:6px;">Question ${idx + 1} of ${items.length}</div>
        <div style="font-size:15px;font-weight:600;margin-bottom:12px;">${escapeHtml(current.content.question_text)}</div>
        <div role="radiogroup" aria-label="Answer options" style="display:flex;flex-direction:column;gap:8px;">
          ${options
            .map(
              opt => `
              <label style="display:flex;align-items:center;gap:10px;padding:10px;border:1px solid var(--border,#cbd5e1);border-radius:8px;cursor:pointer;background:#fff;">
                <input type="radio" name="kc-q-${escapeHtml(current.question_id)}" value="${opt.key}" class="kc-option-radio" data-qid="${escapeHtml(current.question_id)}" ${currentAnswer === opt.key ? 'checked' : ''} />
                <span><strong>${opt.key}.</strong> ${escapeHtml(opt.text)}</span>
              </label>
            `
            )
            .join('')}
        </div>
      </div>

      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <div style="display:flex;gap:8px;">
          <button class="btn btn-secondary btn-sm" id="kc-prev-q-btn" ${idx === 0 ? 'disabled' : ''}>Previous</button>
          <button class="btn btn-secondary btn-sm" id="kc-next-q-btn" ${idx >= items.length - 1 ? 'disabled' : ''}>Next</button>
        </div>
        <div style="display:flex;gap:8px;">
          <button class="btn btn-secondary btn-sm" id="kc-save-q-btn" ${!currentAnswer || longitudinalState.actionBusy ? 'disabled' : ''}>Save Response</button>
          <button class="btn btn-primary btn-sm" id="kc-submit-round-btn" ${longitudinalState.actionBusy ? 'disabled' : ''}>
            ${longitudinalState.actionBusy ? 'Submitting...' : `Submit Round ${roundSession.round_number}`}
          </button>
        </div>
      </div>
    </div>
  `;
}

export function studentCheckpoints(): string {
  const s = longitudinalState;
  const cycle = s.activeCycle;
  const readiness = s.readiness;
  const availableSet = new Set(readiness?.available_rounds || []);

  return `
    <div class="page-content">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:16px;">
        <div>
          <h2 style="margin:0;">Knowledge Checkpoints</h2>
          <p style="margin:4px 0 0;font-size:13px;color:var(--text-secondary,#64748b);">
            Five-round longitudinal workflow. Descriptive results only — ML retention probabilities remain unavailable until Phase G.
          </p>
        </div>
        <button class="btn btn-secondary btn-sm" onclick="window.navigate('student/dashboard')">Back to Dashboard</button>
      </div>

      ${renderKnowledgeCheckpointsCard()}

      ${
        cycle
          ? `
            <div class="card" id="kc-active-cycle-detail" style="margin-top:20px;">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
                <div>
                  <h3 style="margin:0;">Active Cycle (${escapeHtml(cycle.lifecycle_state)})</h3>
                  <div style="font-size:12px;color:var(--text-secondary,#64748b);">
                    Current Round: ${cycle.current_round}/5 ·
                    ${cycle.research_eligible === true ? 'R3 provisional threshold met (design rule, not proven mastery)' : cycle.research_eligible === false ? 'Learning-only / below provisional R3 threshold' : 'R3 pending'}
                  </div>
                </div>
                ${
                  !['COMPLETED', 'EXPIRED', 'WITHDRAWN'].includes(cycle.lifecycle_state)
                    ? `<button class="btn btn-secondary btn-sm" id="kc-withdraw-cycle-btn" data-cycle-id="${escapeHtml(cycle.cycle_id)}">Withdraw Cycle</button>`
                    : ''
                }
              </div>

              <div style="display:flex;flex-direction:column;gap:10px;margin-top:14px;">
                ${cycle.rounds
                  .map(r => {
                    const meta = ROUND_LABELS[r.round_number] || { title: `Round ${r.round_number}`, subtitle: r.round_type };
                    const canStart = availableSet.has(r.round_number);
                    const isR2 = r.round_number === 2;
                    return `
                      <div style="padding:12px;border:1px solid var(--border,#e2e8f0);border-radius:8px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
                        <div>
                          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                            <strong>${escapeHtml(meta.title)}</strong>
                            ${renderRoundStatusBadge(r)}
                          </div>
                          <div style="font-size:12px;color:var(--text-secondary,#64748b);margin-top:4px;">
                            ${escapeHtml(meta.subtitle)}
                            ${r.available_at ? ` · Available: ${escapeHtml(formatLocalDateTime(r.available_at))}` : ''}
                            ${r.expires_at ? ` · Expires: ${escapeHtml(formatLocalDateTime(r.expires_at))}` : ''}
                            ${r.round_number === 5 && r.r4_retrieval_occurred === false ? ' · Missed R4 follow-up permitted' : ''}
                            ${r.round_number >= 4 && (r.intervening_practice_count > 0 || r.intervening_revision_count > 0) ? ` · Intervening practice/revision: ${r.intervening_practice_count + r.intervening_revision_count}` : ''}
                          </div>
                        </div>
                        <div style="display:flex;gap:8px;">
                          ${
                            isR2 && r.lifecycle_state !== 'COMPLETED' && cycle.rounds[0]?.lifecycle_state === 'COMPLETED'
                              ? `<button class="btn btn-secondary btn-sm" id="kc-go-r2-practice-btn" data-topic-id="${escapeHtml(cycle.topic_id)}">Practice Topic</button>
                                 <button class="btn btn-primary btn-sm" id="kc-complete-r2-btn" data-cycle-id="${escapeHtml(cycle.cycle_id)}">Complete Guided Practice</button>`
                              : !isR2 && canStart
                                ? `<button class="btn btn-primary btn-sm kc-start-round-btn" data-cycle-id="${escapeHtml(cycle.cycle_id)}" data-round-number="${r.round_number}">
                                     ${r.lifecycle_state === 'IN_PROGRESS' || r.lifecycle_state === 'INTERRUPTED' ? `Resume Round ${r.round_number}` : `Start Round ${r.round_number}`}
                                   </button>`
                                : ''
                          }
                        </div>
                      </div>
                    `;
                  })
                  .join('')}
              </div>
            </div>
          `
          : ''
      }

      ${cycle && s.activeRoundSession ? renderActiveRoundRunner(s.activeRoundSession) : ''}
    </div>
  `;
}

export function bindLongitudinalEvents(rerender: () => void): void {
  const topicSel = document.getElementById('kc-topic-select') as HTMLSelectElement | null;
  if (topicSel) {
    topicSel.onchange = () => {
      longitudinalState.selectedTopicId = topicSel.value;
      rerender();
    };
  }

  const modeSel = document.getElementById('kc-mode-select') as HTMLSelectElement | null;
  if (modeSel) {
    modeSel.onchange = () => {
      longitudinalState.selectedMode = modeSel.value as SelectionMode;
      rerender();
    };
  }

  const startBtn = document.getElementById('kc-start-cycle-btn');
  if (startBtn) {
    startBtn.onclick = async () => {
      if (!longitudinalState.selectedTopicId || longitudinalState.actionBusy) return;
      longitudinalState.actionBusy = true;
      longitudinalState.error = null;
      longitudinalState.actionMessage = null;
      rerender();
      try {
        const c = await longitudinalService.createOrResumeCycle({
          topic_id: longitudinalState.selectedTopicId,
          selection_mode: longitudinalState.selectedMode,
          resume_if_exists: true,
        });
        await selectActiveCycle(c.cycle_id, false);
        await loadLongitudinalOverview();
        if (typeof window !== 'undefined' && typeof window.navigate === 'function') {
          window.navigate('student/checkpoints');
        }
      } catch (err: any) {
        longitudinalState.error = err?.data?.detail || err?.message || 'Unable to start checkpoint cycle.';
      } finally {
        longitudinalState.actionBusy = false;
        rerender();
      }
    };
  }

  document.querySelectorAll('.kc-resume-cycle-btn').forEach(btn => {
    (btn as HTMLElement).onclick = async () => {
      const cid = btn.getAttribute('data-cycle-id');
      if (!cid) return;
      longitudinalState.error = null;
      await selectActiveCycle(cid, false);
      if (typeof window !== 'undefined' && typeof window.navigate === 'function') {
        window.navigate('student/checkpoints');
      } else {
        rerender();
      }
    };
  });

  document.querySelectorAll('.kc-start-round-btn').forEach(btn => {
    (btn as HTMLElement).onclick = async () => {
      if (longitudinalState.actionBusy) return;
      const cid = btn.getAttribute('data-cycle-id');
      const rNum = Number(btn.getAttribute('data-round-number'));
      if (!cid || !rNum) return;
      longitudinalState.actionBusy = true;
      longitudinalState.error = null;
      longitudinalState.actionMessage = null;
      rerender();
      try {
        const started = await longitudinalService.startRound(cid, rNum);
        longitudinalState.activeRoundSession = started;
        longitudinalState.draftAnswers = {};
        for (const it of started.items) {
          if (it.selected_option) longitudinalState.draftAnswers[it.question_id] = it.selected_option;
        }
        longitudinalState.currentQuestionIdx = 0;
        longitudinalState.itemStartMs = Date.now();
      } catch (err: any) {
        longitudinalState.error = err?.data?.detail || err?.message || `Unable to start Round ${rNum}.`;
      } finally {
        longitudinalState.actionBusy = false;
        rerender();
      }
    };
  });

  const goR2Btn = document.getElementById('kc-go-r2-practice-btn');
  if (goR2Btn) {
    goR2Btn.onclick = () => {
      const tid = goR2Btn.getAttribute('data-topic-id');
      if (tid && typeof window !== 'undefined' && typeof window.loadAdaptivePractice === 'function') {
        window.loadAdaptivePractice(tid);
      }
    };
  }

  const completeR2Btn = document.getElementById('kc-complete-r2-btn');
  if (completeR2Btn) {
    completeR2Btn.onclick = async () => {
      if (longitudinalState.actionBusy) return;
      const cid = completeR2Btn.getAttribute('data-cycle-id');
      if (!cid) return;
      longitudinalState.actionBusy = true;
      longitudinalState.error = null;
      rerender();
      try {
        await longitudinalService.completeGuidedPractice(cid);
        longitudinalState.actionMessage = 'Round 2 guided practice verified. Round 3 is now unlocked.';
        await selectActiveCycle(cid, false);
      } catch (err: any) {
        longitudinalState.error = err?.data?.detail || err?.message || 'R2 practice criteria not yet met.';
      } finally {
        longitudinalState.actionBusy = false;
        rerender();
      }
    };
  }

  const withdrawBtn = document.getElementById('kc-withdraw-cycle-btn');
  if (withdrawBtn) {
    withdrawBtn.onclick = async () => {
      if (longitudinalState.actionBusy) return;
      const cid = withdrawBtn.getAttribute('data-cycle-id');
      if (!cid) return;
      longitudinalState.actionBusy = true;
      longitudinalState.error = null;
      rerender();
      try {
        await longitudinalService.withdrawCycle(cid, 'Student withdrew via checkpoints UI');
        longitudinalState.activeRoundSession = null;
        longitudinalState.actionMessage = 'Cycle withdrawn.';
        await loadLongitudinalOverview();
      } catch (err: any) {
        longitudinalState.error = err?.data?.detail || err?.message || 'Unable to withdraw cycle.';
      } finally {
        longitudinalState.actionBusy = false;
        rerender();
      }
    };
  }

  document.querySelectorAll('.kc-option-radio').forEach(el => {
    (el as HTMLInputElement).onchange = () => {
      const qid = el.getAttribute('data-qid');
      if (qid) {
        longitudinalState.draftAnswers[qid] = (el as HTMLInputElement).value;
        const saveBtn = document.getElementById('kc-save-q-btn') as HTMLButtonElement | null;
        if (saveBtn) saveBtn.disabled = false;
      }
    };
  });

  document.querySelectorAll('.kc-nav-q-btn').forEach(btn => {
    (btn as HTMLElement).onclick = () => {
      longitudinalState.currentQuestionIdx = Number(btn.getAttribute('data-q-idx') || 0);
      longitudinalState.itemStartMs = Date.now();
      rerender();
    };
  });

  const prevBtn = document.getElementById('kc-prev-q-btn');
  if (prevBtn) {
    prevBtn.onclick = () => {
      longitudinalState.currentQuestionIdx = Math.max(0, longitudinalState.currentQuestionIdx - 1);
      longitudinalState.itemStartMs = Date.now();
      rerender();
    };
  }

  const nextBtn = document.getElementById('kc-next-q-btn');
  if (nextBtn && longitudinalState.activeRoundSession) {
    nextBtn.onclick = () => {
      longitudinalState.currentQuestionIdx = Math.min(
        longitudinalState.activeRoundSession!.items.length - 1,
        longitudinalState.currentQuestionIdx + 1
      );
      longitudinalState.itemStartMs = Date.now();
      rerender();
    };
  }

  const saveBtn = document.getElementById('kc-save-q-btn');
  if (saveBtn && longitudinalState.activeRoundSession) {
    saveBtn.onclick = async () => {
      const session = longitudinalState.activeRoundSession!;
      const item = session.items[longitudinalState.currentQuestionIdx];
      const opt = longitudinalState.draftAnswers[item.question_id];
      if (!opt || longitudinalState.actionBusy) return;
      longitudinalState.actionBusy = true;
      longitudinalState.error = null;
      rerender();
      try {
        await longitudinalService.saveResponse(session.cycle_id, session.round_number, {
          question_id: item.question_id,
          selected_option: opt,
          response_time_ms: Math.max(0, Date.now() - longitudinalState.itemStartMs),
        });
        longitudinalState.actionMessage = `Saved response for Question ${longitudinalState.currentQuestionIdx + 1}.`;
      } catch (err: any) {
        longitudinalState.error = err?.data?.detail || err?.message || 'Unable to save response.';
      } finally {
        longitudinalState.actionBusy = false;
        rerender();
      }
    };
  }

  const submitBtn = document.getElementById('kc-submit-round-btn');
  if (submitBtn && longitudinalState.activeRoundSession) {
    submitBtn.onclick = async () => {
      const session = longitudinalState.activeRoundSession!;
      if (longitudinalState.actionBusy) return;
      longitudinalState.actionBusy = true;
      longitudinalState.error = null;
      rerender();
      try {
        const responses = session.items
          .filter(it => Boolean(longitudinalState.draftAnswers[it.question_id]))
          .map(it => ({
            question_id: it.question_id,
            selected_option: longitudinalState.draftAnswers[it.question_id],
            response_time_ms: Math.max(0, Date.now() - longitudinalState.itemStartMs),
          }));
        const idemKey = getOrCreateSubmitIdempotencyKey(session.cycle_id, session.round_number);
        const summary = await longitudinalService.submitRound(session.cycle_id, session.round_number, {
          responses,
          idempotency_key: idemKey,
        });
        clearSubmitIdempotencyKey(session.cycle_id, session.round_number);
        longitudinalState.activeRoundSession = null;
        const pct = summary.normalized_score !== null ? Math.round(summary.normalized_score * 100) : 0;
        longitudinalState.actionMessage = `Round ${session.round_number} submitted. Observed score: ${pct}% (${summary.correct_count}/${summary.expected_item_count}).`;
        await selectActiveCycle(session.cycle_id, false);
        await loadLongitudinalOverview();
      } catch (err: any) {
        longitudinalState.error = err?.data?.detail || err?.message || 'Unable to submit round.';
      } finally {
        longitudinalState.actionBusy = false;
        rerender();
      }
    };
  }
}
