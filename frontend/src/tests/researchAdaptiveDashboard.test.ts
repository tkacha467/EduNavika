import { describe, it, expect } from 'vitest';
import { renderResearchAdaptiveState } from '../features/research/ResearchAdaptiveDashboard';

describe('ResearchAdaptiveDashboard', () => {
  it('renders explicit unavailable state when no evaluation is loaded', () => {
    const html = renderResearchAdaptiveState(null);
    expect(html).toContain('RESEARCH_ONLY');
    expect(html).toContain('MODEL_UNAVAILABLE');
  });

  it('renders experimental horizons, explanations, and research-only banner', () => {
    const html = renderResearchAdaptiveState({
      topic_id: 'topic_phy_1',
      topic_title: 'Electrostatics',
      completed_attempts: 6,
      historical_accuracy: 0.6667,
      heuristic_mastery_level: 'DEVELOPING',
      decision_status: 'AVAILABLE_RESEARCH_ONLY',
      model_id: 'model_b_xgboost_v1',
      current_risk_estimate: 0.2821,
      experimental_crossing_hours: null,
      horizon_curve: [
        { horizon_hours: 1, probability_incorrect: 0.2821, applicability_status: 'AVAILABLE_RESEARCH_ONLY' },
        { horizon_hours: 24, probability_incorrect: 0.2752, applicability_status: 'AVAILABLE_RESEARCH_ONLY' },
      ],
      explanations: ['Historical accuracy=0.67 over 6 attempts.'],
      research_only: true,
    });
    expect(html).toContain('Electrostatics');
    expect(html).toContain('model_b_xgboost_v1');
    expect(html).toContain('66.7%');
    expect(html).toContain('28.2%');
    expect(html).toContain('RESEARCH_ONLY');
  });
});
