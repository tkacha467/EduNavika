// Student Previous-Year Papers (PYQs) Workspace (EI-7B.4 — Unified Catalogue)

import {
  chapterExamService,
  PyqCataloguePaperItem,
  PyqCatalogueQuestionItem,
  PyqPaperRecord,
  PyqConceptStatItem,
} from '../../services/chapterExamService';
import { examWorkspaceState } from './ExamWorkspace';
import { escapeHtml } from '../../utils/sanitize';

declare const window: any;

export type PyqNavMode = 'PAPER_ARCHIVE' | 'SYLLABUS_EXPLORER';

export interface PyqWorkspaceUIState {
  loading: boolean;
  actionBusy: boolean;
  error: string | null;
  mode: PyqNavMode;
  selectedFamily: 'NEET_UG' | 'JEE_MAIN' | 'JEE_ADVANCED' | string;
  selectedYear: number | null;
  filterDate: string;
  filterSession: string;
  filterShift: string;
  filterPaper: string;
  filterLanguage: string;
  filterSubjectId: string;
  filterChapterId: string;
  filterTopicId: string;
  filterQuestionType: string;
  filterEligibility: string;
  searchQuery: string;
  page: number;
  pageSize: number;
  totalPages: number;
  totalUniqueQuestions: number;
  unmappedQuestionsTotal: number;
  unresolvedIdentityTotal: number;
  publicationEligibleCount: number;
  cataloguePapers: PyqCataloguePaperItem[];
  catalogueQuestions: PyqCatalogueQuestionItem[];
  papers: PyqPaperRecord[];
  conceptStats: PyqConceptStatItem[];
  interpretationNote: string;
}

export const pyqWorkspaceState: PyqWorkspaceUIState = {
  loading: false,
  actionBusy: false,
  error: null,
  mode: 'PAPER_ARCHIVE',
  selectedFamily: 'NEET_UG',
  selectedYear: null,
  filterDate: '',
  filterSession: '',
  filterShift: '',
  filterPaper: '',
  filterLanguage: '',
  filterSubjectId: '',
  filterChapterId: '',
  filterTopicId: '',
  filterQuestionType: '',
  filterEligibility: '',
  searchQuery: '',
  page: 1,
  pageSize: 12,
  totalPages: 1,
  totalUniqueQuestions: 0,
  unmappedQuestionsTotal: 0,
  unresolvedIdentityTotal: 0,
  publicationEligibleCount: 0,
  cataloguePapers: [],
  catalogueQuestions: [],
  papers: [],
  conceptStats: [],
  interpretationNote: '',
};

let pyqLoadedOnce = false;
let pyqEpoch = 0;
let pyqRequestSeq = 0;

export function resetPyqWorkspaceCache(): void {
  pyqEpoch += 1;
  pyqRequestSeq += 1;
  pyqLoadedOnce = false;
  pyqWorkspaceState.loading = false;
  pyqWorkspaceState.actionBusy = false;
  pyqWorkspaceState.error = null;
  pyqWorkspaceState.mode = 'PAPER_ARCHIVE';
  pyqWorkspaceState.selectedFamily = 'NEET_UG';
  pyqWorkspaceState.selectedYear = null;
  pyqWorkspaceState.filterDate = '';
  pyqWorkspaceState.filterSession = '';
  pyqWorkspaceState.filterShift = '';
  pyqWorkspaceState.filterPaper = '';
  pyqWorkspaceState.filterLanguage = '';
  pyqWorkspaceState.filterSubjectId = '';
  pyqWorkspaceState.filterChapterId = '';
  pyqWorkspaceState.filterTopicId = '';
  pyqWorkspaceState.filterQuestionType = '';
  pyqWorkspaceState.filterEligibility = '';
  pyqWorkspaceState.searchQuery = '';
  pyqWorkspaceState.page = 1;
  pyqWorkspaceState.totalPages = 1;
  pyqWorkspaceState.totalUniqueQuestions = 0;
  pyqWorkspaceState.unmappedQuestionsTotal = 0;
  pyqWorkspaceState.unresolvedIdentityTotal = 0;
  pyqWorkspaceState.publicationEligibleCount = 0;
  pyqWorkspaceState.cataloguePapers = [];
  pyqWorkspaceState.catalogueQuestions = [];
  pyqWorkspaceState.papers = [];
  pyqWorkspaceState.conceptStats = [];
  pyqWorkspaceState.interpretationNote = '';
}

