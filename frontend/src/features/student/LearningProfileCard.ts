// EI-5D — Unified Student Learning Profile Card (Read-Only API Integration)
// Fetches GET /api/v1/students/me/learning-profile with subject/topic filters.
// Strictly distinguishes Observed Metrics, Heuristic Estimates, and NOT_READY ML Predictions.

import { request } from '../../services/api';
import { escapeHtml } from '../../utils/sanitize';
import {
  renderAdaptivePracticeSection,
  bindAdaptivePracticeEvents,
  resetAdaptivePracticeCardCache,
} from './AdaptivePracticeCard';
import { resetPyqWorkspaceCache } from './PyqWorkspace';

export interface LearningProfileTopic {
  topic_id: string;
  topic_title: string;
  chapter_id: string | null;
  chapter_title: string | null;
  subject_id: string | null;
  subject_name: string | null;
  subject_code: string | null;
  observed_behaviour: {
    accuracy_percent: number | null;
    recent_accuracy_percent: number | null;
    ewma_accuracy: number | null;
    accuracy_trend: number | null;
    mean_response_time_ms: number | null;
    median_response_time_ms: number | null;
    std_response_time_ms: number | null;
    latency_winsorized_count: number;
    latency_cap_ms: number;
    mean_practice_gap_days: number | null;
    practice_consistency_cv: number | null;
    hint_telemetry_available: boolean;
    hint_count: number | null;
    hint_rate: number | null;
    repeated_mistake_count: number | null;
    mistake_resolution_rate: number | null;
  };
  evidence_status: {
    skill_evidence_tier: string;
    tier_is_provisional_sample_count: boolean;
    total_events_count: number;
    evaluative_events_count: number;
    unlinked_answer_rows_count: number;
    future_events_excluded_count: number;
    observation_window_start_utc: string | null;
    observation_window_end_utc: string | null;
    missing_data_indicators: Record<string, boolean>;
  };
  estimated_mastery: {
    mastery_level: string;
    retention_risk: string;
    trend_label: string;
    learning_pace: number | null;
    current_difficulty: string | null;
    concept_mastery_status: string;
  };
  longitudinal_state: {
    has_cycle: boolean;
    cycle_id: string | null;
    protocol_version: string | null;
    rounds_completed: number[];
    r3_to_r4_retention_delta_observed: number | null;
    r3_to_r4_note: string;
    intervening_practice_count: number;
    intervening_revision_count: number;
    retention_classification: string;
  };
  forgetting_forecast: {
    status: string;
    probability: number | null;
    reason: string;
  };
}

export interface LearningProfileResponse {
  student_id: string;
  as_of_utc: string;
  research_contract_version: string;
  research_feature_count: number;
  topic_count: number;
  forgetting_forecast_global: {
    status: string;
    probability: number | null;
    reason: string;
  };
  topics: LearningProfileTopic[];
}

export const learningProfileState = {
  loading: false,
  loaded: false,
  error: null as string | null,
  data: null as LearningProfileResponse | null,
  subjectFilter: '',
  topicFilter: '',
};

let lpEpoch = 0;

export function resetLearningProfileCache(): void {
  lpEpoch += 1;
  learningProfileState.loading = false;
  learningProfileState.loaded = false;
  learningProfileState.error = null;
  learningProfileState.data = null;
  learningProfileState.subjectFilter = '';
  learningProfileState.topicFilter = '';
  resetAdaptivePracticeCardCache();
  resetPyqWorkspaceCache();
}

export async function loadLearningProfile(force = false): Promise<void> {
  if (learningProfileState.loading) return;
  if (learningProfileState.loaded && !force) return;

  const myEpoch = lpEpoch;
  learningProfileState.loading = true;
  learningProfileState.error = null;
  try {
    const params: string[] = [];
    if (learningProfileState.subjectFilter) {
      params.push(`subject_id=${encodeURIComponent(learningProfileState.subjectFilter)}`);
    }
    if (learningProfileState.topicFilter) {
      params.push(`topic_id=${encodeURIComponent(learningProfileState.topicFilter)}`);
    }
    const qs = params.length ? `?${params.join('&')}` : '';
    const res = await request<LearningProfileResponse>(`/students/me/learning-profile${qs}`);
    if (myEpoch !== lpEpoch) return;
    learningProfileState.data = res;
    learningProfileState.loaded = true;
  } catch (err: any) {
    if (myEpoch !== lpEpoch) return;
    learningProfileState.error = err?.message || 'Unable to load learning profile.';
    learningProfileState.loaded = true;
  } finally {
    if (myEpoch === lpEpoch) {
      learningProfileState.loading = false;
    }
  }
}

