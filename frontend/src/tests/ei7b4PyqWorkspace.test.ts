import { describe, it, expect, beforeEach, vi } from 'vitest';
import {
  loadPyqWorkspace,
  pyqWorkspaceState,
  renderStudentPyqWorkspace,
  resetPyqWorkspaceCache,
} from '../features/student/PyqWorkspace';
import { chapterExamService } from '../services/chapterExamService';

describe('EI-7B.4 Unified PYQ Student Workspace', () => {
  beforeEach(() => {
    resetPyqWorkspaceCache();
    vi.restoreAllMocks();
  });

  it('renders Syllabus Explorer with separate status pills and disables practice for ineligible items', () => {
    pyqWorkspaceState.mode = 'SYLLABUS_EXPLORER';
    pyqWorkspaceState.totalUniqueQuestions = 2;
    pyqWorkspaceState.publicationEligibleCount = 1;
    pyqWorkspaceState.unmappedQuestionsTotal = 1;
    pyqWorkspaceState.unresolvedIdentityTotal = 0;
    pyqWorkspaceState.catalogueQuestions = [
      {
        entry_kind: 'QUESTION',
        question_id: 'q-inelig',
        canonical_question_id: 'JEE_ADV:2024:P1:PHY:SCQ:Q1',
        exam_code: 'JEE_ADVANCED',
        year: 2024,
        exam_date: null,
        session: 'Paper 1',
        shift: 'Paper 1',
        paper: 'P1',
        language: 'EN',
        available_languages: ['EN', 'HI'],
        variant_count: 2,
        subject_code: 'Physics',
        subject_id: null,
        chapter_id: null,
        topic_id: null,
        question_type: 'SCQ',
        official_question_number: 1,
        identity_resolved: true,
        availability_status: 'LOCAL_PDF_AVAILABLE',
        extraction_status: 'EXTRACTED',
        answer_verification_status: 'UNVERIFIED',
        curriculum_mapping_status: 'UNMAPPED',
        marking_policy_id: 'IIT_JAB_2024_PENDING',
        marking_policy_status: 'UNVERIFIED_OR_PENDING',
        publication_rights_status: 'PENDING_LEGAL_REVIEW',
        publication_eligible: false,
        eligibility_bucket: 'QUARANTINED',
        quarantine_status: 'REVIEW_REQUIRED',
      },
      {
        entry_kind: 'QUESTION',
        question_id: 'q-elig',
        canonical_question_id: 'NEET_UG:2021:M4:PHY:SCQ:Q2',
        exam_code: 'NEET_UG',
        year: 2021,
        exam_date: '2021-09-12',
        session: 'Booklet M4',
        shift: 'Single Shift',
        paper: 'M4',
        language: 'EN',
        available_languages: ['EN'],
        variant_count: 1,
        subject_code: 'Physics',
        subject_id: 's1',
        chapter_id: 'c1',
        topic_id: 't1',
        question_type: 'SCQ',
        official_question_number: 2,
        identity_resolved: true,
        availability_status: 'LOCAL_PDF_AVAILABLE',
        extraction_status: 'VERIFIED',
        answer_verification_status: 'VERIFIED',
        curriculum_mapping_status: 'MAPPED',
        marking_policy_id: 'NTA_NEET_2021_V1',
        marking_policy_status: 'VERIFIED',
        publication_rights_status: 'CLEARED',
        publication_eligible: true,
        eligibility_bucket: 'PUBLICATION_ELIGIBLE',
        quarantine_status: 'CLEAN',
        question_text: 'Synthetic TEST_ONLY cleared question stem',
      },
    ];

    const html = renderStudentPyqWorkspace();
    expect(html).toContain('role="tablist"');
    expect(html).toContain('Avail: LOCAL PDF AVAILABLE');
    expect(html).toContain('Verify: UNVERIFIED');
    expect(html).toContain('Map: UNMAPPED');
    expect(html).toContain('Policy: UNVERIFIED OR PENDING');
    expect(html).toContain('Rights: PENDING LEGAL REVIEW');
    expect(html).toContain('2 variants deduplicated');
    expect(html).toContain('Practice Disabled');
    expect(html).toContain('Practice Eligible Question');
    expect(html).toContain('Synthetic TEST_ONLY cleared question stem');
    expect(html).toContain('prefers-reduced-motion: reduce');
  });

  it('renders skeleton loading, error retry, and empty states honestly', () => {
    pyqWorkspaceState.loading = true;
    expect(renderStudentPyqWorkspace()).toContain('aria-busy="true"');

    pyqWorkspaceState.loading = false;
    pyqWorkspaceState.error = 'Network offline';
    const errHtml = renderStudentPyqWorkspace();
    expect(errHtml).toContain('Network offline');
    expect(errHtml).toContain('id="pyqRetryBtn"');

    pyqWorkspaceState.error = null;
    pyqWorkspaceState.mode = 'SYLLABUS_EXPLORER';
    expect(renderStudentPyqWorkspace()).toContain('No catalogue questions match the current filters.');
  });

  it('drops stale responses and resets state on account switch', async () => {
    let resolveOld!: (v: any) => void;
    const oldPromise = new Promise((res) => {
      resolveOld = res;
    });

    vi.spyOn(chapterExamService, 'getPyqCatalogue').mockReturnValueOnce(oldPromise as any);
    vi.spyOn(chapterExamService, 'getPyqPapers').mockResolvedValueOnce({
      summary: { total_granular_records: 0, complete_verified_count: 0, local_pdf_only_count: 0, missing_count: 0 },
      papers: [],
    });
    vi.spyOn(chapterExamService, 'getPyqConceptStats').mockResolvedValueOnce({
      total_verified_papers_covered: 0,
      concepts: [],
      interpretation_note: '',
    });

    const p = loadPyqWorkspace(true);
    // Simulate account switch before old request resolves
    resetPyqWorkspaceCache();

    resolveOld({
      summary: {
        total_paper_slots: 1,
        total_unique_questions: 99,
        unmapped_questions_total: 0,
        unresolved_identity_questions_total: 0,
        publication_eligible_count: 99,
      },
      pagination: { page: 1, page_size: 12, total_items: 99, total_pages: 9 },
      papers: [],
      questions: [],
    });
    await p;

    expect(pyqWorkspaceState.totalUniqueQuestions).toBe(0);
    expect(pyqWorkspaceState.publicationEligibleCount).toBe(0);
  });
});
