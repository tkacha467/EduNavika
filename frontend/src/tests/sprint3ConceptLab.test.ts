import { describe, it, expect, beforeEach } from 'vitest';
import {
  calculateOhmsLawCircuit,
  calculateKinematics,
  evaluateQuadratic,
  conceptLabState,
  studentConceptLab,
} from '../features/student/ConceptLab';

describe('Sprint 3 Batch 4 Concept Lab & Deterministic Simulations', () => {
  beforeEach(() => {
    conceptLabState.loading = false;
    conceptLabState.error = null;
    conceptLabState.topics = [];
    conceptLabState.labData = null;
    conceptLabState.activeSim = 'OHMS_LAW';
  });

  it('computes Ohm Law series and parallel circuits accurately', () => {
    const s = calculateOhmsLawCircuit(12, 4, 8, 'SERIES');
    expect(s.equivalentResistanceOhm).toBe(12);
    expect(s.currentAmp).toBe(1);
    expect(s.powerWatt).toBe(12);
    expect(s.voltageDropR1).toBe(4);
    expect(s.voltageDropR2).toBe(8);

    const p = calculateOhmsLawCircuit(12, 4, 4, 'PARALLEL');
    expect(p.equivalentResistanceOhm).toBe(2);
    expect(p.currentAmp).toBe(6);
  });

  it('computes 1D kinematics displacement and velocity accurately', () => {
    const k = calculateKinematics(5, 2, 4);
    expect(k.displacementM).toBe(36); // 5*4 + 0.5*2*16 = 36
    expect(k.finalVelocityMs).toBe(13); // 5 + 2*4 = 13
  });

  it('evaluates quadratic discriminant, root nature, and vertex', () => {
    const q1 = evaluateQuadratic(1, -5, 6);
    expect(q1.discriminant).toBe(1);
    expect(q1.nature).toBe('Two distinct real roots');
    expect(q1.vertexX).toBe(2.5);

    const q2 = evaluateQuadratic(1, 2, 5);
    expect(q2.discriminant).toBe(-16);
    expect(q2.nature).toBe('No real roots (complex conjugate)');
  });

  it('renders Concept Lab with honest pending-review state and simulation controls', () => {
    conceptLabState.labData = {
      topic_id: 't-1',
      topic_title: "Ohm's Law",
      chapter_id: 'ch-1',
      chapter_title: 'Current Electricity',
      subject_name: 'Physics',
      learning_objective: 'Relate voltage, current, and resistance.',
      formulas: ['V = I R'],
      content_status: 'CONTENT_PENDING_REVIEW',
      approved_explanations: [],
      verified_pyq_count: 2,
      verified_pyqs_preview: [],
      eligible_practice_count: 4,
      observed_performance: {
        attempt_count: 0,
        correct_count: 0,
        observed_accuracy: null,
        evidence_status: 'UNASSESSED',
      },
      recommended_next_action: 'Explore the interactive simulation.',
    };

    const html = studentConceptLab();
    expect(html).toContain('Content Pending Academic Review');
    expect(html).toContain('simOhmsLaw');
    expect(html).toContain('Practice Chapter Exam');
    expect(html).toContain('Knowledge Checkpoints');
  });
});
