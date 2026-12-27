// Isolated Research-Only Adaptive Revision Dashboard (ED-ADAPT-01 Workstream M)
// Never exposed as an active student product feature.

export interface ResearchHorizonPoint {
  horizon_hours: number;
  probability_incorrect: number | null;
  applicability_status: string;
}

export interface ResearchAdaptiveEvaluation {
  topic_id: string;
  topic_title: string;
  completed_attempts: number;
  historical_accuracy: number | null;
  heuristic_mastery_level: string;
  decision_status: string;
  model_id: string;
  current_risk_estimate: number | null;
  experimental_crossing_hours: number | null;
  horizon_curve: ResearchHorizonPoint[];
  explanations: string[];
  research_only: boolean;
}

export function renderResearchAdaptiveState(data: ResearchAdaptiveEvaluation | null): string {
  const banner = `
    <div style="border:1px solid #f59e0b;background:#fffbeb;padding:12px;border-radius:8px;margin-bottom:16px;">
      <strong>RESEARCH_ONLY — EXPERIMENTAL ADAPTIVE INTELLIGENCE</strong><br/>
      <span>External ASSISTments research models are isolated from active student scheduling. Production defaults to HEURISTIC_ONLY.</span>
    </div>
  `;

  if (!data) {
    return `
      <section class="research-adaptive-dashboard">
        ${banner}
        <h2>Research Adaptive Revision Explorer</h2>
        <p data-testid="research-unavailable">MODEL_UNAVAILABLE / NO_RESEARCH_EVALUATION_LOADED — Connect a gated researcher session or load an isolated fixture.</p>
      </section>
    `;
  }

  const accText = data.historical_accuracy !== null ? `${(data.historical_accuracy * 100).toFixed(1)}%` : 'Unavailable';
  const riskText = data.current_risk_estimate !== null ? `${(data.current_risk_estimate * 100).toFixed(1)}%` : 'Unavailable (Abstained)';
  const crossText = data.experimental_crossing_hours !== null ? `${data.experimental_crossing_hours}h` : 'No threshold crossing within supported horizons';

  const horizonRows = data.horizon_curve
    .map(
      (pt) => `
      <tr>
        <td>${pt.horizon_hours}h</td>
        <td>${pt.probability_incorrect !== null ? (pt.probability_incorrect * 100).toFixed(2) + '%' : 'N/A'}</td>
        <td>${pt.applicability_status}</td>
      </tr>`
    )
    .join('');

  const explanationItems = data.explanations.map((e) => `<li>${e}</li>`).join('');

  return `
    <section class="research-adaptive-dashboard">
      ${banner}
      <h2>${data.topic_title} (${data.topic_id})</h2>
      <div>
        <p><strong>Completed Attempts:</strong> ${data.completed_attempts} | <strong>Historical Accuracy:</strong> ${accText}</p>
        <p><strong>Heuristic Mastery:</strong> ${data.heuristic_mastery_level} | <strong>Applicability Status:</strong> ${data.decision_status}</p>
        <p><strong>Model Identifier:</strong> ${data.model_id} | <strong>Research Risk Estimate:</strong> ${riskText}</p>
        <p><strong>Experimental Threshold Crossing:</strong> ${crossText}</p>
      </div>
      <h3>Supported Risk Horizons (No-Intervening-Practice Assumption)</h3>
      <table>
        <thead><tr><th>Horizon</th><th>P(Unsuccessful)</th><th>Status</th></tr></thead>
        <tbody>${horizonRows || '<tr><td colspan="3">Unavailable</td></tr>'}</tbody>
      </table>
      <h3>Traceable Explanations</h3>
      <ul>${explanationItems}</ul>
    </section>
  `;
}

export function researchAdaptiveView(): string {
  return renderResearchAdaptiveState(null);
}