export function renderLearningProfileCard(dueRevisionsCount = 0): string {
  const st = learningProfileState;
  const allTopics = st.data?.topics || [];

  const subjects = Array.from(
    new Map(
      allTopics
        .filter((t) => t.subject_code || t.subject_id)
        .map((t) => [String(t.subject_code || t.subject_id), String(t.subject_name || t.subject_code || t.subject_id)])
    ).entries()
  );

  const visibleTopics = allTopics.filter((t) => {
    if (st.subjectFilter && String(t.subject_code || t.subject_id) !== st.subjectFilter) return false;
    if (st.topicFilter && t.topic_id !== st.topicFilter) return false;
    return true;
  });

  const activeTopics = visibleTopics.filter((t) => t.evidence_status.evaluative_events_count > 0);
  const mlStatus = st.data?.forgetting_forecast_global?.status || 'NOT_READY';

  const fmtPct = (v: number | null) => (v == null ? 'Insufficient evidence' : `${v.toFixed(1)}%`);
  const fmtMs = (v: number | null) => (v == null ? 'No data' : `${(v / 1000).toFixed(1)}s`);
  const fmtNum = (v: number | null, suffix = '') => (v == null ? 'Insufficient evidence' : `${v.toFixed(2)}${suffix}`);

  const tierBadge = (tier: string) =>
    tier === 'SUFFICIENT' ? 'green' : tier === 'MODERATE' ? 'teal' : tier === 'LOW' ? 'amber' : 'grey';

  const masteryBadge = (m: string) =>
    m === 'MASTERED' ? 'green' : m === 'PROFICIENT' ? 'teal' : m === 'DEVELOPING' ? 'amber' : m === 'NOVICE' ? 'coral' : 'grey';

  // Accessible observed-only accuracy bar chart (never fabricates bars for unassessed topics)
  const chartSvg =
    activeTopics.length === 0
      ? ''
      : (() => {
          const w = 480;
          const rowH = 26;
          const h = activeTopics.slice(0, 6).length * rowH + 8;
          const bars = activeTopics
            .slice(0, 6)
            .map((t, idx) => {
              const pct = Math.max(0, Math.min(100, t.observed_behaviour.accuracy_percent ?? 0));
              const barW = Math.round((pct / 100) * 260);
              const y = idx * rowH + 6;
              const label = (t.topic_title || '').slice(0, 22);
              return `
                <text x="0" y="${y + 13}" font-size="11" fill="var(--text-2)">${escapeHtml(label)}</text>
                <rect x="155" y="${y + 2}" width="260" height="14" rx="4" fill="var(--border-2)" opacity="0.5"></rect>
                <rect x="155" y="${y + 2}" width="${barW}" height="14" rx="4" fill="#4f46e5"></rect>
                <text x="422" y="${y + 13}" font-size="11" font-weight="700" fill="var(--text)">${pct.toFixed(0)}%</text>
              `;
            })
            .join('');
          return `
            <div class="mb-4" style="overflow-x:auto">
              <div class="tiny mb-1" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Observed Accuracy by Assessed Topic</div>
              <svg viewBox="0 0 ${w} ${h}" width="100%" style="max-width:${w}px;height:auto" role="img" aria-label="Bar chart of observed topic accuracy percentages">
                ${bars}
              </svg>
            </div>`;
        })();

  return `
  <section class="card pad-lg mb-6" id="ei5dLearningProfileCard" aria-label="Student Learning Profile">
    <style>
      #ei5dLearningProfileCard .lp-tile { transition: border-color .18s ease, transform .18s ease; }
      #ei5dLearningProfileCard .lp-tile:hover { border-color: var(--primary, #4f46e5); }
      @media (prefers-reduced-motion: reduce) {
        #ei5dLearningProfileCard .lp-tile { transition: none !important; }
      }
    </style>
    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;margin-bottom:14px">
      <div>
        <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase;letter-spacing:.04em">Unified Learning Profile</div>
        <h3 class="h3" style="margin:2px 0">Evidence-Grounded Student Intelligence</h3>
        <div class="tiny" style="color:var(--text-2)">
          Separates <b>observed telemetry</b>, <b>heuristic estimates</b>, and <b>scientific predictions</b> — never fabricates missing scores.
        </div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <span class="badge grey" data-testid="lp-ml-status">Forgetting ML: ${escapeHtml(mlStatus)}</span>
        <span class="badge indigo">Due Revisions: ${dueRevisionsCount}</span>
      </div>
    </div>

    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px">
      <select id="lpSubjectFilter" class="inp" style="max-width:200px" aria-label="Filter profile by subject">
        <option value="">All Subjects</option>
        ${subjects
          .map(
            ([val, label]) =>
              `<option value="${escapeHtml(val)}" ${st.subjectFilter === val ? 'selected' : ''}>${escapeHtml(label)}</option>`
          )
          .join('')}
      </select>
      <select id="lpTopicFilter" class="inp" style="max-width:240px" aria-label="Filter profile by topic">
        <option value="">All Topics</option>
        ${allTopics
          .map(
            (t) =>
              `<option value="${escapeHtml(t.topic_id)}" ${st.topicFilter === t.topic_id ? 'selected' : ''}>${escapeHtml(t.topic_title)}</option>`
          )
          .join('')}
      </select>
      <button type="button" class="btn btn-xs btn-outline" id="btnLpRefresh">Refresh Profile</button>
    </div>

    ${
      st.loading
        ? `<div class="tiny" style="padding:16px 0;color:var(--text-2)" role="status" aria-live="polite">Loading your observed learning profile…</div>`
        : st.error
        ? `<div class="card pad" style="border-left:4px solid #dc2626;background:#fef2f2;color:#991b1b;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
             <span>${escapeHtml(st.error)}</span>
             <button type="button" class="btn btn-xs btn-outline" id="btnLpRetry">Retry</button>
           </div>`
        : visibleTopics.length === 0
        ? `<div class="tiny" style="padding:16px 0;color:var(--text-2)" data-testid="lp-empty-state">
             <b>Insufficient evidence:</b> No curriculum topics or learning events recorded yet. Complete a practice session or chapter quiz to populate observed metrics.
           </div>`
        : `
          ${chartSvg}
          <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px">
            ${visibleTopics
              .slice(0, 6)
              .map((t) => {
                const obs = t.observed_behaviour;
                const ev = t.evidence_status;
                const est = t.estimated_mastery;
                const lng = t.longitudinal_state;
                const roundsDone = new Set(lng.rounds_completed || []);
                const roundPills = [1, 2, 3, 4, 5]
                  .map(
                    (rn) =>
                      `<span class="badge ${roundsDone.has(rn) ? 'green' : 'grey'}" style="font-size:9px;padding:1px 6px">R${rn}</span>`
                  )
                  .join(' ');
                return `
                <article class="lp-tile card pad" style="border:1px solid var(--border-2)" data-testid="lp-topic-card">
                  <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;margin-bottom:6px">
                    <div>
                      <div style="font-weight:800;font-size:13.5px;color:var(--text)">${escapeHtml(t.topic_title)}</div>
                      <div class="tiny" style="color:var(--text-3)">${escapeHtml(t.subject_name || 'Subject')} · ${escapeHtml(t.chapter_title || 'Chapter')}</div>
                    </div>
                    <span class="badge ${tierBadge(ev.skill_evidence_tier)}" style="font-size:10px" title="Provisional sample-count tier (not statistical confidence)">${escapeHtml(ev.skill_evidence_tier)}</span>
                  </div>

                  <div class="tiny mb-2" style="display:grid;grid-template-columns:1fr 1fr;gap:4px">
                    <div><b>Observed Acc:</b> ${fmtPct(obs.accuracy_percent)}</div>
                    <div><b>Trend:</b> ${escapeHtml(est.trend_label)}</div>
                    <div><b>Avg Time:</b> ${fmtMs(obs.mean_response_time_ms)}</div>
                    <div><b>Gap / CV:</b> ${fmtNum(obs.mean_practice_gap_days, 'd')} / ${fmtNum(obs.practice_consistency_cv)}</div>
                    <div><b>Hints:</b> ${obs.hint_telemetry_available ? `${obs.hint_count ?? 0} (${fmtPct((obs.hint_rate ?? 0) * 100)})` : 'Unknown'}</div>
                    <div><b>Repeated Err:</b> ${obs.repeated_mistake_count ?? '—'} (Res: ${obs.mistake_resolution_rate == null ? '—' : `${(obs.mistake_resolution_rate * 100).toFixed(0)}%`})</div>
                  </div>

                  <div class="tiny mb-2" style="padding:6px 8px;border-radius:8px;background:var(--surface-2, rgba(99,102,241,.05));border:1px solid var(--border-2)">
                    <div style="display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap">
                      <span><b>Heuristic Mastery:</b> <span class="badge ${masteryBadge(est.mastery_level)}" style="font-size:9px">${escapeHtml(est.mastery_level)}</span></span>
                      <span><b>Risk:</b> ${escapeHtml(est.retention_risk)}</span>
                    </div>
                    <div class="muted" style="font-size:10px;margin-top:2px">Topic-level estimate only (concept mastery not inferred)</div>
                  </div>

                  <div class="tiny" style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap">
                    <div style="display:flex;gap:3px;align-items:center">${roundPills}</div>
                    <span class="muted">${lng.has_cycle ? escapeHtml(lng.retention_classification) : 'No R1–R5 cycle'}${lng.r3_to_r4_retention_delta_observed != null ? ` · Δ${lng.r3_to_r4_retention_delta_observed >= 0 ? '+' : ''}${lng.r3_to_r4_retention_delta_observed}` : ''}</span>
                  </div>
                  <div class="tiny muted mt-1">
                    Evaluative events: ${ev.evaluative_events_count} · Forgetting forecast: <b>${escapeHtml(t.forgetting_forecast.status)}</b>
                  </div>
                </article>`;
              })
              .join('')}
          </div>
          ${
            activeTopics.length === 0
              ? `<div class="tiny mt-3" style="color:var(--text-3)">Topics listed above have 0 evaluative observations yet; no mastery or accuracy percentage is fabricated.</div>`
              : ''
          }
        `
    }
    ${renderAdaptivePracticeSection()}
  </section>`;
}

export function bindLearningProfileEvents(rerender: () => void): void {
  if (!document.getElementById('ei5dLearningProfileCard')) return;

  const subjSel = document.getElementById('lpSubjectFilter') as HTMLSelectElement | null;
  if (subjSel) {
    subjSel.onchange = async () => {
      learningProfileState.subjectFilter = subjSel.value;
      learningProfileState.topicFilter = '';
      await loadLearningProfile(true);
      rerender();
    };
  }

  const topicSel = document.getElementById('lpTopicFilter') as HTMLSelectElement | null;
  if (topicSel) {
    topicSel.onchange = async () => {
      learningProfileState.topicFilter = topicSel.value;
      await loadLearningProfile(true);
      rerender();
    };
  }

  const btnRef = document.getElementById('btnLpRefresh');
  if (btnRef) {
    btnRef.onclick = async () => {
      await loadLearningProfile(true);
      rerender();
    };
  }

  const btnRetry = document.getElementById('btnLpRetry');
  if (btnRetry) {
    btnRetry.onclick = async () => {
      await loadLearningProfile(true);
      rerender();
    };
  }
  bindAdaptivePracticeEvents(rerender, () => learningProfileState.topicFilter);
}