export async function loadPyqWorkspace(force = false): Promise<void> {
  if (pyqLoadedOnce && !force && pyqWorkspaceState.papers.length > 0 && pyqWorkspaceState.cataloguePapers.length > 0) {
    return;
  }

  const myEpoch = pyqEpoch;
  const mySeq = ++pyqRequestSeq;
  pyqWorkspaceState.loading = true;
  pyqWorkspaceState.error = null;

  try {
    const [catResp, papersResp, statsResp] = await Promise.all([
      chapterExamService.getPyqCatalogue({
        exam_code: pyqWorkspaceState.selectedFamily || undefined,
        year: pyqWorkspaceState.selectedYear ?? undefined,
        exam_date: pyqWorkspaceState.filterDate || undefined,
        session: pyqWorkspaceState.filterSession || undefined,
        shift: pyqWorkspaceState.filterShift || undefined,
        paper: pyqWorkspaceState.filterPaper || undefined,
        language: pyqWorkspaceState.filterLanguage || undefined,
        subject_id: pyqWorkspaceState.filterSubjectId || undefined,
        chapter_id: pyqWorkspaceState.filterChapterId || undefined,
        topic_id: pyqWorkspaceState.filterTopicId || undefined,
        question_type: pyqWorkspaceState.filterQuestionType || undefined,
        eligibility: pyqWorkspaceState.filterEligibility || undefined,
        page: pyqWorkspaceState.page,
        page_size: pyqWorkspaceState.pageSize,
      }),
      chapterExamService.getPyqPapers(),
      chapterExamService.getPyqConceptStats(),
    ]);

    // Drop stale responses after filter change or account switch
    if (myEpoch !== pyqEpoch || mySeq !== pyqRequestSeq) return;

    pyqWorkspaceState.cataloguePapers = catResp.papers || [];
    pyqWorkspaceState.catalogueQuestions = catResp.questions || [];
    pyqWorkspaceState.totalPages = Math.max(1, catResp.pagination?.total_pages || 1);
    pyqWorkspaceState.totalUniqueQuestions = catResp.summary?.total_unique_questions ?? 0;
    pyqWorkspaceState.unmappedQuestionsTotal = catResp.summary?.unmapped_questions_total ?? 0;
    pyqWorkspaceState.unresolvedIdentityTotal = catResp.summary?.unresolved_identity_questions_total ?? 0;
    pyqWorkspaceState.publicationEligibleCount = catResp.summary?.publication_eligible_count ?? 0;

    pyqWorkspaceState.papers = papersResp.papers || [];
    pyqWorkspaceState.conceptStats = statsResp.concepts || [];
    pyqWorkspaceState.interpretationNote = statsResp.interpretation_note || '';
    pyqLoadedOnce = true;
  } catch (err: any) {
    if (myEpoch !== pyqEpoch || mySeq !== pyqRequestSeq) return;
    pyqWorkspaceState.error = err?.message || 'Unable to load previous-year catalogue.';
  } finally {
    if (myEpoch === pyqEpoch && mySeq === pyqRequestSeq) {
      pyqWorkspaceState.loading = false;
    }
  }
}

function renderAvailabilityBadge(status: string): string {
  switch (status) {
    case 'COMPLETE_VERIFIED':
      return '<span class="badge green" style="background:#dcfce7;color:#166534">Complete &amp; Verified</span>';
    case 'PARTIALLY_VERIFIED':
      return '<span class="badge indigo" style="background:#e0e7ff;color:#3730a3">Partially Verified</span>';
    case 'LOCAL_PDF_ONLY':
    case 'LOCAL_PDF_AVAILABLE':
      return '<span class="badge amber" style="background:#fef3c7;color:#92400e">Local PDF · Key Pending</span>';
    default:
      return '<span class="badge grey" style="background:#f1f5f9;color:#475569">Unavailable Locally</span>';
  }
}

