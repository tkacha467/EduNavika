// Evidence-Based Concept Performance Map (Sprint 2 — Batch 8)

import { chapterExamService, ConceptMapItem } from '../../services/chapterExamService';
import { escapeHtml } from '../../utils/sanitize';

declare const window: any;

export interface ConceptMapUIState {
  loading: boolean;
  error: string | null;
  viewMode: 'grid' | 'list';
  subjectFilter: string;
  statusFilter: string;
  selectedTopicId: string | null;
  summary: { total_concepts: number; assessed_concepts: number; unassessed_concepts: number };
  concepts: ConceptMapItem[];
  recommendations: string[];
  governanceNote: string;
}

export const conceptMapState: ConceptMapUIState = {
  loading: false,
  error: null,
  viewMode: 'grid',
  subjectFilter: 'ALL',
  statusFilter: 'ALL',
  selectedTopicId: null,
  summary: { total_concepts: 0, assessed_concepts: 0, unassessed_concepts: 0 },
  concepts: [],
  recommendations: [],
  governanceNote:
    'Observed assessment evidence only. Does not fabricate mastery percentages, predicted forgetting probabilities, or unverified psychological diagnoses.',
};

let mapLoadedOnce = false;
let conceptMapEpoch = 0;

export function resetConceptMapCache(): void {
  conceptMapEpoch += 1;
  mapLoadedOnce = false;
  conceptMapState.loading = false;
  conceptMapState.error = null;
  conceptMapState.concepts = [];
  conceptMapState.recommendations = [];
  conceptMapState.summary = { total_concepts: 0, assessed_concepts: 0, unassessed_concepts: 0 };
}

export async function loadConceptPerformanceMap(force = false): Promise<void> {
  if (conceptMapState.loading) return;
  if (mapLoadedOnce && !force && conceptMapState.concepts.length > 0) return;

  const epoch = conceptMapEpoch;
  conceptMapState.loading = true;
  conceptMapState.error = null;
  try {
    const res = await chapterExamService.getConceptPerformanceMap();
    if (epoch !== conceptMapEpoch) return;
    conceptMapState.summary = res.summary || {
      total_concepts: 0,
      assessed_concepts: 0,
      unassessed_concepts: 0,
    };
    conceptMapState.concepts = res.concepts || [];
    conceptMapState.recommendations = res.recommendations || [];
    conceptMapState.governanceNote = res.governance_note || conceptMapState.governanceNote;
    mapLoadedOnce = true;
  } catch (err: any) {
    if (epoch !== conceptMapEpoch) return;
    conceptMapState.error = err?.message || 'Unable to load concept performance map.';
  } finally {
    if (epoch === conceptMapEpoch) {
      conceptMapState.loading = false;
    }
  }
}

function getNodeColors(status: string): { bg: string; border: string; text: string; label: string } {
  switch (status) {
    case 'ADEQUATE_OBSERVED_PERFORMANCE':
      return { bg: '#dcfce7', border: '#16a34a', text: '#166534', label: 'Adequate Observed' };
    case 'NEEDS_PRACTICE':
      return { bg: '#fee2e2', border: '#dc2626', text: '#991b1b', label: 'Needs Practice' };
    case 'INSUFFICIENT_EVIDENCE':
      return { bg: '#fef3c7', border: '#d97706', text: '#92400e', label: 'Insufficient Evidence (<3)' };
    default:
      return { bg: '#f1f5f9', border: '#cbd5e1', text: '#475569', label: 'Unassessed' };
  }
}

