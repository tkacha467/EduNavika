import { describe, it, expect, beforeEach } from 'vitest';
import {
  renderLearningProfileCard,
  learningProfileState,
  resetLearningProfileCache,
} from '../features/student/LearningProfileCard';

describe('EI-5D LearningProfileCard', () => {
  beforeEach(() => {
    resetLearningProfileCache();
  });

  it('renders honest empty / insufficient-evidence state with NOT_READY ML status', () => {
    learningProfileState.loaded = true;
    learningProfileState.data = {
      student_id: 's1',
      as_of_utc: '2026-12-21T12:00:00Z',
      research_contract_version: '1.0.0',
      research_feature_count: 39,
      topic_count: 0,
      forgetting_forecast_global: { status: 'NOT_READY', probability: null, reason: 'NO_SCIENTIFICALLY_TRAINED_MODEL' },
      topics: [],
    };
    const html = renderLearningProfileCard(0);
    expect(html).toContain('Forgetting ML: NOT_READY');
    expect(html).toContain('Insufficient evidence');
    expect(html).not.toContain('<svg');
  });

  it('renders populated observed metrics, heuristic mastery, R1-R5 pills, and Unknown hints without fabricating ML probabilities', () => {
    learningProfileState.loaded = true;
    learningProfileState.data = {
      student_id: 's1',
      as_of_utc: '2026-12-21T12:00:00Z',
      research_contract_version: '1.0.0',
      research_feature_count: 39,
      topic_count: 1,
      forgetting_forecast_global: { status: 'NOT_READY', probability: null, reason: 'NO_SCIENTIFICALLY_TRAINED_MODEL' },
      topics: [
        {
          topic_id: 't1',
          topic_title: 'Kinematic Equations',
          chapter_id: 'ch1',
          chapter_title: 'Motion in a Straight Line',
          subject_id: 'sub1',
          subject_name: 'Physics',
          subject_code: 'PHY11',
          observed_behaviour: {
            accuracy_percent: 80.0,
            recent_accuracy_percent: 80.0,
            ewma_accuracy: 0.79,
            accuracy_trend: 0.2,
            mean_response_time_ms: 4500,
            median_response_time_ms: 4000,
            std_response_time_ms: 800,
            latency_winsorized_count: 0,
            latency_cap_ms: 180000,
            mean_practice_gap_days: 1.5,
            practice_consistency_cv: 0.35,
            hint_telemetry_available: false,
            hint_count: null,
            hint_rate: null,
            repeated_mistake_count: 1,
            mistake_resolution_rate: 1.0,
          },
          evidence_status: {
            skill_evidence_tier: 'SUFFICIENT',
            tier_is_provisional_sample_count: true,
            total_events_count: 5,
            evaluative_events_count: 5,
            unlinked_answer_rows_count: 0,
            future_events_excluded_count: 0,
            observation_window_start_utc: '2026-12-10T00:00:00Z',
            observation_window_end_utc: '2026-12-20T00:00:00Z',
            missing_data_indicators: {},
          },
          estimated_mastery: {
            mastery_level: 'PROFICIENT',
            retention_risk: 'LOW',
            trend_label: 'IMPROVING',
            learning_pace: null,
            current_difficulty: null,
            concept_mastery_status: 'NOT_INFERRED_FROM_TOPIC_LEVEL',
          },
          longitudinal_state: {
            has_cycle: true,
            cycle_id: 'cyc1',
            protocol_version: 'v1.0',
            rounds_completed: [1, 2, 3],
            r3_to_r4_retention_delta_observed: null,
            r3_to_r4_note: 'DISPLAY_ONLY_NOT_A_PREDICTOR',
            intervening_practice_count: 0,
            intervening_revision_count: 0,
            retention_classification: 'NOT_OBSERVED',
          },
          forgetting_forecast: { status: 'NOT_READY', probability: null, reason: 'NO_SCIENTIFICALLY_TRAINED_MODEL' },
        },
      ],
    };
    const html = renderLearningProfileCard(2);
    expect(html).toContain('Kinematic Equations');
    expect(html).toContain('80.0%');
    expect(html).toContain('PROFICIENT');
    expect(html).toContain('Unknown');
    expect(html).toContain('NOT_READY');
    expect(html).toContain('Due Revisions: 2');
    expect(html).toContain('role="img"');
    expect(html).toContain('prefers-reduced-motion');
  });
});
