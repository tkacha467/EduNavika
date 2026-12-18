// Academic Textbook Content Review Panel (Sprint 3 — Batch 2B)

import { hydrateProtectedAssetImages, request } from '../../services/api';
import { escapeHtml } from '../../utils/sanitize';

export interface AcademicRegionItem {
  region_id: string;
  region_type: string;
  processing_status: string;
  original_representation: string;
  recovered_representation: string | null;
  error_reason: string | null;
}

export interface AcademicReviewItem {
  content_id: string;
  title: string;
  content_text: string;
  source_document: string | null;
  source_page: number | null;
  source_reference: string | null;
  standard_name: string;
  grade_number: number;
  subject_name: string;
  chapter_number: number;
  chapter_title: string;
  topic_title: string;
  verification_status: string;
  content_version: number;
  reviewer_id: string | null;
  reviewed_at: string | null;
  purpose_eligibility: {
    student_learning: boolean;
    operational_practice: boolean;
    question_generation: boolean;
    formal_research: boolean;
  };
  history: Array<{
    timestamp: string;
    reviewer_id: string;
    previous_status: string;
    new_status: string;
    notes: string;
  }>;
  regions: AcademicRegionItem[];
  has_quarantined_regions: boolean;
}

export const academicReviewState = {
  loading: false,
  submitting: false,
  error: null as string | null,
  statusFilter: '',
  subjectFilter: '',
  issueTypeFilter: '',
  searchQuery: '',
  offset: 0,
  limit: 20,
  total: 0,
  backlog: { total: 0, pending: 0, approved: 0, rejected: 0, correction_requested: 0 },
  items: [] as AcademicReviewItem[],
  selectedId: null as string | null,
  correctedTextDraft: '',
  notesDraft: '',
  eligStudentLearning: true,
  eligOperationalPractice: true,
  eligQuestionGen: false,
  eligFormalResearch: false,
};

let acLoadedOnce = false;

export async function loadAcademicReviewQueue(force = false): Promise<void> {
  if (academicReviewState.loading) return;
  if (acLoadedOnce && !force && academicReviewState.items.length > 0) return;

  academicReviewState.loading = true;
  academicReviewState.error = null;
  try {
    const params: string[] = [
      `limit=${academicReviewState.limit}`,
      `offset=${academicReviewState.offset}`,
    ];
    if (academicReviewState.statusFilter) {
      params.push(`status=${encodeURIComponent(academicReviewState.statusFilter)}`);
    }
    if (academicReviewState.issueTypeFilter) {
      params.push(`issue_type=${encodeURIComponent(academicReviewState.issueTypeFilter)}`);
    }
    if (academicReviewState.searchQuery.trim()) {
      params.push(`search=${encodeURIComponent(academicReviewState.searchQuery.trim())}`);
    }
    const res = await request<{ total: number; backlog_stats: any; items: AcademicReviewItem[] }>(
      `/academic-review/queue?${params.join('&')}`
    );
    academicReviewState.total = res.total || 0;
    academicReviewState.items = res.items || [];
    academicReviewState.backlog = res.backlog_stats || academicReviewState.backlog;
    if (academicReviewState.items.length > 0 && !academicReviewState.selectedId) {
      academicReviewState.selectedId = academicReviewState.items[0].content_id;
      academicReviewState.correctedTextDraft = academicReviewState.items[0].content_text;
    }
    try {
      const pyqRes = await request<{ items: any[]; quarantined_count: number; with_diagram_count: number }>(
        '/academic-review/pyq-queue?limit=25'
      );
      (academicReviewState as any).pyqItems = pyqRes.items || [];
      (academicReviewState as any).pyqStats = {
        quarantined: pyqRes.quarantined_count || 0,
        withDiagram: pyqRes.with_diagram_count || 0,
      };
      const pyqItems = (academicReviewState as any).pyqItems as any[];
      if (pyqItems.length > 0 && !(academicReviewState as any).selectedPyqId) {
        (academicReviewState as any).selectedPyqId = pyqItems[0].question_id;
      }
    } catch {
      // Non-fatal if PYQ queue unavailable
    }
    try {
      const mcqRes = await request<{
        total: number;
        answer_position_distribution: Record<string, number>;
        answer_key_bias_detected: boolean;
        items: any[];
      }>('/academic-review/mcq-queue?limit=25');
      (academicReviewState as any).mcqItems = mcqRes.items || [];
      (academicReviewState as any).mcqDist = mcqRes.answer_position_distribution || {};
      (academicReviewState as any).mcqBias = Boolean(mcqRes.answer_key_bias_detected);
      const mcqItems = (academicReviewState as any).mcqItems as any[];
      if (mcqItems.length > 0 && !(academicReviewState as any).selectedMcqId) {
        (academicReviewState as any).selectedMcqId = mcqItems[0].id;
      }
    } catch {
      // Non-fatal if MCQ queue unavailable
    }
    acLoadedOnce = true;
  } catch (err: any) {
    academicReviewState.error = err?.message || 'Unable to load academic content review queue.';
  } finally {
    academicReviewState.loading = false;
  }
}

