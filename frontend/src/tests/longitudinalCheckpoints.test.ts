import { describe, it, expect, beforeEach } from 'vitest';
import {
  longitudinalState,
  renderKnowledgeCheckpointsCard,
  renderLongitudinalScheduleCard,
  studentCheckpoints,
  getOrCreateSubmitIdempotencyKey,
  clearSubmitIdempotencyKey,
} from '../features/student/LongitudinalCheckpoints';

describe('Phase E.4: Longitudinal Checkpoints UI & Contracts', () => {
  beforeEach(() => {
    longitudinalState.loading = false;
    longitudinalState.error = null;
    longitudinalState.actionBusy = false;
    longitudinalState.actionMessage = null;
    longitudinalState.cycles = [];
    longitudinalState.topics = [];
    longitudinalState.schedule = null;
    longitudinalState.activeCycle = null;
    longitudinalState.readiness = null;
    longitudinalState.activeRoundSession = null;
    longitudinalState.currentQuestionIdx = 0;
    longitudinalState.draftAnswers = {};
    longitudinalState.selectedTopicId = '';
    longitudinalState.selectedMode = 'STRICT_RESEARCH';
    if (typeof sessionStorage !== 'undefined') sessionStorage.clear();
  });

  it('renders loading, empty, and error states cleanly', () => {
    longitudinalState.loading = true;
    expect(renderKnowledgeCheckpointsCard()).toContain('Loading longitudinal checkpoints');

    longitudinalState.loading = false;
    longitudinalState.error = 'Network timeout';
    const errHtml = renderKnowledgeCheckpointsCard();
    expect(errHtml).toContain('Network timeout');
    expect(errHtml).toContain('No active cycles yet');
  });

  it('explains strict research insufficiency without silently downgrading', () => {
    longitudinalState.topics = [
      {
        topic_id: 't-1',
        topic_title: 'Chemical Equations',
        chapter_title: 'Ch 1',
        subject_name: 'Science',
        grade_number: 10,
        eligible_question_count: 8,
        unseen_question_count: 8,
        required_strict_items: 20,
        strict_research_eligible: false,
        strict_research_reason: 'Insufficient unseen approved questions (8/20 required)',
        learning_practice_eligible: true,
        active_cycle_id: null,
      },
    ];
    longitudinalState.selectedTopicId = 't-1';
    longitudinalState.selectedMode = 'STRICT_RESEARCH';

    const html = renderKnowledgeCheckpointsCard();
    expect(html).toContain('Strict Research Unavailable');
    expect(html).toContain('8/20 required');
    expect(html).toContain('Learning Practice');
    expect(html).toContain('Ordinary learning remains available without research consent');
  });

  it('renders 5-round workflow, missed R4 notice, and active round runner without answer keys', () => {
    longitudinalState.activeCycle = {
      cycle_id: 'c-1',
      student_id: 's-1',
      topic_id: 't-1',
      protocol_id: 'p-1',
      lifecycle_state: 'AWAITING_DELAYED_ASSESSMENT',
      current_round: 5,
      started_at: '2026-12-01T10:00:00Z',
      r3_prediction_cutoff_at: '2026-12-01T11:00:00Z',
      completed_at: null,
      withdrawn_at: null,
      research_eligible: true,
      research_eligibility_reason: 'R3_ACQUISITION_CRITERION_MET',
      rounds: [
        {
          round_record_id: 'r1',
          round_number: 1,
          round_type: 'R1_DIAGNOSTIC',
          lifecycle_state: 'COMPLETED',
          observation_validity: 'VALID',
          outcome_available: true,
          eligibility_reason_code: 'VALID_OBSERVATION',
          scheduled_delay_hours: null,
          actual_delay_hours: null,
          available_at: '2026-12-01T10:00:00Z',
          expires_at: null,
          started_at: '2026-12-01T10:01:00Z',
          submitted_at: '2026-12-01T10:05:00Z',
          expected_item_count: 2,
          observed_item_count: 2,
          correct_count: 1,
          normalized_score: 0.5,
          intervening_practice_count: 0,
          intervening_revision_count: 0,
          r4_retrieval_occurred: null,
        },
        {
          round_record_id: 'r4',
          round_number: 4,
          round_type: 'R4_DELAYED',
          lifecycle_state: 'EXPIRED',
          observation_validity: 'CENSORED_MISSING',
          outcome_available: false,
          eligibility_reason_code: 'R4_WINDOW_EXPIRED_MISSED',
          scheduled_delay_hours: 168,
          actual_delay_hours: null,
          available_at: '2026-12-06T11:00:00Z',
          expires_at: '2026-12-11T11:00:00Z',
          started_at: null,
          submitted_at: null,
          expected_item_count: 2,
          observed_item_count: 0,
          correct_count: 0,
          normalized_score: null,
          intervening_practice_count: 0,
          intervening_revision_count: 0,
          r4_retrieval_occurred: null,
        },
        {
          round_record_id: 'r5',
          round_number: 5,
          round_type: 'R5_CONSOLIDATION',
          lifecycle_state: 'AVAILABLE',
          observation_validity: 'PENDING',
          outcome_available: false,
          eligibility_reason_code: null,
          scheduled_delay_hours: 504,
          actual_delay_hours: null,
          available_at: '2026-12-19T11:00:00Z',
          expires_at: '2026-12-29T11:00:00Z',
          started_at: null,
          submitted_at: null,
          expected_item_count: 2,
          observed_item_count: 0,
          correct_count: 0,
          normalized_score: null,
          intervening_practice_count: 0,
          intervening_revision_count: 0,
          r4_retrieval_occurred: false,
        },
      ],
    };
    longitudinalState.readiness = {
      cycle_id: 'c-1',
      lifecycle_state: 'AWAITING_DELAYED_ASSESSMENT',
      current_round: 5,
      server_utc: '2026-12-20T11:00:00Z',
      available_rounds: [5],
      next_round_number: null,
      next_available_at: null,
      rounds: longitudinalState.activeCycle.rounds,
    };
    longitudinalState.activeRoundSession = {
      cycle_id: 'c-1',
      round_record_id: 'r5',
      round_number: 5,
      round_type: 'R5_CONSOLIDATION',
      lifecycle_state: 'IN_PROGRESS',
      started_at: '2026-12-20T11:00:00Z',
      expires_at: '2026-12-29T11:00:00Z',
      items: [
        {
          assignment_id: 'a1',
          question_id: 'q1',
          item_order: 1,
          prior_exposure_count: 0,
          selected_option: null,
          is_locked: false,
          content: {
            question_id: 'q1',
            topic_id: 't-1',
            question_text: 'What is pH of pure water?',
            option_a: '7',
            option_b: '1',
            option_c: '14',
            option_d: '0',
          },
        },
      ],
    };

    const html = studentCheckpoints();
    expect(html).toContain('Window missed (not a zero score)');
    expect(html).toContain('Missed R4 follow-up permitted');
    expect(html).toContain('Hints disabled');
    expect(html).toContain('What is pH of pure water?');
    expect(html).not.toContain('correct_option');
  });

  it('reuses idempotency key across retries and renders honest schedule disclaimer', () => {
    const k1 = getOrCreateSubmitIdempotencyKey('c-1', 1);
    const k2 = getOrCreateSubmitIdempotencyKey('c-1', 1);
    expect(k1).toBe(k2);
    clearSubmitIdempotencyKey('c-1', 1);
    const k3 = getOrCreateSubmitIdempotencyKey('c-1', 1);
    expect(k3).not.toBe(k1);

    const schedHtml = renderLongitudinalScheduleCard();
    expect(schedHtml).toContain('Distinct from rule-based revision recommendations');
    expect(schedHtml).toContain('Future ML-based forgetting probabilities and predicted forgetting dates are not yet available');
  });
});
