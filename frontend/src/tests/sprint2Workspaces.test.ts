import { describe, it, expect, beforeEach } from 'vitest';
import {
  pyqWorkspaceState,
  renderStudentPyqWorkspace,
} from '../features/student/PyqWorkspace';
import {
  conceptMapState,
  renderConceptPerformanceMapCard,
} from '../features/student/ConceptPerformanceMap';

describe('Sprint 2 PyqWorkspace & ConceptPerformanceMap UI', () => {
  beforeEach(() => {
    pyqWorkspaceState.loading = false;
    pyqWorkspaceState.error = null;
    pyqWorkspaceState.selectedFamily = 'NEET_UG';
    pyqWorkspaceState.selectedYear = null;
    pyqWorkspaceState.papers = [];
    pyqWorkspaceState.conceptStats = [];

    conceptMapState.loading = false;
    conceptMapState.error = null;
    conceptMapState.subjectFilter = 'ALL';
    conceptMapState.statusFilter = 'ALL';
    conceptMapState.selectedTopicId = null;
    conceptMapState.concepts = [];
    conceptMapState.recommendations = [];
  });

  it('differentiates complete verified papers from local-only and unavailable papers', () => {
    pyqWorkspaceState.papers = [
      {
        record_id: 'NEET_UG_2021_1',
        paper_identifier: 'NEET_2021_M4',
        year: 2021,
        exam_family: 'NEET_UG',
        examination_authority: 'NTA',
        session: 'Booklet M4',
        shift: 'Single Shift',
        paper_number: 1,
        paper_code: 'M4',
        language: 'EN',
        expected_question_count: 200,
        official_answer_key_version: 'NTA_FINAL_2021_M4',
        official_answer_key_verified: true,
        marking_scheme: { rule: 'NTA NEET (+4/-1)' },
        source_url: 'https://neet.nta.nic.in/',
        availability_status: 'COMPLETE_VERIFIED',
        verified_question_count: 200,
        review_pending_count: 0,
        simulation_eligible: true,
      },
      {
        record_id: 'NEET_UG_2024_1',
        paper_identifier: 'NEET_UG_2024_1',
        year: 2024,
        exam_family: 'NEET_UG',
        examination_authority: 'NTA',
        session: 'Main',
        shift: 'Single Shift',
        paper_number: 1,
        paper_code: 'MAIN',
        language: 'EN',
        expected_question_count: 200,
        official_answer_key_version: null,
        official_answer_key_verified: false,
        marking_scheme: { rule: 'NTA NEET (+4/-1)' },
        source_url: 'https://neet.nta.nic.in/',
        availability_status: 'LOCAL_PDF_ONLY',
        verified_question_count: 0,
        review_pending_count: 0,
        simulation_eligible: false,
      },
    ];

    const html = renderStudentPyqWorkspace();
    expect(html).toContain('Complete &amp; Verified');
    expect(html).toContain('Start Full Simulation');
    expect(html).toContain('Local PDF · Key Pending');
    expect(html).toContain('Simulation Unavailable');
  });

  it('renders ConceptPerformanceMap with honest observed evidence and no fabricated mastery', () => {
    conceptMapState.summary = { total_concepts: 2, assessed_concepts: 1, unassessed_concepts: 1 };
    conceptMapState.concepts = [
      {
        topic_id: 't-1',
        concept_title: 'Kinematics Equations',
        chapter_id: 'ch-1',
        chapter_title: 'Motion in a Straight Line',
        subject_name: 'Physics',
        grade_number: 11,
        attempt_count: 4,
        correct_count: 1,
        observed_accuracy: 0.25,
        evidence_status: 'NEEDS_PRACTICE',
        verified_pyq_count: 3,
      },
      {
        topic_id: 't-2',
        concept_title: 'SI Units',
        chapter_id: 'ch-0',
        chapter_title: 'Units and Measurements',
        subject_name: 'Physics',
        grade_number: 11,
        attempt_count: 0,
        correct_count: 0,
        observed_accuracy: null,
        evidence_status: 'UNASSESSED',
        verified_pyq_count: 0,
      },
    ];
    conceptMapState.selectedTopicId = 't-1';

    const html = renderConceptPerformanceMapCard();
    expect(html).toContain('Kinematics Equations');
    expect(html).toContain('1/4 (25%)');
    expect(html).toContain('3 PYQs');
    expect(html).toContain('Unassessed');
    expect(html).toContain('Does not fabricate mastery percentages');
  });
});