function renderStatusPill(label: string, value: string): string {
  const up = (value || 'UNKNOWN').toUpperCase();
  let bg = '#f1f5f9';
  let fg = '#475569';
  if (up === 'VERIFIED' || up === 'CLEARED' || up === 'MAPPED' || up === 'PUBLICATION_ELIGIBLE' || up === 'LICENSED_EDUCATIONAL') {
    bg = '#dcfce7';
    fg = '#166534';
  } else if (up === 'PENDING_LEGAL_REVIEW' || up === 'UNVERIFIED_OR_PENDING' || up === 'REVIEW_PENDING' || up === 'LOCAL_PDF_AVAILABLE') {
    bg = '#fef3c7';
    fg = '#92400e';
  } else if (up === 'UNMAPPED' || up === 'QUARANTINED' || up === 'RESTRICTED' || up === 'FORBIDDEN' || up === 'MISSING') {
    bg = '#fee2e2';
    fg = '#991b1b';
  }
  return `<span class="badge" style="background:${bg};color:${fg};font-size:11px;padding:2px 7px;border-radius:999px">${escapeHtml(
    label
  )}: ${escapeHtml(up.replace(/_/g, ' '))}</span>`;
}

function renderSkeletonGrid(): string {
  return `
  <div class="pyq-skel-grid" aria-busy="true" aria-label="Loading PYQ catalogue" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:14px">
    ${[1, 2, 3]
      .map(
        () => `
      <div class="card pad pyq-skel-card" style="height:140px;display:flex;flex-direction:column;gap:10px">
        <div style="height:16px;width:55%;background:var(--border-2,#e2e8f0);border-radius:6px"></div>
        <div style="height:12px;width:85%;background:var(--border-2,#e2e8f0);border-radius:6px"></div>
        <div style="height:12px;width:45%;background:var(--border-2,#e2e8f0);border-radius:6px"></div>
      </div>`
      )
      .join('')}
  </div>`;
}

