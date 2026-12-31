import { beforeEach, describe, expect, it } from 'vitest';
import { NAV, renderAppShell } from '../layouts/AppShell';
import {
  intelligenceHubState,
  mistakeNotebookState,
  renderIntelligenceHubCard,
} from '../features/student/MistakeNotebook';
import { studentDashboard, studentKnowledge } from '../features/student/StudentViews';
import { openCopilotWithContext, renderCopilotWidget } from '../features/student/CopilotDrawer';
import type { User } from '../types';

const TEST_USER: User = {
  id: 'stu-6d',
  email: 'student6d@edunavika.local',
  full_name: 'Aarav Patel',
  role: 'student',
  initials: 'AP',
  grade: 'Grade 10',
  grade_number: 10,
  section: 'Science',
  is_active: true,
};

describe('Sprint 6D — Unified Student Dashboard, Navigation & Copilot', () => {
  beforeEach(() => {
    intelligenceHubState.loading = false;
    intelligenceHubState.error = null;
    intelligenceHubState.data = null;
    mistakeNotebookState.summary = {
      total_entries: 0,
      unresolved_count: 0,
      resolved_count: 0,
      repeated_count: 0,
      unattempted_count: 0,
    };
  });

  it('renders new student empty state without technical jargon or fabricated predictions', () => {
    const html = studentDashboard();
    expect(html).toContain('Start your first lesson');
    expect(html).toContain('No practice activity yet');
    expect(html).toContain('Ask AI Tutor');
    expect(html).not.toContain('NOT_READY');
    expect(html).not.toContain('Active Knowledge Health');
    expect(html).not.toContain('Your Forgetting Timeline');

    const knowledgeHtml = studentKnowledge();
    expect(knowledgeHtml).toContain('Insufficient evidence');
  });

  it('renders available Learning Navigator action, completion criteria, evidence, and alternative', () => {
    intelligenceHubState.data = {
      student_id: 'stu-6d',
      policy_version: 'sprint6c-navigator-v1.0',
      governance_note: 'Observed assessment evidence only.',
      primary_action: {
        action_type: 'TARGETED_REMEDIATION',
        topic_id: 'top-1',
        chapter_id: 'chap-1',
        target_title: 'Chemical Equations Balancing',
        reason: '2 unresolved mistake(s) observed in submitted responses.',
        evidence_basis: 'UNRESOLVED_MISTAKE_NOTEBOOK',
        evidence_sufficiency: 'SUFFICIENT_OBSERVED_EVIDENCE',
        supporting_evidence: { unresolved_mistakes: 2 },
        route: 'student/concept-lab?topic=top-1',
        completion_criteria: 'Review the concept and pass a follow-up check.',
        content_availability: { primary_readiness_state: 'PRACTICE_AVAILABLE' },
      },
      alternative_action: {
        action_type: 'REVISION',
        topic_id: 'top-2',
        chapter_id: 'chap-1',
        target_title: 'Types of Reactions',
        reason: 'Eligible alternative chapter practice.',
        evidence_basis: 'ELIGIBLE_CONTENT',
        route: 'student/learning',
      },
      secondary_actions: [],
      recommended_actions: [],
    };
    const html = renderIntelligenceHubCard();
    expect(html).toContain('Chemical Equations Balancing');
    expect(html).toContain('TARGETED REMEDIATION');
    expect(html).toContain('Completion criteria:');
    expect(html).toContain('Alternative: Types of Reactions');
    expect(html).toContain('unresolved mistakes: 2');
  });

  it('surfaces insufficient approved content notice when content is STRUCTURE_ONLY or REVIEW_REQUIRED', () => {
    intelligenceHubState.data = {
      student_id: 'stu-6d',
      policy_version: 'sprint6c-navigator-v1.0',
      governance_note: 'Fail-closed eligibility.',
      primary_action: {
        action_type: 'EXPLORE_CURRICULUM',
        target_title: 'Explore Approved Chapters',
        reason: 'Chapter content is pending academic review.',
        evidence_basis: 'CONTENT_AVAILABILITY',
        evidence_sufficiency: 'INSUFFICIENT_OBSERVED_EVIDENCE',
        route: 'student/learning',
        content_availability: { primary_readiness_state: 'REVIEW_REQUIRED' },
      },
      secondary_actions: [],
      recommended_actions: [],
    };
    const html = renderIntelligenceHubCard();
    expect(html).toContain('Academic Content Notice');
    expect(html).toContain('REVIEW_REQUIRED');
  });

  it('renders loading and API failure states cleanly in Learning Navigator', () => {
    intelligenceHubState.loading = true;
    expect(renderIntelligenceHubCard()).toContain('Loading your personalized learning pathway');

    intelligenceHubState.loading = false;
    intelligenceHubState.error = 'Network timeout';
    const errHtml = renderIntelligenceHubCard();
    expect(errHtml).toContain('Learning Navigator Unavailable');
    expect(errHtml).toContain('Network timeout');
  });

  it('renders Knowledge DNA with explicit NOT_READY scientific retention status', () => {
    const html = studentKnowledge();
    expect(html).toContain('Knowledge DNA & Topic Readiness');
    expect(html).toContain('Model Status: NOT_READY (MODEL_UNAVAILABLE)');
    expect(html).toContain('Insufficient Observed Evidence');
    expect(html).not.toContain('Your retention models are active');
  });

  it('organizes student navigation around Home, Learn, Practice and Exams, My Intelligence, and Revision', () => {
    const groups = NAV.student.map((g) => g.group);
    expect(groups).toEqual([
      'Home',
      'Learn',
      'Practice',
      'Revise',
      'Exams',
      'Progress & Profile',
    ]);
    const shellHtml = renderAppShell(TEST_USER, 'student/concept-lab', '<div>Concept Lab</div>');
    expect(shellHtml).toContain('mobile-bottom-nav');
    expect(shellHtml).toContain('aria-label="Learn"');
    expect(shellHtml).toContain('edu-fade-in');
  });

  it('enforces active formal assessment restriction and displays MODEL_UNAVAILABLE in CopilotDrawer', () => {
    openCopilotWithContext(
      {
        title: 'Timed Chapter Exam',
        chapterId: 'chap-1',
        activeFormalAssessment: true,
        suggestions: ['Explain this concept'],
      },
      () => {}
    );
    const html = renderCopilotWidget({
      title: 'Timed Chapter Exam',
      activeFormalAssessment: true,
      suggestions: [],
    });
    expect(html).toContain('MODEL_UNAVAILABLE');
    expect(html).toContain('Active Scored Assessment');
    expect(html).not.toContain('id="btnSendCopilot"');
  });
});