export function renderAcademicContentReviewPanel(): string {
  const subjects = Array.from(new Set(academicReviewState.items.map((i) => i.subject_name))).sort();
  const filtered = academicReviewState.subjectFilter
    ? academicReviewState.items.filter((i) => i.subject_name === academicReviewState.subjectFilter)
    : academicReviewState.items;
  const selected =
    filtered.find((i) => i.content_id === academicReviewState.selectedId) || filtered[0] || null;

  return `
  <section class="card pad-lg mt-6" id="academicContentReviewPanel">
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;margin-bottom:14px">
      <div>
        <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Staged Textbook Content Governance</div>
        <h3 class="h3" style="margin:2px 0">Academic Content Review Workspace</h3>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;font-size:12px">
        <span class="badge grey">Total: ${academicReviewState.backlog.total}</span>
        <span class="badge amber">Pending: ${academicReviewState.backlog.pending}</span>
        <span class="badge green">Approved: ${academicReviewState.backlog.approved}</span>
        <span class="badge coral">Rejected: ${academicReviewState.backlog.rejected}</span>
      </div>
    </div>

    ${
      academicReviewState.error
        ? `<div class="card pad mb-4" style="border-left:4px solid #dc2626;color:#991b1b;background:#fef2f2">${escapeHtml(
            academicReviewState.error
          )}</div>`
        : ''
    }

    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px">
      <select id="acStatusFilter" class="inp" style="max-width:220px">
        <option value="">All Review States</option>
        <option value="PENDING_ACADEMIC_REVIEW" ${
          academicReviewState.statusFilter === 'PENDING_ACADEMIC_REVIEW' ? 'selected' : ''
        }>Pending Review</option>
        <option value="HUMAN_APPROVED" ${
          academicReviewState.statusFilter === 'HUMAN_APPROVED' ? 'selected' : ''
        }>Human Approved</option>
        <option value="CORRECTION_REQUESTED" ${
          academicReviewState.statusFilter === 'CORRECTION_REQUESTED' ? 'selected' : ''
        }>Correction Requested</option>
        <option value="REJECTED" ${academicReviewState.statusFilter === 'REJECTED' ? 'selected' : ''}>Rejected</option>
      </select>
      <select id="acSubjectFilter" class="inp" style="max-width:200px">
        <option value="">All Subjects</option>
        ${subjects
          .map(
            (s) =>
              `<option value="${escapeHtml(s)}" ${
                academicReviewState.subjectFilter === s ? 'selected' : ''
              }>${escapeHtml(s)}</option>`
          )
          .join('')}
      </select>
      <select id="acIssueTypeFilter" class="inp" style="max-width:200px">
        <option value="">All Issue Types</option>
        <option value="QUARANTINED_REGIONS" ${
          academicReviewState.issueTypeFilter === 'QUARANTINED_REGIONS' ? 'selected' : ''
        }>Quarantined Regions</option>
      </select>
      <input id="acSearchInput" type="search" class="inp" style="max-width:220px" value="${escapeHtml(
        academicReviewState.searchQuery
      )}" placeholder="Search title / chapter..." />
      <button type="button" class="btn btn-xs btn-outline" id="btnAcRefresh">Refresh Queue</button>
      <button type="button" class="btn btn-xs btn-outline" id="btnAcPrevPage" ${
        academicReviewState.offset === 0 ? 'disabled' : ''
      }>Prev</button>
      <button type="button" class="btn btn-xs btn-outline" id="btnAcNextPage" ${
        academicReviewState.offset + academicReviewState.limit >= academicReviewState.total ? 'disabled' : ''
      }>Next</button>
    </div>

    <div style="display:grid;grid-template-columns:minmax(240px,1fr) minmax(0,2fr);gap:16px;align-items:start">
      <div style="max-height:420px;overflow-y:auto;border:1px solid var(--border-2);border-radius:10px;padding:8px;display:flex;flex-direction:column;gap:6px">
        ${
          academicReviewState.loading && filtered.length === 0
            ? `<div class="tiny" style="padding:12px">Loading staged content...</div>`
            : filtered.length === 0
            ? `<div class="tiny" style="padding:12px">No staged records match current filters.</div>`
            : filtered
                .map((item) => {
                  const isSel = selected && selected.content_id === item.content_id;
                  return `
                  <button type="button" data-ac-select="${escapeHtml(
                    item.content_id
                  )}" style="text-align:left;padding:10px;border-radius:8px;border:1px solid ${
                    isSel ? 'var(--primary,#4f46e5)' : 'var(--border-2)'
                  };background:${isSel ? 'rgba(79,70,229,0.06)' : 'var(--surface)'};cursor:pointer">
                    <div style="font-size:12.5px;font-weight:700">${escapeHtml(item.title)}</div>
                    <div class="tiny">Class ${item.grade_number} · ${escapeHtml(item.subject_name)} · Ch.${
                    item.chapter_number
                  } · p.${item.source_page ?? '—'}</div>
                    <div style="margin-top:4px;display:flex;gap:6px;flex-wrap:wrap">
                      <span class="badge ${
                        item.verification_status === 'HUMAN_APPROVED'
                          ? 'green'
                          : item.verification_status === 'REJECTED'
                          ? 'coral'
                          : 'amber'
                      }" style="font-size:10px">${escapeHtml(item.verification_status)}</span>
                      ${
                        item.has_quarantined_regions
                          ? '<span class="badge coral" style="font-size:10px">Quarantined Regions</span>'
                          : ''
                      }
                      ${
                        (item as any).missing_provenance
                          ? '<span class="badge coral" style="font-size:10px">Missing Provenance</span>'
                          : ''
                      }
                      ${
                        (item as any).chapter_review_progress
                          ? `<span class="badge grey" style="font-size:10px">Ch. ${(item as any).chapter_review_progress.approved}/${(item as any).chapter_review_progress.total}</span>`
                          : ''
                      }
                    </div>
                  </button>`;
                })
                .join('')
        }
      </div>

      <div class="card pad" style="border:1px solid var(--border-2)">
        ${
          !selected
            ? `<div class="tiny">Select a staged LearningContent record to inspect source provenance and record a decision.</div>`
            : `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;flex-wrap:wrap;gap:8px">
            <h4 class="h4" style="margin:0">${escapeHtml(selected.title)}</h4>
            <span class="badge grey">v${selected.content_version} · Page ${selected.source_page ?? '—'}</span>
          </div>
          <div class="tiny mb-3" style="color:var(--text-3)">
            ${escapeHtml(selected.standard_name)} · ${escapeHtml(selected.subject_name)} · Ch. ${
                selected.chapter_number
              }: ${escapeHtml(selected.chapter_title)} · Topic: ${escapeHtml(selected.topic_title)}
          </div>

          <div class="mb-3">
            <div class="tiny" style="font-weight:700;margin-bottom:4px">Extracted / Editable Content Text</div>
            <textarea id="acCorrectedText" class="inp" rows="4" style="width:100%">${escapeHtml(
              academicReviewState.correctedTextDraft || selected.content_text
            )}</textarea>
          </div>

          ${
            selected.regions.length > 0
              ? `
            <div class="mb-3">
              <div class="tiny" style="font-weight:700;margin-bottom:4px">Page Scientific Regions (${selected.regions.length})</div>
              <div style="display:flex;flex-direction:column;gap:6px;max-height:160px;overflow-y:auto">
                ${selected.regions
                  .map(
                    (r) => `
                  <div style="padding:8px;border:1px solid var(--border-2);border-radius:8px;font-size:12px">
                    <div style="display:flex;justify-content:space-between;margin-bottom:4px">
                      <strong>${escapeHtml(r.region_type)}</strong>
                      <span class="badge ${r.processing_status === 'QUARANTINED' ? 'coral' : 'grey'}">${escapeHtml(
                      r.processing_status
                    )}</span>
                    </div>
                    <div>Original: <code>${escapeHtml(r.original_representation)}</code></div>
                    ${
                      r.recovered_representation
                        ? `<div>Recovered: <code>${escapeHtml(r.recovered_representation)}</code></div>`
                        : ''
                    }
                  </div>`
                  )
                  .join('')}
              </div>
            </div>`
              : ''
          }

          <div class="mb-3">
            <div class="tiny" style="font-weight:700;margin-bottom:4px">Purpose-Specific Eligibility (on Approve)</div>
            <div style="display:flex;gap:12px;flex-wrap:wrap;font-size:12.5px">
              <label><input type="checkbox" id="acEligLearn" ${academicReviewState.eligStudentLearning ? 'checked' : ''} /> Student Learning</label>
              <label><input type="checkbox" id="acEligPractice" ${academicReviewState.eligOperationalPractice ? 'checked' : ''} /> Operational Practice</label>
              <label><input type="checkbox" id="acEligQgen" ${academicReviewState.eligQuestionGen ? 'checked' : ''} /> Question Generation</label>
              <label><input type="checkbox" id="acEligResearch" ${academicReviewState.eligFormalResearch ? 'checked' : ''} /> Formal Research</label>
            </div>
          </div>

          <div class="mb-3">
            <label class="tiny" for="acNotes" style="display:block;font-weight:700;margin-bottom:4px">Reviewer Audit Notes</label>
            <input id="acNotes" type="text" class="inp" style="width:100%" value="${escapeHtml(
              academicReviewState.notesDraft
            )}" placeholder="Enter verification notes or correction details" />
          </div>

          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
            <button type="button" class="btn btn-sm btn-primary" data-ac-decision="APPROVE" ${
              academicReviewState.submitting ? 'disabled' : ''
            }>Approve</button>
            <button type="button" class="btn btn-sm btn-outline" data-ac-decision="REQUEST_CORRECTION" ${
              academicReviewState.submitting ? 'disabled' : ''
            }>Request Correction</button>
            <button type="button" class="btn btn-sm btn-outline" data-ac-decision="REJECT" ${
              academicReviewState.submitting ? 'disabled' : ''
            }>Reject</button>
          </div>

          ${
            selected.history.length > 0
              ? `<div><div class="tiny" style="font-weight:700;margin-bottom:4px">Audit History</div><ul style="margin:0;padding-left:18px">${selected.history
                  .map(
                    (h) =>
                      `<li class="tiny">${escapeHtml(h.timestamp)} · ${escapeHtml(h.previous_status)} → ${escapeHtml(
                        h.new_status
                      )} (${escapeHtml(h.notes || 'No notes')})</li>`
                  )
                  .join('')}</ul></div>`
              : ''
          }
        `
        }
      </div>
    </div>

    ${(() => {
      const pyqItems: any[] = (academicReviewState as any).pyqItems || [];
      const pyqStats: any = (academicReviewState as any).pyqStats || { quarantined: 0, withDiagram: 0 };
      const selPyq = pyqItems.find((p) => p.question_id === (academicReviewState as any).selectedPyqId) || pyqItems[0] || null;
      return `
      <div class="mt-6 pt-5" style="border-top:1px solid var(--border-2)">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px">
          <div>
            <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase">Multimodal PYQ &amp; Diagram Verification</div>
            <h4 class="h4" style="margin:2px 0">Quarantined &amp; Diagram PYQ Queue</h4>
          </div>
          <div style="display:flex;gap:8px;font-size:12px">
            <span class="badge amber">Quarantined: ${pyqStats.quarantined}</span>
            <span class="badge indigo">With Diagrams: ${pyqStats.withDiagram}</span>
          </div>
        </div>
        ${
          pyqItems.length === 0
            ? '<div class="tiny" style="color:var(--text-3)">No quarantined or diagram PYQs in queue.</div>'
            : `<div style="display:grid;grid-template-columns:minmax(220px,1fr) minmax(0,2fr);gap:14px">
                <div style="max-height:280px;overflow:auto;display:flex;flex-direction:column;gap:6px">
                  ${pyqItems
                    .map(
                      (pq) => `
                    <button type="button" class="btn btn-sm ${
                      selPyq && selPyq.question_id === pq.question_id ? 'btn-primary' : 'btn-outline'
                    }" data-pyq-select="${escapeHtml(pq.question_id)}" style="text-align:left;justify-content:space-between">
                      <span>${escapeHtml(pq.paper_identifier)} · Q${pq.paper_question_number}</span>
                      <span class="tiny">${pq.diagram_asset_url ? 'IMG' : 'TEXT'}</span>
                    </button>`
                    )
                    .join('')}
                </div>
                ${
                  selPyq
                    ? `<div class="card pad">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;flex-wrap:wrap">
                          <strong>${escapeHtml(selPyq.paper_identifier)} — Q${selPyq.paper_question_number}</strong>
                          <div style="display:flex;gap:6px;flex-wrap:wrap">
                            <span class="badge ${selPyq.quarantine_status === 'CLEAN' ? 'green' : 'amber'}">${escapeHtml(
                              selPyq.quarantine_status
                            )}</span>
                            <span class="badge grey">${escapeHtml(selPyq.verification_status || 'PENDING')}</span>
                            <span class="badge grey">${escapeHtml(selPyq.answer_verification_status || 'UNVERIFIED')}</span>
                          </div>
                        </div>
                        <div class="tiny" style="color:var(--text-3);margin-bottom:8px">
                          Source: ${escapeHtml(selPyq.source_document_name || selPyq.source_reference || 'N/A')} · Scoring: ${escapeHtml(
                            selPyq.eligibility_for_scoring || 'INELIGIBLE'
                          )}
                        </div>
                        <div style="font-size:13.5px;margin-bottom:10px">${escapeHtml(selPyq.question_text)}</div>
                        ${
                          selPyq.diagram_asset_url
                            ? `<div style="margin-bottom:10px"><img data-protected-src="${escapeHtml(
                                selPyq.diagram_asset_url
                              )}" alt="PYQ Q${selPyq.paper_question_number} diagram" style="display:none;max-width:100%;max-height:240px;border:1px solid var(--border-2);border-radius:8px;background:#fff;padding:4px" /></div>`
                            : ''
                        }
                        ${
                          Array.isArray(selPyq.options) && selPyq.options.length > 0
                            ? `<div style="display:flex;flex-direction:column;gap:6px;margin-bottom:10px">
                                ${selPyq.options
                                  .map(
                                    (op: any) => `
                                  <div class="tiny" style="padding:6px 8px;border:1px solid var(--border-2);border-radius:6px;background:var(--surface)">
                                    <strong>(${escapeHtml(op.option_key)})</strong> ${escapeHtml(op.option_text || '')}
                                    ${
                                      op.diagram_asset_url
                                        ? `<div style="margin-top:4px"><img data-protected-src="${escapeHtml(
                                            op.diagram_asset_url
                                          )}" alt="Option ${escapeHtml(op.option_key)} diagram" style="display:none;max-width:180px;max-height:110px;border-radius:4px;border:1px solid var(--border-2);background:#fff;padding:2px" /></div>`
                                        : ''
                                    }
                                  </div>`
                                  )
                                  .join('')}
                              </div>`
                            : ''
                        }
                        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
                          <input id="pyqOfficialAnsInput" class="inp" style="max-width:160px" placeholder="Official Ans (e.g. B)" value="${escapeHtml(
                            selPyq.correct_answer_raw || ''
                          )}" />
                          <button type="button" class="btn btn-sm btn-primary" data-pyq-decision="APPROVE">Approve PYQ</button>
                          <button type="button" class="btn btn-sm btn-outline" data-pyq-decision="REQUEST_CORRECTION">Request Correction</button>
                          <button type="button" class="btn btn-sm btn-outline" data-pyq-decision="REJECT">Reject</button>
                        </div>
                      </div>`
                    : ''
                }
              </div>`
        }
      </div>`;
    })()}

    ${(() => {
      const mcqItems = ((academicReviewState as any).mcqItems as any[]) || [];
      const mcqDist = ((academicReviewState as any).mcqDist as Record<string, number>) || {};
      const mcqBias = Boolean((academicReviewState as any).mcqBias);
      const selMcq = mcqItems.find((x) => x.id === (academicReviewState as any).selectedMcqId) || mcqItems[0];
      return `
      <div class="card pad mt-4" style="border:1px solid var(--border-2)">
        <div class="flex-b mb-3" style="flex-wrap:wrap;gap:8px">
          <div>
            <h4 class="h4" style="margin:0">Research MCQ Candidates (Five-Round Readiness)</h4>
            <div class="tiny" style="color:var(--text-3)">Version-bound human review for longitudinal round eligibility (no auto-approval)</div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap">
            <span class="badge grey">${mcqItems.length} shown</span>
            <span class="badge ${mcqBias ? 'coral' : 'teal'}">Dist A:${mcqDist.A ?? 0} B:${mcqDist.B ?? 0} C:${mcqDist.C ?? 0} D:${mcqDist.D ?? 0}</span>
          </div>
        </div>
        ${
          mcqItems.length === 0
            ? `<div class="tiny" style="color:var(--text-3)">No pending DRAFT MCQ candidates.</div>`
            : `<div style="display:grid;grid-template-columns:minmax(220px,1fr) minmax(300px,2fr);gap:12px">
                <div style="display:flex;flex-direction:column;gap:6px;max-height:240px;overflow-y:auto">
                  ${mcqItems
                    .map(
                      (m) => `
                    <button type="button" class="btn btn-sm ${selMcq?.id === m.id ? 'btn-primary' : 'btn-outline'}"
                      style="justify-content:flex-start;text-align:left" data-mcq-select="${escapeHtml(m.id)}">
                      <span>${escapeHtml(m.round_slot || 'UNSLOT')} · ${escapeHtml(String(m.question_text || '').slice(0, 48))}…</span>
                    </button>`
                    )
                    .join('')}
                </div>
                ${
                  selMcq
                    ? `<div>
                        <div class="flex-b mb-1">
                          <span class="badge indigo">${escapeHtml(selMcq.round_slot || 'GENERAL')}</span>
                          <span class="tiny muted">FP: ${escapeHtml(selMcq.content_fingerprint)}</span>
                        </div>
                        <p class="small mb-2"><b>${escapeHtml(selMcq.question_text)}</b></p>
                        <div class="tiny mb-2">
                          A: ${escapeHtml(selMcq.options?.A || '')} · B: ${escapeHtml(selMcq.options?.B || '')}<br/>
                          C: ${escapeHtml(selMcq.options?.C || '')} · D: ${escapeHtml(selMcq.options?.D || '')}<br/>
                          <b>Key: ${escapeHtml(selMcq.correct_option)}</b> · Lang: ${escapeHtml(selMcq.language || 'MISSING')} · Src: ${escapeHtml(selMcq.source_content_id || 'MISSING')}
                        </div>
                        <div class="tiny mb-2" style="color:var(--text-2)"><b>Explanation:</b> ${escapeHtml(selMcq.explanation || 'MISSING')}</div>
                        ${
                          selMcq.quality_flags?.length
                            ? `<div class="tiny mb-2" style="color:var(--coral)">Flags: ${escapeHtml(selMcq.quality_flags.join(', '))}</div>`
                            : `<div class="tiny mb-2" style="color:var(--green)">Structural quality checks passed (awaiting human judgment)</div>`
                        }
                        <div style="display:flex;gap:8px;flex-wrap:wrap">
                          <button type="button" class="btn btn-sm btn-primary" data-mcq-decision="APPROVE" data-mcq-formal="true">Approve (Formal Research)</button>
                          <button type="button" class="btn btn-sm btn-outline" data-mcq-decision="APPROVE" data-mcq-formal="false">Approve (Practice Only)</button>
                          <button type="button" class="btn btn-sm btn-outline" data-mcq-decision="REQUEST_CORRECTION">Request Correction</button>
                          <button type="button" class="btn btn-sm btn-outline" data-mcq-decision="REJECT">Reject</button>
                        </div>
                      </div>`
                    : ''
                }
              </div>`
        }
      </div>`;
    })()}
  </section>`;
}