function renderPaperArchiveSection(): string {
  const familyPapers = pyqWorkspaceState.papers.filter(
    (p) => p.exam_family === pyqWorkspaceState.selectedFamily
  );
  const years = Array.from(new Set(familyPapers.map((p) => p.year))).sort((a, b) => b - a);
  const search = pyqWorkspaceState.searchQuery.trim().toLowerCase();

  const filteredPapers = familyPapers.filter((p) => {
    if (pyqWorkspaceState.selectedYear !== null && p.year !== pyqWorkspaceState.selectedYear) return false;
    if (pyqWorkspaceState.filterSession && !(p.session || '').toLowerCase().includes(pyqWorkspaceState.filterSession.toLowerCase())) return false;
    if (pyqWorkspaceState.filterShift && !(p.shift || '').toLowerCase().includes(pyqWorkspaceState.filterShift.toLowerCase())) return false;
    if (pyqWorkspaceState.filterPaper && !(p.paper_code || '').toUpperCase().includes(pyqWorkspaceState.filterPaper.toUpperCase())) return false;
    if (pyqWorkspaceState.filterLanguage && (p.language || '').toUpperCase() !== pyqWorkspaceState.filterLanguage.toUpperCase()) return false;
    if (search) {
      const hay = `${p.year} ${p.session} ${p.shift} ${p.paper_code} ${p.examination_authority}`.toLowerCase();
      if (!hay.includes(search)) return false;
    }
    return true;
  });

  const verifiedPaperCount = familyPapers.filter((p) => p.verified_question_count > 0).length;

  return `
    <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:14px">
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

    <div class="card pad mb-4" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px;background:var(--surface-2,#f8fafc)">
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Date
        <input id="pyqFilterDate" type="date" value="${escapeHtml(pyqWorkspaceState.filterDate)}" class="input" aria-label="Filter by exam date" />
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Session
        <input id="pyqFilterSession" type="text" placeholder="e.g. Jan, Main" value="${escapeHtml(pyqWorkspaceState.filterSession)}" class="input" aria-label="Filter by session" />
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Shift
        <input id="pyqFilterShift" type="text" placeholder="e.g. Single, Paper 1" value="${escapeHtml(pyqWorkspaceState.filterShift)}" class="input" aria-label="Filter by shift" />
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Paper
        <input id="pyqFilterPaper" type="text" placeholder="e.g. P1, M4" value="${escapeHtml(pyqWorkspaceState.filterPaper)}" class="input" aria-label="Filter by paper" />
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Language
        <select id="pyqFilterLang" class="input" aria-label="Filter by language">
          <option value="">All</option>
          <option value="EN" ${pyqWorkspaceState.filterLanguage === 'EN' ? 'selected' : ''}>English (EN)</option>
          <option value="HI" ${pyqWorkspaceState.filterLanguage === 'HI' ? 'selected' : ''}>Hindi (HI)</option>
        </select>
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Search
        <input id="pyqSearchInput" type="search" placeholder="Search papers..." value="${escapeHtml(pyqWorkspaceState.searchQuery)}" class="input" aria-label="Search PYQ papers" />
      </label>
    </div>

    <div class="card pad mb-4" style="font-size:13px;background:var(--surface-2,#f8fafc)">
      Showing <strong>${filteredPapers.length}</strong> ${escapeHtml(
        pyqWorkspaceState.selectedFamily.replace(/_/g, ' ')
      )} paper slots · <strong>${verifiedPaperCount}</strong> with verified rights-cleared questions.
    </div>

    ${
      filteredPapers.length === 0
        ? `<div class="card pad-lg" role="status" style="text-align:center;color:var(--text-2)">
            <strong>No matching papers found.</strong>
            <div class="tiny mt-1">Adjust your year, session, shift, paper, or language filters.</div>
            <button type="button" class="btn btn-xs btn-outline mt-3" id="pyqClearFiltersBtn">Reset Filters</button>
          </div>`
        : `<div class="grid g-2 mb-6" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(310px,1fr));gap:14px">
            ${filteredPapers
              .map(
                (p) => `
              <div class="card pad pyq-fade-in" style="display:flex;flex-direction:column;justify-content:space-between;gap:10px">
                <div>
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px">
                    <span style="font-weight:800;font-size:14.5px">${p.year} · ${escapeHtml(p.session)} (${escapeHtml(p.paper_code)})</span>
                    ${renderAvailabilityBadge(p.availability_status)}
                  </div>
                  <div class="tiny" style="color:var(--text-2);margin-bottom:4px">
                    Authority: ${escapeHtml(p.examination_authority)} · Shift: ${escapeHtml(p.shift)} · Lang: ${escapeHtml(p.language)}
                  </div>
                  <div style="display:flex;gap:5px;flex-wrap:wrap;margin:6px 0">
                    ${renderStatusPill('Key', p.official_answer_key_verified ? 'VERIFIED' : 'UNVERIFIED')}
                    ${renderStatusPill('Marking', p.marking_scheme?.rule ? 'VERIFIED' : 'UNVERIFIED_OR_PENDING')}
                    ${renderStatusPill('Rights', p.simulation_eligible ? 'CLEARED' : 'PENDING_LEGAL_REVIEW')}
                  </div>
                  <div class="tiny" style="color:var(--text-3);margin-bottom:6px">
                    Marking: ${escapeHtml(p.marking_scheme?.rule || 'Unresolved')} · Verified Qs: <strong>${p.verified_question_count}</strong>${
                      p.review_pending_count > 0 ? ` · Review Pending: ${p.review_pending_count}` : ''
                    }
                  </div>
                  <a href="${escapeHtml(p.source_url)}" target="_blank" rel="noopener noreferrer" class="tiny" style="color:var(--primary,#4f46e5)">Official Archive Reference ↗</a>
                </div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;padding-top:8px;border-top:1px solid var(--border-2)">
                  ${
                    p.simulation_eligible
                      ? `<button type="button" class="btn btn-xs btn-primary" data-pyq-start="${escapeHtml(p.paper_identifier)}" data-pyq-sim="true" ${
                          pyqWorkspaceState.actionBusy ? 'disabled' : ''
                        }>Start Full Simulation</button>`
                      : `<button type="button" class="btn btn-xs btn-outline" disabled title="Complete verified paper, official final key, and cleared rights required">Simulation Unavailable</button>`
                  }
                  ${
                    p.verified_question_count > 0
                      ? `<button type="button" class="btn btn-xs btn-outline" data-pyq-start="${escapeHtml(p.paper_identifier)}" data-pyq-sim="false" ${
                          pyqWorkspaceState.actionBusy ? 'disabled' : ''
                        }>Practice Verified Qs (${p.verified_question_count})</button>`
                      : `<button type="button" class="btn btn-xs btn-outline" disabled>Practice Unavailable</button>`
                  }
                </div>
              </div>`
              )
              .join('')}
          </div>`
    }`;
}