export function renderConceptPerformanceMapCard(): string {
  const subjects = Array.from(new Set(conceptMapState.concepts.map((c) => c.subject_name))).sort();
  const filtered = conceptMapState.concepts.filter((c) => {
    if (conceptMapState.subjectFilter !== 'ALL' && c.subject_name !== conceptMapState.subjectFilter) {
      return false;
    }
    if (conceptMapState.statusFilter !== 'ALL' && c.evidence_status !== conceptMapState.statusFilter) {
      return false;
    }
    return true;
  });

  const selected =
    conceptMapState.concepts.find((c) => c.topic_id === conceptMapState.selectedTopicId) || null;

  return `
  <section class="card pad-lg mb-6" id="conceptPerformanceMapContainer" aria-label="Evidence-Based Concept Performance Map">
    <style>
      .cpm-node { transition: transform 140ms ease, box-shadow 140ms ease; }
      .cpm-node:hover, .cpm-node:focus-visible { transform: translateY(-2px); box-shadow: 0 4px 10px rgba(15,23,42,0.08); outline: 2px solid #4f46e5; outline-offset: 2px; }
      @media (prefers-reduced-motion: reduce) { .cpm-node { transition: none; transform: none !important; } }
    </style>

    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;margin-bottom:14px">
      <div>
        <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Observed Learning Evidence</div>
        <h3 class="h3" style="margin:2px 0">Concept Performance Map</h3>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;font-size:12.5px">
        <span class="badge grey">Total: ${conceptMapState.summary.total_concepts}</span>
        <span class="badge indigo">Assessed: ${conceptMapState.summary.assessed_concepts}</span>
        <span class="badge amber">Unassessed: ${conceptMapState.summary.unassessed_concepts}</span>
      </div>
    </div>

    <div class="card pad mb-4" style="background:var(--surface-2,#f8fafc);font-size:12.5px;color:var(--text-2)">
      ${escapeHtml(conceptMapState.governanceNote)}
    </div>

    ${
      conceptMapState.error
        ? `<div class="card pad mb-4" style="border-left:4px solid #dc2626;color:#991b1b;background:#fef2f2">${escapeHtml(
            conceptMapState.error
          )}</div>`
        : ''
    }

    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px">
      <select id="cpmSubjectFilter" class="inp" aria-label="Filter concepts by subject" style="max-width:220px">
        <option value="ALL">All Subjects</option>
        ${subjects
          .map(
            (s) =>
              `<option value="${escapeHtml(s)}" ${
                conceptMapState.subjectFilter === s ? 'selected' : ''
              }>${escapeHtml(s)}</option>`
          )
          .join('')}
      </select>
      <select id="cpmStatusFilter" class="inp" aria-label="Filter concepts by evidence status" style="max-width:240px">
        <option value="ALL">All Evidence States</option>
        <option value="NEEDS_PRACTICE" ${conceptMapState.statusFilter === 'NEEDS_PRACTICE' ? 'selected' : ''}>Needs Practice</option>
        <option value="INSUFFICIENT_EVIDENCE" ${conceptMapState.statusFilter === 'INSUFFICIENT_EVIDENCE' ? 'selected' : ''}>Insufficient Evidence</option>
        <option value="ADEQUATE_OBSERVED_PERFORMANCE" ${conceptMapState.statusFilter === 'ADEQUATE_OBSERVED_PERFORMANCE' ? 'selected' : ''}>Adequate Observed</option>
        <option value="UNASSESSED" ${conceptMapState.statusFilter === 'UNASSESSED' ? 'selected' : ''}>Unassessed</option>
      </select>
      <div style="display:flex;gap:6px" role="group" aria-label="Concept map view mode">
        <button type="button" id="cpmViewGrid" class="btn btn-xs ${conceptMapState.viewMode === 'grid' ? 'btn-primary' : 'btn-outline'}">Visual Grid</button>
        <button type="button" id="cpmViewList" class="btn btn-xs ${conceptMapState.viewMode === 'list' ? 'btn-primary' : 'btn-outline'}">Accessible List</button>
      </div>
    </div>

    ${
      conceptMapState.loading && conceptMapState.concepts.length === 0
        ? `<div class="tiny">Loading observed concept performance map...</div>`
        : filtered.length === 0
        ? `<div class="tiny">No concepts match the current filter.</div>`
        : conceptMapState.viewMode === 'list'
        ? `
      <table class="tbl mb-4" aria-label="Accessible Concept Performance Table">
        <thead><tr><th>Concept</th><th>Subject</th><th>Observed</th><th>Evidence Status</th><th>PYQs</th><th>Action</th></tr></thead>
        <tbody>
          ${filtered
            .slice(0, 48)
            .map((c) => {
              const st = getNodeColors(c.evidence_status);
              const accLabel =
                c.observed_accuracy !== null ? `${Math.round(c.observed_accuracy * 100)}%` : 'N/A';
              return `<tr>
                <td><strong>${escapeHtml(c.concept_title)}</strong> <span class="tiny">(${escapeHtml(c.chapter_title)})</span></td>
                <td>${escapeHtml(c.subject_name)} (Cl. ${c.grade_number})</td>
                <td>${c.correct_count}/${c.attempt_count} (${accLabel})</td>
                <td>${escapeHtml(st.label)}</td>
                <td>${c.verified_pyq_count}</td>
                <td><button type="button" class="btn btn-xs btn-outline" data-open-concept-lab="${escapeHtml(c.topic_id)}">Concept Lab</button></td>
              </tr>`;
            })
            .join('')}
        </tbody>
      </table>`
        : `
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px;margin-bottom:16px">
        ${filtered
          .slice(0, 48)
          .map((c) => {
            const st = getNodeColors(c.evidence_status);
            const accLabel =
              c.observed_accuracy !== null ? `${Math.round(c.observed_accuracy * 100)}%` : 'N/A';
            return `
            <div role="button" tabindex="0" class="cpm-node" data-cpm-topic="${escapeHtml(
              c.topic_id
            )}" aria-label="${escapeHtml(c.concept_title)}: ${escapeHtml(st.label)}, ${
              c.attempt_count
            } attempts" style="padding:10px 12px;border-radius:10px;border:1.5px solid ${st.border};background:${
              st.bg
            };cursor:pointer">
              <div style="font-size:11px;font-weight:700;color:${st.text}">${escapeHtml(c.subject_name)} · Class ${
              c.grade_number
            }</div>
              <div style="font-size:13px;font-weight:700;color:#0f172a;margin:3px 0">${escapeHtml(
                c.concept_title
              )}</div>
              <div style="font-size:11.5px;color:#334155">
                ${c.attempt_count > 0 ? `${c.correct_count}/${c.attempt_count} (${accLabel})` : '0 attempts'} · ${
              c.verified_pyq_count
            } PYQs
              </div>
            </div>`;
          })
          .join('')}
      </div>`
    }

    ${
      selected
        ? `
      <div class="card pad mb-4" id="cpmDetailPanel" style="border:1.5px solid var(--primary,#4f46e5)">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
          <div>
            <div class="tiny">${escapeHtml(selected.subject_name)} · Ch. ${escapeHtml(selected.chapter_title)}</div>
            <div class="h4">${escapeHtml(selected.concept_title)}</div>
          </div>
          <span class="badge indigo">${escapeHtml(getNodeColors(selected.evidence_status).label)}</span>
        </div>
        <div class="tiny" style="margin:8px 0">
          Observed Attempts: <strong>${selected.attempt_count}</strong> · Correct: <strong>${
            selected.correct_count
          }</strong> · Verified PYQs Linked: <strong>${selected.verified_pyq_count}</strong>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn btn-xs btn-primary" data-open-concept-lab="${escapeHtml(selected.topic_id)}">Open in Concept Lab</button>
          <button type="button" class="btn btn-xs btn-outline" data-go="student/exams">Practice Chapter Exam</button>
          ${
            selected.verified_pyq_count > 0
              ? `<button type="button" class="btn btn-xs btn-outline" data-go="student/pyqs">View Linked PYQs</button>`
              : ''
          }
        </div>
      </div>`
        : ''
    }

    ${
      conceptMapState.recommendations.length > 0
        ? `<div><div class="tiny" style="font-weight:700;margin-bottom:4px">Observed Practice Recommendations</div><ul style="margin:0;padding-left:18px">${conceptMapState.recommendations
            .map((r) => `<li class="tiny" style="margin-bottom:3px">${escapeHtml(r)}</li>`)
            .join('')}</ul></div>`
        : ''
    }
  </section>`;
}

