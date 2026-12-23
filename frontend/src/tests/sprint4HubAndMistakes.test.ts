import { describe, it, expect, beforeEach } from 'vitest';
import {
  calculateProjectileMotion,
  calculateIdealGas,
} from '../features/student/ConceptLab';
import {
  mistakeNotebookState,
  studentMistakeNotebook,
  intelligenceHubState,
  renderIntelligenceHubCard,
} from '../features/student/MistakeNotebook';

describe('Sprint 4 Simulations, Mistake Notebook & Intelligence Hub', () => {
  beforeEach(() => {
    mistakeNotebookState.entries = [];
    mistakeNotebookState.error = null;
    intelligenceHubState.data = null;
  });

  it('computes projectile motion accurately at 45 degrees', () => {
    const p = calculateProjectileMotion(20, 45, 10);
    expect(p.rangeM).toBeCloseTo(40, 2);
    expect(p.maxHeightM).toBeCloseTo(10, 2);
    expect(p.timeOfFlightS).toBeCloseTo(2.828, 2);
  });

  it('computes ideal gas pressure PV=nRT accurately', () => {
    const g = calculateIdealGas(1, 300, 10);
    expect(g.pressureAtm).toBeCloseTo(2.463, 3);
    expect(g.pressureKpa).toBeCloseTo(249.56, 1);
  });

  it('renders Mistake Notebook with evidence-based resolution notice', () => {
    mistakeNotebookState.summary = {
      total_entries: 1,
      unresolved_count: 1,
      resolved_count: 0,
      repeated_count: 1,
      unattempted_count: 0,
    };
    mistakeNotebookState.entries = [
      {
        session_id: 's1',
        exam_code: 'JEE_MAIN',
        question_id: 'q1',
        question_text: 'Sample question',
        question_type: 'SCQ',
        subject_name: 'Physics',
        chapter_id: 'c1',
        chapter_title: 'Kinematics',
        topic_id: 't1',
        topic_title: 'Uniform Acceleration',
        submitted_response: 'B',
        correct_answer: 'A',
        solution: 'Use s = ut + 1/2at^2.',
        time_spent_seconds: 25,
        mistake_count: 2,
        incorrect_count: 2,
        classification: 'REPEATED_INCORRECT',
        resolved: false,
        resolution_evidence: 'Pending subsequent correct attempt.',
        submitted_at: '2026-12-13T09:00:00Z',
      },
    ];
    const html = studentMistakeNotebook();
    expect(html).toContain('REPEATED_INCORRECT');
    expect(html).toContain('Open in Concept Lab');
    expect(html).toContain('never marked resolved merely by viewing explanations');
  });

  it('renders Intelligence Hub with single primary recommended action', () => {
    intelligenceHubState.data = {
      primary_action: {
        action_type: 'REVIEW_MISTAKE',
        target_title: 'Uniform Acceleration (Kinematics)',
        reason: '2 observed incorrect attempt(s) remain unresolved.',
        evidence_basis: 'REPEATED_INCORRECT',
        route: 'student/mistakes',
      },
      secondary_actions: [],
      governance_note: 'Deterministic evidence-based recommendations.',
    };
    const html = renderIntelligenceHubCard();
    expect(html).toContain('Uniform Acceleration (Kinematics)');
    expect(html).toContain('REPEATED_INCORRECT');
  });
});