function renderSyllabusExplorerSection(): string {
  const qs = pyqWorkspaceState.catalogueQuestions;
  const search = pyqWorkspaceState.searchQuery.trim().toLowerCase();
  const visibleQs = search
    ? qs.filter((q) => {
        const hay = `${q.exam_code} ${q.year || ''} ${q.subject_code || ''} ${q.question_type} ${q.canonical_question_id}`.toLowerCase();
        return hay.includes(search);
      })
    : qs;

  return `
    <div class="card pad mb-4" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;background:var(--surface-2,#f8fafc)">
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Subject ID
        <input id="pyqFilterSubject" type="text" placeholder="Optional subject ID" value="${escapeHtml(pyqWorkspaceState.filterSubjectId)}" class="input" aria-label="Filter by subject" />
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Chapter ID
        <input id="pyqFilterChapter" type="text" placeholder="Optional chapter ID" value="${escapeHtml(pyqWorkspaceState.filterChapterId)}" class="input" aria-label="Filter by chapter" />
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Topic ID
        <input id="pyqFilterTopic" type="text" placeholder="Optional topic ID" value="${escapeHtml(pyqWorkspaceState.filterTopicId)}" class="input" aria-label="Filter by topic" />
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Question Type
        <select id="pyqFilterQType" class="input" aria-label="Filter by question type">
          <option value="">All Types</option>
          <option value="SCQ" ${pyqWorkspaceState.filterQuestionType === 'SCQ' ? 'selected' : ''}>SCQ</option>
          <option value="MCQ_MULTIPLE" ${pyqWorkspaceState.filterQuestionType === 'MCQ_MULTIPLE' ? 'selected' : ''}>MCQ Multiple</option>
          <option value="NUMERICAL" ${pyqWorkspaceState.filterQuestionType === 'NUMERICAL' ? 'selected' : ''}>Numerical</option>
          <option value="MATCHING" ${pyqWorkspaceState.filterQuestionType === 'MATCHING' ? 'selected' : ''}>Matching</option>
        </select>
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Eligibility
        <select id="pyqFilterEligibility" class="input" aria-label="Filter by eligibility">
          <option value="">All Statuses</option>
          <option value="PUBLICATION_ELIGIBLE" ${pyqWorkspaceState.filterEligibility === 'PUBLICATION_ELIGIBLE' ? 'selected' : ''}>Publication Eligible</option>
          <option value="KEY_VERIFIED_RIGHTS_PENDING" ${pyqWorkspaceState.filterEligibility === 'KEY_VERIFIED_RIGHTS_PENDING' ? 'selected' : ''}>Key Verified · Rights Pending</option>
          <option value="EXTRACTED_UNVERIFIED" ${pyqWorkspaceState.filterEligibility === 'EXTRACTED_UNVERIFIED' ? 'selected' : ''}>Extracted Unverified</option>
          <option value="QUARANTINED" ${pyqWorkspaceState.filterEligibility === 'QUARANTINED' ? 'selected' : ''}>Quarantined</option>
          <option value="UNMAPPED" ${pyqWorkspaceState.filterEligibility === 'UNMAPPED' ? 'selected' : ''}>Unmapped Only</option>
        </select>
      </label>
      <label class="tiny" style="display:flex;flex-direction:column;gap:4px">Search
        <input id="pyqSearchInput" type="search" placeholder="Search catalogue..." value="${escapeHtml(pyqWorkspaceState.searchQuery)}" class="input" aria-label="Search PYQ questions" />
      </label>
    </div>

    <div class="card pad mb-4" style="font-size:12.5px;display:flex;gap:14px;flex-wrap:wrap;background:var(--surface-2,#f8fafc)">
      <span>Unique Qs: <strong>${pyqWorkspaceState.totalUniqueQuestions}</strong></span>
      <span>Publication Eligible: <strong>${pyqWorkspaceState.publicationEligibleCount}</strong></span>
      <span>Unmapped: <strong>${pyqWorkspaceState.unmappedQuestionsTotal}</strong></span>
      <span>Unresolved Identity: <strong>${pyqWorkspaceState.unresolvedIdentityTotal}</strong></span>
    </div>

    ${
      visibleQs.length === 0
        ? `<div class="card pad-lg" role="status" style="text-align:center;color:var(--text-2)">
            <strong>No catalogue questions match the current filters.</strong>
            <div class="tiny mt-1">Ineligible, rights-pending, and unmapped items are never fabricated into playable questions.</div>
            <button type="button" class="btn btn-xs btn-outline mt-3" id="pyqClearFiltersBtn">Reset Filters</button>
          </div>`
        : `<div class="grid g-2 mb-4" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px">
            ${visibleQs
              .map(
                (q) => `
              <div class="card pad pyq-fade-in" style="display:flex;flex-direction:column;gap:8px">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                  <strong style="font-size:13.5px">${escapeHtml(q.exam_code.replace(/_/g, ' '))} ${q.year ?? ''} · ${escapeHtml(q.paper || 'P?')} Q${q.official_question_number ?? '?'}</strong>
                  <span class="badge grey" style="font-size:11px">${escapeHtml(q.question_type)}</span>
                </div>
                <div class="tiny" style="color:var(--text-2)">
                  Subject: ${escapeHtml(q.subject_code || 'Unmapped')} · Languages: ${escapeHtml((q.available_languages || [q.language]).join(', '))}
                  ${q.variant_count > 1 ? `(${q.variant_count} variants deduplicated)` : ''}
                </div>
                <div style="display:flex;gap:5px;flex-wrap:wrap">
                  ${renderStatusPill('Avail', q.availability_status)}
                  ${renderStatusPill('Verify', q.answer_verification_status)}
                  ${renderStatusPill('Map', q.curriculum_mapping_status)}
                  ${renderStatusPill('Policy', q.marking_policy_status)}
                  ${renderStatusPill('Rights', q.publication_rights_status)}
                </div>
                ${
                  q.publication_eligible && q.question_text
                    ? `<div class="tiny" style="color:var(--text-1);padding:6px 8px;background:var(--surface-2,#f8fafc);border-radius:6px">${escapeHtml(q.question_text)}</div>`
                    : `<div class="tiny" style="color:var(--text-3)">Restricted metadata only — question content unavailable until verified and rights-cleared.</div>`
                }
                <div style="padding-top:6px;border-top:1px solid var(--border-2);display:flex;justify-content:flex-end">
                  <button type="button" class="btn btn-xs ${q.publication_eligible ? 'btn-primary' : 'btn-outline'}" ${
                    q.publication_eligible && !pyqWorkspaceState.actionBusy ? `data-pyq-qpractice="${escapeHtml(q.question_id)}"` : 'disabled title="Requires verified key, clean quarantine, and cleared publication rights"'
                  }>${q.publication_eligible ? 'Practice Eligible Question' : 'Practice Disabled'}</button>
                </div>
              </div>`
              )
              .join('')}
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:18px">
            <button type="button" class="btn btn-xs btn-outline" data-pyq-page="${pyqWorkspaceState.page - 1}" ${
              pyqWorkspaceState.page <= 1 ? 'disabled' : ''
            }>← Previous</button>
            <span class="tiny">Page <strong>${pyqWorkspaceState.page}</strong> of <strong>${pyqWorkspaceState.totalPages}</strong></span>
            <button type="button" class="btn btn-xs btn-outline" data-pyq-page="${pyqWorkspaceState.page + 1}" ${
              pyqWorkspaceState.page >= pyqWorkspaceState.totalPages ? 'disabled' : ''
            }>Next →</button>
          </div>`
    }`;
}

