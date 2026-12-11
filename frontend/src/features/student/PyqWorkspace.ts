// Student Previous-Year Papers (PYQs) Workspace (Sprint 2 — Batch 6)

import {
  chapterExamService,
  PyqPaperRecord,
  PyqConceptStatItem,
} from '../../services/chapterExamService';
import { examWorkspaceState } from './ExamWorkspace';
import { escapeHtml } from '../../utils/sanitize';

declare const window: any;

export interface PyqWorkspaceUIState {
  loading: boolean;
  actionBusy: boolean;
  error: string | null;
  selectedFamily: 'NEET_UG' | 'JEE_MAIN' | 'JEE_ADVANCED' | string;
  selectedYear: number | null;
  papers: PyqPaperRecord[];
  conceptStats: PyqConceptStatItem[];
  interpretationNote: string;
}

export const pyqWorkspaceState: PyqWorkspaceUIState = {
  loading: false,
  actionBusy: false,
  error: null,
  selectedFamily: 'NEET_UG',
  selectedYear: null,
  papers: [],
  conceptStats: [],
  interpretationNote: '',
};

let pyqLoadedOnce = false;

export async function loadPyqWorkspace(force = false): Promise<void> {
  if (pyqWorkspaceState.loading) return;
  if (pyqLoadedOnce && !force && pyqWorkspaceState.papers.length > 0) return;

  pyqWorkspaceState.loading = true;
  pyqWorkspaceState.error = null;
  try {
    const [catalog, stats] = await Promise.all([
      chapterExamService.getPyqPapers(),
      chapterExamService.getPyqConceptStats(),
    ]);
    pyqWorkspaceState.papers = catalog.papers || [];
    pyqWorkspaceState.conceptStats = stats.concepts || [];
    pyqWorkspaceState.interpretationNote = stats.interpretation_note || '';
    pyqLoadedOnce = true;
  } catch (err: any) {
    pyqWorkspaceState.error = err?.message || 'Unable to load previous-year papers catalog.';
  } finally {
    pyqWorkspaceState.loading = false;
  }
}

function renderAvailabilityBadge(status: string): string {
  switch (status) {
    case 'COMPLETE_VERIFIED':
      return '<span class="badge green" style="background:#dcfce7;color:#166534">Complete &amp; Verified</span>';
    case 'PARTIALLY_VERIFIED':
      return '<span class="badge indigo" style="background:#e0e7ff;color:#3730a3">Partially Verified</span>';
    case 'LOCAL_PDF_ONLY':
      return '<span class="badge amber" style="background:#fef3c7;color:#92400e">Local PDF · Key Pending</span>';
    default:
      return '<span class="badge grey" style="background:#f1f5f9;color:#475569">Unavailable Locally</span>';
  }
}

