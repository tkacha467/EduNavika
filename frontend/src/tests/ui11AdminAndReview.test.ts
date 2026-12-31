import { describe, expect, it, beforeEach } from 'vitest';
import { renderAppShell } from '../layouts/AppShell';
import { teacherReviewerView } from '../features/teacher/ReviewerView';
import {
  academicReviewState,
  renderAcademicContentReviewPanel,
  resetAcademicReviewCache,
} from '../features/teacher/AcademicContentReviewPanel';

describe('UI-11 Administration & Academic Verification Workspace', () => {
  beforeEach(() => {
    resetAcademicReviewCache();
  });

  it('enforces role-specific navigation for reviewer, admin, and teacher', () => {
    const revHtml = renderAppShell(
      { id: 'rev-1', full_name: 'Dr. Rao', role: 'reviewer' as any, initials: 'DR' } as any,
      'teacher/review',
      '<div>Review</div>'
    );
    expect(revHtml).toContain('Academic Review');
    expect(revHtml).toContain('Question Review');
    expect(revHtml).not.toContain('Research &amp; Diagnostics');
    expect(revHtml).not.toContain('My Classes');

    const admHtml = renderAppShell(
      { id: 'adm-1', full_name: 'Principal Admin', role: 'admin' as any, initials: 'PA' } as any,
      'teacher/review',
      '<div>Admin</div>'
    );
    expect(admHtml).toContain('Research &amp; Diagnostics');
    expect(admHtml).toContain('Question Review');

    const tchHtml = renderAppShell(
      { id: 'tch-1', full_name: 'Prof. Mehta', role: 'teacher' as any, initials: 'PM' } as any,
      'teacher/dashboard',
      '<div>Teacher</div>'
    );
    expect(tchHtml).not.toContain('Research &amp; Diagnostics');
  });

  it('renders responsive review split layout and filter bar in ReviewerView', () => {
    const html = teacherReviewerView();
    expect(html).toContain('review-split-grid');
    expect(html).toContain('review-filter-bar');
    expect(html).toContain('Question & Diagram Verification Gate');
  });

  it('renders single non-duplicated MCQ batch section and responsive split grids in AcademicContentReviewPanel', () => {
    academicReviewState.items = [
      {
        content_id: 'lc-1',
        title: 'SI Base Units',
        content_text: 'Ampere is the SI unit of current.',
        source_document: 'Phys11.pdf',
        source_page: 18,
        source_reference: null,
        standard_name: 'Class 11',
        grade_number: 11,
        subject_name: 'Physics',
        chapter_number: 1,
        chapter_title: 'Units and Measurements',
        topic_title: 'SI Base Units',
        verification_status: 'PENDING_ACADEMIC_REVIEW',
        content_version: 1,
        reviewer_id: null,
        reviewed_at: null,
        purpose_eligibility: {
          student_learning: true,
          operational_practice: true,
          question_generation: false,
          formal_research: false,
        },
        history: [],
        regions: [],
        has_quarantined_regions: false,
      },
    ];
    academicReviewState.selectedId = 'lc-1';

    const html = renderAcademicContentReviewPanel();
    const batchMatches = html.match(/id="mcqBatchSection"/g) || [];
    expect(batchMatches.length).toBe(1);
    expect(html).toContain('review-split-grid');
    expect(html).toContain('review-batch-grid');
    expect(html).toContain('SI Base Units');
  });
});