export function renderStudentPyqWorkspace(): string {
  return `
  <style>
    @keyframes pyqFadeIn { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }
    .pyq-fade-in { animation: pyqFadeIn 180ms ease-out; }
    @media (prefers-reduced-motion: reduce) {
      .pyq-fade-in, .pyq-skel-card { animation: none !important; transition: none !important; }
    }
  </style>
  <div class="page" id="pyqWorkspaceContainer">
    <div class="page-head mb-5">
      <div class="tiny" style="color:var(--text-3);font-weight:700">2015–2026 Examination Archive</div>
      <h1 class="h2" style="margin:2px 0">Previous-Year Papers (PYQs)</h1>
      <p style="font-size:13.5px;color:var(--text-2);margin:0">
        Practice and simulations are enabled only when questions are verified, mapped, policy-bound, and legally cleared for publication.
      </p>
    </div>

    ${
      pyqWorkspaceState.error
        ? `<div class="card pad mb-4" role="alert" style="border-left:4px solid #dc2626;color:#991b1b;background:#fef2f2;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
            <span>${escapeHtml(pyqWorkspaceState.error)}</span>
            <button type="button" class="btn btn-xs btn-outline" id="pyqRetryBtn">Retry</button>
          </div>`
        : ''
    }

    <div role="tablist" aria-label="PYQ navigation mode" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px">
      <button type="button" role="tab" aria-selected="${pyqWorkspaceState.mode === 'PAPER_ARCHIVE'}" class="btn ${
        pyqWorkspaceState.mode === 'PAPER_ARCHIVE' ? 'btn-primary' : 'btn-outline'
      }" data-pyq-mode="PAPER_ARCHIVE">Paper Archive</button>
      <button type="button" role="tab" aria-selected="${pyqWorkspaceState.mode === 'SYLLABUS_EXPLORER'}" class="btn ${
        pyqWorkspaceState.mode === 'SYLLABUS_EXPLORER' ? 'btn-primary' : 'btn-outline'
      }" data-pyq-mode="SYLLABUS_EXPLORER">Syllabus Explorer</button>
    </div>

    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px" aria-label="Examination family">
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

    ${
      pyqWorkspaceState.loading
        ? renderSkeletonGrid()
        : pyqWorkspaceState.mode === 'PAPER_ARCHIVE'
          ? renderPaperArchiveSection()
          : renderSyllabusExplorerSection()
    }

    <div class="card pad mt-4">
      <h3 class="h4 mb-2">Historical Concept Coverage (Verified &amp; Rights-Cleared Corpus)</h3>
      <p class="tiny mb-3" style="color:var(--text-3)">${escapeHtml(
        pyqWorkspaceState.interpretationNote ||
          'Normalized across verified, rights-cleared, mapped papers only. Does not predict future exam probabilities.'
      )}</p>
      ${
        pyqWorkspaceState.conceptStats.length === 0
          ? `<div class="tiny">No verified, rights-cleared, mapped PYQ concept statistics available yet.</div>`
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
  const container = document.getElementById('pyqWorkspaceContainer');
  if (!container) return;

  if (!pyqLoadedOnce && !pyqWorkspaceState.loading && !pyqWorkspaceState.error) {
    loadPyqWorkspace().then(() => rerender());
    return;
  }

  const refresh = () => {
    loadPyqWorkspace(true).then(() => rerender());
  };

  document.getElementById('pyqRetryBtn')?.addEventListener('click', refresh);

  document.getElementById('pyqClearFiltersBtn')?.addEventListener('click', () => {
    pyqWorkspaceState.selectedYear = null;
    pyqWorkspaceState.filterDate = '';
    pyqWorkspaceState.filterSession = '';
    pyqWorkspaceState.filterShift = '';
    pyqWorkspaceState.filterPaper = '';
    pyqWorkspaceState.filterLanguage = '';
    pyqWorkspaceState.filterSubjectId = '';
    pyqWorkspaceState.filterChapterId = '';
    pyqWorkspaceState.filterTopicId = '';
    pyqWorkspaceState.filterQuestionType = '';
    pyqWorkspaceState.filterEligibility = '';
    pyqWorkspaceState.searchQuery = '';
    pyqWorkspaceState.page = 1;
    refresh();
  });

  const modeTabs = Array.from(container.querySelectorAll<HTMLButtonElement>('button[data-pyq-mode]'));
  modeTabs.forEach((btn, idx) => {
    btn.onclick = () => {
      pyqWorkspaceState.mode = (btn.getAttribute('data-pyq-mode') as PyqNavMode) || 'PAPER_ARCHIVE';
      pyqWorkspaceState.page = 1;
      refresh();
    };
    btn.onkeydown = (ev) => {
      if (ev.key === 'ArrowRight' || ev.key === 'ArrowLeft') {
        ev.preventDefault();
        const nextIdx = (idx + (ev.key === 'ArrowRight' ? 1 : modeTabs.length - 1)) % modeTabs.length;
        modeTabs[nextIdx]?.focus();
        modeTabs[nextIdx]?.click();
      }
    };
  });

  container.querySelectorAll<HTMLButtonElement>('button[data-pyq-family]').forEach((btn) => {
    btn.onclick = () => {
      pyqWorkspaceState.selectedFamily = btn.getAttribute('data-pyq-family') || 'NEET_UG';
      pyqWorkspaceState.selectedYear = null;
      pyqWorkspaceState.page = 1;
      refresh();
    };
  });

  container.querySelectorAll<HTMLButtonElement>('button[data-pyq-year]').forEach((btn) => {
    btn.onclick = () => {
      const val = btn.getAttribute('data-pyq-year');
      pyqWorkspaceState.selectedYear = val === 'ALL' || !val ? null : Number(val);
      pyqWorkspaceState.page = 1;
      refresh();
    };
  });

  container.querySelectorAll<HTMLButtonElement>('button[data-pyq-page]').forEach((btn) => {
    btn.onclick = () => {
      const p = Number(btn.getAttribute('data-pyq-page') || '1');
      if (p >= 1 && p <= pyqWorkspaceState.totalPages) {
        pyqWorkspaceState.page = p;
        refresh();
      }
    };
  });

  const bindInput = (id: string, onChange: (val: string) => void, refetch = false) => {
    const el = document.getElementById(id) as HTMLInputElement | HTMLSelectElement | null;
    if (!el) return;
    el.onchange = () => {
      onChange(el.value);
      pyqWorkspaceState.page = 1;
      if (refetch) refresh();
      else rerender();
    };
  };

  bindInput('pyqFilterDate', (v) => (pyqWorkspaceState.filterDate = v), true);
  bindInput('pyqFilterSession', (v) => (pyqWorkspaceState.filterSession = v), true);
  bindInput('pyqFilterShift', (v) => (pyqWorkspaceState.filterShift = v), true);
  bindInput('pyqFilterPaper', (v) => (pyqWorkspaceState.filterPaper = v), true);
  bindInput('pyqFilterLang', (v) => (pyqWorkspaceState.filterLanguage = v), true);
  bindInput('pyqFilterSubject', (v) => (pyqWorkspaceState.filterSubjectId = v), true);
  bindInput('pyqFilterChapter', (v) => (pyqWorkspaceState.filterChapterId = v), true);
  bindInput('pyqFilterTopic', (v) => (pyqWorkspaceState.filterTopicId = v), true);
  bindInput('pyqFilterQType', (v) => (pyqWorkspaceState.filterQuestionType = v), true);
  bindInput('pyqFilterEligibility', (v) => (pyqWorkspaceState.filterEligibility = v), true);
  bindInput('pyqSearchInput', (v) => (pyqWorkspaceState.searchQuery = v), false);

  container.querySelectorAll<HTMLButtonElement>('button[data-pyq-start]').forEach((btn) => {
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