export function renderStudentPyqWorkspace(): string {
  const familyPapers = pyqWorkspaceState.papers.filter(
    (p) => p.exam_family === pyqWorkspaceState.selectedFamily
  );
  const years = Array.from(new Set(familyPapers.map((p) => p.year))).sort((a, b) => b - a);
  const filteredPapers = pyqWorkspaceState.selectedYear
    ? familyPapers.filter((p) => p.year === pyqWorkspaceState.selectedYear)
    : familyPapers;

  const verifiedCount = familyPapers.filter((p) => p.verified_question_count > 0).length;

  return `
  <div class="page" id="pyqWorkspaceContainer">
    <div class="page-head mb-5">
      <div class="tiny" style="color:var(--text-3);font-weight:700">2015–2026 Examination Archive</div>
      <h1 class="h2" style="margin:2px 0">Previous-Year Papers (PYQs)</h1>
      <p style="font-size:13.5px;color:var(--text-2);margin:0">
        Authentic examination simulations are enabled only when full questions, marking schemes, and official final keys are verified.
      </p>
    </div>

    ${
      pyqWorkspaceState.error
        ? `<div class="card pad mb-4" style="border-left:4px solid #dc2626;color:#991b1b;background:#fef2f2">${escapeHtml(
            pyqWorkspaceState.error
          )}</div>`
        : ''
    }

    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px">
      <button type="button" class="btn ${
        pyqWorkspaceState.selectedFamily === 'NEET_UG' ? 'btn-primary' : 'btn-outline'
      }" data-pyq-family="NEET_UG">NEET UG</button>
      <button type="button" class="btn ${
        pyqWorkspaceState.selectedFamily === 'JEE_MAIN' ? 'btn-primary' : 'btn-outline'
      }" data-pyq-family="JEE_MAIN">JEE Main (Paper 1)</button>
      <button type="button" class="btn ${
        pyqWorkspaceState.selectedFamily === 'JEE_ADVANCED' ? 'btn-primary' : 'btn-outline'
      }" data-pyq-family="JEE_ADVANCED">JEE Advanced (P1 &amp; P2)</button>
    </div>

    <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:18px">
      <span class="tiny" style="font-weight:700;color:var(--text-3)">Year:</span>
      <button type="button" class="btn btn-xs ${
        pyqWorkspaceState.selectedYear === null ? 'btn-primary' : 'btn-outline'
      }" data-pyq-year="ALL">All (${familyPapers.length})</button>
      ${years
        .map(
          (yr) => `<button type="button" class="btn btn-xs ${
            pyqWorkspaceState.selectedYear === yr ? 'btn-primary' : 'btn-outline'
          }" data-pyq-year="${yr}">${yr}</button>`
        )
        .join('')}
    </div>

    <div class="card pad mb-5" style="font-size:13px;background:var(--surface-2,#f8fafc)">
      Showing <strong>${filteredPapers.length}</strong> ${escapeHtml(
    pyqWorkspaceState.selectedFamily.replace(/_/g, ' ')
  )} paper slots · <strong>${verifiedCount}</strong> with verified scoring-eligible questions.
    </div>

    ${
      pyqWorkspaceState.loading && pyqWorkspaceState.papers.length === 0
        ? `<div class="card pad-lg">Loading 2015–2026 PYQ corpus inventory...</div>`
        : `
      <div class="grid g-2 mb-6" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(310px,1fr));gap:14px">
        ${filteredPapers
          .map(
            (p) => `
          <div class="card pad" style="display:flex;flex-direction:column;justify-content:space-between;gap:10px">
            <div>
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px">
                <span style="font-weight:800;font-size:14.5px">${p.year} · ${escapeHtml(p.session)} (${escapeHtml(
              p.paper_code
            )})</span>
                ${renderAvailabilityBadge(p.availability_status)}
              </div>
              <div class="tiny" style="color:var(--text-2);margin-bottom:4px">
                Authority: ${escapeHtml(p.examination_authority)} · Language: ${escapeHtml(p.language)}
              </div>
              <div class="tiny" style="color:var(--text-3);margin-bottom:6px">
                Marking: ${escapeHtml(p.marking_scheme?.rule || 'Standard')} · Verified Qs: <strong>${
              p.verified_question_count
            }</strong>${p.review_pending_count > 0 ? ` · Review Pending: ${p.review_pending_count}` : ''}
              </div>
              <a href="${escapeHtml(p.source_url)}" target="_blank" rel="noopener noreferrer" class="tiny" style="color:var(--primary,#4f46e5)">Official Archive Reference ↗</a>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;padding-top:8px;border-top:1px solid var(--border-2)">
              ${
                p.simulation_eligible
                  ? `<button type="button" class="btn btn-xs btn-primary" data-pyq-start="${escapeHtml(
                      p.paper_identifier
                    )}" data-pyq-sim="true" ${pyqWorkspaceState.actionBusy ? 'disabled' : ''}>Start Full Simulation</button>`
                  : `<button type="button" class="btn btn-xs btn-outline" disabled title="Complete verified paper and official final key required">Simulation Unavailable</button>`
              }
              ${
                p.verified_question_count > 0
                  ? `<button type="button" class="btn btn-xs btn-outline" data-pyq-start="${escapeHtml(
                      p.paper_identifier
                    )}" data-pyq-sim="false" ${pyqWorkspaceState.actionBusy ? 'disabled' : ''}>Practice Verified Qs (${
                      p.verified_question_count
                    })</button>`
                  : ''
              }
            </div>
          </div>`
          )
          .join('')}
      </div>`
    }

    <div class="card pad">
      <h3 class="h4 mb-2">Historical Concept Coverage (Verified Corpus)</h3>
      <p class="tiny mb-3" style="color:var(--text-3)">${escapeHtml(
        pyqWorkspaceState.interpretationNote ||
          'Normalized across currently verified papers only. Does not predict future exam probabilities.'
      )}</p>
      ${
        pyqWorkspaceState.conceptStats.length === 0
          ? `<div class="tiny">No verified PYQ concept statistics available in the active database yet.</div>`
          : `<table class="tbl">
              <thead><tr><th>Concept / Topic</th><th>Subject</th><th>Verified Qs</th><th>Papers</th><th>Rate / Paper</th></tr></thead>
              <tbody>
                ${pyqWorkspaceState.conceptStats
                  .slice(0, 15)
                  .map(
                    (c) => `
                  <tr>
                    <td>${escapeHtml(c.topic_title)} <span class="tiny">(${escapeHtml(c.chapter_title)})</span></td>
                    <td>${escapeHtml(c.subject_name)}</td>
                    <td>${c.verified_question_count}</td>
                    <td>${c.covered_paper_count}</td>
                    <td>${c.normalized_questions_per_verified_paper}</td>
                  </tr>`
                  )
                  .join('')}
              </tbody>
            </table>`
      }
    </div>
  </div>`;
}

export function bindPyqWorkspaceEvents(rerender: () => void): void {
  if (!document.getElementById('pyqWorkspaceContainer')) return;

  if (!pyqLoadedOnce && !pyqWorkspaceState.loading) {
    loadPyqWorkspace().then(() => rerender());
    return;
  }

  document.querySelectorAll<HTMLButtonElement>('button[data-pyq-family]').forEach((btn) => {
    btn.onclick = () => {
      pyqWorkspaceState.selectedFamily = btn.getAttribute('data-pyq-family') || 'NEET_UG';
      pyqWorkspaceState.selectedYear = null;
      rerender();
    };
  });

  document.querySelectorAll<HTMLButtonElement>('button[data-pyq-year]').forEach((btn) => {
    btn.onclick = () => {
      const val = btn.getAttribute('data-pyq-year');
      pyqWorkspaceState.selectedYear = val === 'ALL' || !val ? null : Number(val);
      rerender();
    };
  });

  document.querySelectorAll<HTMLButtonElement>('button[data-pyq-start]').forEach((btn) => {
    btn.onclick = async () => {
      const ident = btn.getAttribute('data-pyq-start') || '';
      const sim = btn.getAttribute('data-pyq-sim') === 'true';
      if (!ident || pyqWorkspaceState.actionBusy) return;
      pyqWorkspaceState.actionBusy = true;
      pyqWorkspaceState.error = null;
      rerender();
      try {
        const sess = await chapterExamService.startPyqPaper(ident, {
          simulation: sim,
          duration_minutes: sim ? 180 : 45,
        });
        examWorkspaceState.activeSession = sess;
        examWorkspaceState.remainingSeconds = sess.time_remaining_seconds;
        examWorkspaceState.currentQuestionIdx = 0;
        examWorkspaceState.questionStartMs = Date.now();
        examWorkspaceState.saveStatus = 'IDLE';
        examWorkspaceState.saveStatusText = 'Ready';
        examWorkspaceState.confirmSubmitOpen = false;
        examWorkspaceState.phase = 'ACTIVE_CBT';
        if (typeof window !== 'undefined' && typeof window.navigate === 'function') {
          window.navigate('student/exams');
        }
      } catch (err: any) {
        pyqWorkspaceState.error = err?.message || 'Unable to start PYQ session.';
      } finally {
        pyqWorkspaceState.actionBusy = false;
        rerender();
      }
    };
  });
}