export function bindConceptMapEvents(rerender: () => void): void {
  if (!document.getElementById('conceptPerformanceMapContainer')) return;

  if (!mapLoadedOnce && !conceptMapState.loading) {
    loadConceptPerformanceMap().then(() => rerender());
    return;
  }

  const subSel = document.getElementById('cpmSubjectFilter') as HTMLSelectElement | null;
  if (subSel) {
    subSel.onchange = () => {
      conceptMapState.subjectFilter = subSel.value;
      rerender();
    };
  }

  const stSel = document.getElementById('cpmStatusFilter') as HTMLSelectElement | null;
  if (stSel) {
    stSel.onchange = () => {
      conceptMapState.statusFilter = stSel.value;
      rerender();
    };
  }

  const btnGrid = document.getElementById('cpmViewGrid');
  if (btnGrid) {
    btnGrid.onclick = () => {
      conceptMapState.viewMode = 'grid';
      rerender();
    };
  }
  const btnList = document.getElementById('cpmViewList');
  if (btnList) {
    btnList.onclick = () => {
      conceptMapState.viewMode = 'list';
      rerender();
    };
  }

  document.querySelectorAll<HTMLButtonElement>('[data-open-concept-lab]').forEach((btn) => {
    btn.onclick = () => {
      const tid = btn.getAttribute('data-open-concept-lab') || '';
      if (tid && typeof window !== 'undefined' && typeof window.navigate === 'function') {
        window.navigate(`student/concept-lab?topic=${encodeURIComponent(tid)}`);
      }
    };
  });

  document.querySelectorAll<HTMLElement>('[data-cpm-topic]').forEach((el) => {
    const activate = () => {
      conceptMapState.selectedTopicId = el.getAttribute('data-cpm-topic');
      rerender();
    };
    el.onclick = activate;
    el.onkeydown = (ev: KeyboardEvent) => {
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        activate();
      }
    };
  });
}