export function bindAcademicContentReviewEvents(rerender: () => void): void {
  if (!document.getElementById('academicContentReviewPanel')) return;

  if (!acLoadedOnce && !academicReviewState.loading) {
    loadAcademicReviewQueue().then(() => rerender());
    return;
  }

  const stSel = document.getElementById('acStatusFilter') as HTMLSelectElement | null;
  if (stSel) {
    stSel.onchange = async () => {
      academicReviewState.statusFilter = stSel.value;
      await loadAcademicReviewQueue(true);
      rerender();
    };
  }

  const subSel = document.getElementById('acSubjectFilter') as HTMLSelectElement | null;
  if (subSel) {
    subSel.onchange = () => {
      academicReviewState.subjectFilter = subSel.value;
      rerender();
    };
  }

  const issueSel = document.getElementById('acIssueTypeFilter') as HTMLSelectElement | null;
  if (issueSel) {
    issueSel.onchange = async () => {
      academicReviewState.issueTypeFilter = issueSel.value;
      academicReviewState.offset = 0;
      await loadAcademicReviewQueue(true);
      rerender();
    };
  }

  const searchInp = document.getElementById('acSearchInput') as HTMLInputElement | null;
  if (searchInp) {
    searchInp.onchange = async () => {
      academicReviewState.searchQuery = searchInp.value;
      academicReviewState.offset = 0;
      await loadAcademicReviewQueue(true);
      rerender();
    };
  }

  const btnPrev = document.getElementById('btnAcPrevPage');
  if (btnPrev) {
    btnPrev.onclick = async () => {
      academicReviewState.offset = Math.max(0, academicReviewState.offset - academicReviewState.limit);
      await loadAcademicReviewQueue(true);
      rerender();
    };
  }

  const btnNext = document.getElementById('btnAcNextPage');
  if (btnNext) {
    btnNext.onclick = async () => {
      academicReviewState.offset += academicReviewState.limit;
      await loadAcademicReviewQueue(true);
      rerender();
    };
  }

  const btnRef = document.getElementById('btnAcRefresh');
  if (btnRef) {
    btnRef.onclick = async () => {
      await loadAcademicReviewQueue(true);
      rerender();
    };
  }

  document.querySelectorAll<HTMLButtonElement>('button[data-ac-select]').forEach((btn) => {
    btn.onclick = () => {
      const id = btn.getAttribute('data-ac-select');
      academicReviewState.selectedId = id;
      const found = academicReviewState.items.find((i) => i.content_id === id);
      academicReviewState.correctedTextDraft = found ? found.content_text : '';
      rerender();
    };
  });

  document.querySelectorAll<HTMLButtonElement>('button[data-ac-decision]').forEach((btn) => {
    btn.onclick = async () => {
      const decision = btn.getAttribute('data-ac-decision') || '';
      const selected = academicReviewState.items.find(
        (i) => i.content_id === academicReviewState.selectedId
      );
      if (!selected || academicReviewState.submitting) return;

      const corrEl = document.getElementById('acCorrectedText') as HTMLTextAreaElement | null;
      const notesEl = document.getElementById('acNotes') as HTMLInputElement | null;
      const learnEl = document.getElementById('acEligLearn') as HTMLInputElement | null;
      const pracEl = document.getElementById('acEligPractice') as HTMLInputElement | null;
      const qgenEl = document.getElementById('acEligQgen') as HTMLInputElement | null;
      const resEl = document.getElementById('acEligResearch') as HTMLInputElement | null;

      academicReviewState.submitting = true;
      academicReviewState.error = null;
      rerender();
      try {
        await request(`/academic-review/${encodeURIComponent(selected.content_id)}/decision`, {
          method: 'POST',
          body: JSON.stringify({
            decision,
            notes: notesEl ? notesEl.value : '',
            corrected_text: corrEl ? corrEl.value : undefined,
            expected_version: selected.content_version,
            student_learning: learnEl ? learnEl.checked : false,
            operational_practice: pracEl ? pracEl.checked : false,
            question_generation: qgenEl ? qgenEl.checked : false,
            formal_research: resEl ? resEl.checked : false,
          }),
        });
        await loadAcademicReviewQueue(true);
      } catch (err: any) {
        academicReviewState.error = err?.message || 'Review submission failed.';
      } finally {
        academicReviewState.submitting = false;
        rerender();
      }
    };
  });

  if (typeof document !== 'undefined') {
    const panel = document.getElementById('academicContentReviewPanel');
    if (panel) void hydrateProtectedAssetImages(panel);
  }

  document.querySelectorAll<HTMLButtonElement>('button[data-pyq-select]').forEach((btn) => {
    btn.onclick = () => {
      (academicReviewState as any).selectedPyqId = btn.getAttribute('data-pyq-select') || '';
      rerender();
    };
  });

  document.querySelectorAll<HTMLButtonElement>('button[data-pyq-decision]').forEach((btn) => {
    btn.onclick = async () => {
      const decision = btn.getAttribute('data-pyq-decision') || '';
      const qid = (academicReviewState as any).selectedPyqId;
      if (!qid || academicReviewState.submitting) return;
      const ansEl = document.getElementById('pyqOfficialAnsInput') as HTMLInputElement | null;
      academicReviewState.submitting = true;
      academicReviewState.error = null;
      rerender();
      try {
        await request(`/academic-review/pyq/${encodeURIComponent(qid)}/decision`, {
          method: 'POST',
          body: JSON.stringify({
            decision,
            official_answer: ansEl ? ansEl.value.trim() || undefined : undefined,
          }),
        });
        await loadAcademicReviewQueue(true);
      } catch (err: any) {
        academicReviewState.error = err?.message || 'PYQ review submission failed.';
      } finally {
        academicReviewState.submitting = false;
        rerender();
      }
    };
  });

  document.querySelectorAll<HTMLButtonElement>('button[data-mcq-select]').forEach((btn) => {
    btn.onclick = () => {
      (academicReviewState as any).selectedMcqId = btn.getAttribute('data-mcq-select') || '';
      rerender();
    };
  });

  document.querySelectorAll<HTMLButtonElement>('button[data-mcq-decision]').forEach((btn) => {
    btn.onclick = async () => {
      const decision = btn.getAttribute('data-mcq-decision') || '';
      const formal = btn.getAttribute('data-mcq-formal') === 'true';
      const qid = (academicReviewState as any).selectedMcqId;
      const mcqItems = ((academicReviewState as any).mcqItems as any[]) || [];
      const item = mcqItems.find((x) => x.id === qid);
      if (!qid || !item || academicReviewState.submitting) return;
      academicReviewState.submitting = true;
      academicReviewState.error = null;
      rerender();
      try {
        await request(`/academic-review/mcq/${encodeURIComponent(qid)}/decision`, {
          method: 'POST',
          body: JSON.stringify({
            decision,
            expected_content_fingerprint: item.content_fingerprint,
            formal_assessment_eligible: formal,
          }),
        });
        await loadAcademicReviewQueue(true);
      } catch (err: any) {
        academicReviewState.error = err?.message || 'MCQ review submission failed.';
      } finally {
        academicReviewState.submitting = false;
        rerender();
      }
    };
  });
}
