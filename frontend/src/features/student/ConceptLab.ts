// EduNavika Signature Concept Lab & Deterministic Scientific Simulations (Sprint 3 — Batch 4)

import {
  chapterExamService,
  ConceptLabResponse,
  ConceptMapItem,
} from '../../services/chapterExamService';
import { escapeHtml } from '../../utils/sanitize';
import { bindCopilotWidgetEvents, renderCopilotWidget } from './CopilotDrawer';
import { getSelectedExam } from '../../services/examService';
import { EXAM_SUBJECT_ELIGIBILITY } from '../../utils/productScope';

export type SimulationKind = 'OHMS_LAW' | 'KINEMATICS' | 'QUADRATIC' | 'PROJECTILE' | 'IDEAL_GAS';

export function recommendSimulationForTopic(topicTitle: string, subjectName: string = ''): SimulationKind {
  const s = `${subjectName} ${topicTitle}`.toLowerCase();
  if (s.includes('projectile') || s.includes('motion in a plane') || s.includes('trajectory')) return 'PROJECTILE';
  if (s.includes('kinematic') || s.includes('motion in a straight') || s.includes('velocity') || s.includes('acceleration')) return 'KINEMATICS';
  if (s.includes('thermo') || s.includes('kinetic theory') || s.includes('ideal gas') || s.includes('gas') || s.includes('states of matter')) return 'IDEAL_GAS';
  if (s.includes('quadratic') || s.includes('polynomial') || s.includes('equation') || s.includes('math')) return 'QUADRATIC';
  return 'OHMS_LAW';
}

export interface OhmsLawResult {
  equivalentResistanceOhm: number;
  currentAmp: number;
  powerWatt: number;
  voltageDropR1: number;
  voltageDropR2: number;
}

export function calculateOhmsLawCircuit(
  voltageV: number,
  r1Ohm: number,
  r2Ohm: number,
  topology: 'SERIES' | 'PARALLEL'
): OhmsLawResult {
  const v = Math.max(0, Math.min(240, Number(voltageV) || 0));
  const r1 = Math.max(0.5, Math.min(500, Number(r1Ohm) || 1));
  const r2 = Math.max(0.5, Math.min(500, Number(r2Ohm) || 1));
  const rEq = topology === 'SERIES' ? r1 + r2 : (r1 * r2) / (r1 + r2);
  const current = v / rEq;
  const power = v * current;
  return {
    equivalentResistanceOhm: Number(rEq.toFixed(3)),
    currentAmp: Number(current.toFixed(3)),
    powerWatt: Number(power.toFixed(3)),
    voltageDropR1: topology === 'SERIES' ? Number((current * r1).toFixed(3)) : v,
    voltageDropR2: topology === 'SERIES' ? Number((current * r2).toFixed(3)) : v,
  };
}

export interface KinematicsResult {
  displacementM: number;
  finalVelocityMs: number;
  averageVelocityMs: number;
}

export function calculateKinematics(
  uMs: number,
  aMs2: number,
  tSec: number
): KinematicsResult {
  const u = Math.max(-50, Math.min(50, Number(uMs) || 0));
  const a = Math.max(-20, Math.min(20, Number(aMs2) || 0));
  const t = Math.max(0, Math.min(30, Number(tSec) || 0));
  const s = u * t + 0.5 * a * t * t;
  const v = u + a * t;
  return {
    displacementM: Number(s.toFixed(3)),
    finalVelocityMs: Number(v.toFixed(3)),
    averageVelocityMs: t > 0 ? Number((s / t).toFixed(3)) : u,
  };
}

export interface QuadraticAnalysis {
  discriminant: number;
  nature: string;
  vertexX: number;
  vertexY: number;
  samples: Array<{ x: number; y: number }>;
}

export function evaluateQuadratic(a: number, b: number, c: number): QuadraticAnalysis {
  const aClean = Math.abs(a) < 0.1 ? 1 : a;
  const disc = b * b - 4 * aClean * c;
  const vx = -b / (2 * aClean);
  const vy = aClean * vx * vx + b * vx + c;
  const nature =
    disc > 0
      ? 'Two distinct real roots'
      : disc === 0
      ? 'Two equal real roots'
      : 'No real roots (complex conjugate)';
  const samples: Array<{ x: number; y: number }> = [];
  for (let x = -6; x <= 6; x += 0.5) {
    samples.push({ x, y: aClean * x * x + b * x + c });
  }
  return {
    discriminant: Number(disc.toFixed(3)),
    nature,
    vertexX: Number(vx.toFixed(3)),
    vertexY: Number(vy.toFixed(3)),
    samples,
  };
}

export interface ProjectileResult {
  timeOfFlightS: number;
  maxHeightM: number;
  rangeM: number;
}

export function calculateProjectileMotion(
  v0Ms: number,
  angleDeg: number,
  gMs2 = 9.8
): ProjectileResult {
  const v0 = Math.max(1, Math.min(100, Number(v0Ms) || 10));
  const deg = Math.max(5, Math.min(85, Number(angleDeg) || 45));
  const g = Math.max(1.6, Math.min(25, Number(gMs2) || 9.8));
  const rad = (deg * Math.PI) / 180;
  const tFlight = (2 * v0 * Math.sin(rad)) / g;
  const hMax = (v0 * v0 * Math.sin(rad) ** 2) / (2 * g);
  const range = (v0 * v0 * Math.sin(2 * rad)) / g;
  return {
    timeOfFlightS: Number(tFlight.toFixed(3)),
    maxHeightM: Number(hMax.toFixed(3)),
    rangeM: Number(range.toFixed(3)),
  };
}

export interface IdealGasResult {
  pressureAtm: number;
  pressureKpa: number;
}

export function calculateIdealGas(
  moles: number,
  tempK: number,
  volumeL: number
): IdealGasResult {
  const n = Math.max(0.1, Math.min(20, Number(moles) || 1));
  const t = Math.max(100, Math.min(1000, Number(tempK) || 300));
  const v = Math.max(0.5, Math.min(100, Number(volumeL) || 10));
  const pAtm = (n * 0.0821 * t) / v;
  return {
    pressureAtm: Number(pAtm.toFixed(3)),
    pressureKpa: Number((pAtm * 101.325).toFixed(2)),
  };
}

export const conceptLabState = {
  loading: false,
  error: null as string | null,
  topics: [] as ConceptMapItem[],
  selectedTopicId: '',
  labData: null as ConceptLabResponse | null,
  activeSim: 'OHMS_LAW' as SimulationKind,
  ohm: { v: 12, r1: 4, r2: 8, topology: 'SERIES' as 'SERIES' | 'PARALLEL' },
  kin: { u: 5, a: 2, t: 4 },
  quad: { a: 1, b: -2, c: -3 },
  proj: { v0: 20, angle: 45, g: 9.8 },
  gas: { n: 1, t: 300, v: 10 },
};

let labTopicsLoaded = false;

export function resetConceptLabCache(): void {
  labTopicsLoaded = false;
  conceptLabState.topics = [];
  conceptLabState.selectedTopicId = '';
  conceptLabState.labData = null;
  conceptLabState.error = null;
  conceptLabState.loading = false;
}

export async function loadConceptLab(topicId?: string): Promise<void> {
  if (typeof localStorage !== 'undefined' && !localStorage.getItem('edunavika_token')) {
    return;
  }
  if (conceptLabState.loading) return;
  conceptLabState.loading = true;
  conceptLabState.error = null;
  try {
    if (!labTopicsLoaded || conceptLabState.topics.length === 0) {
      const mapRes = await chapterExamService.getConceptPerformanceMap();
      const allowed = EXAM_SUBJECT_ELIGIBILITY[getSelectedExam()];
      const allTopics = mapRes.concepts || [];
      conceptLabState.topics = allowed
        ? allTopics.filter((c: any) => !c.subject_name || allowed.some(a => String(c.subject_name).toLowerCase().includes(a.toLowerCase())))
        : allTopics;
      labTopicsLoaded = true;
    }
    const targetId =
      topicId ||
      conceptLabState.selectedTopicId ||
      (conceptLabState.topics[0] ? conceptLabState.topics[0].topic_id : '');
    if (targetId) {
      conceptLabState.selectedTopicId = targetId;
      conceptLabState.labData = await chapterExamService.getConceptLab(targetId);
      const matched = conceptLabState.topics.find((c: any) => c.topic_id === targetId);
      if (matched) {
        const mTitle = (matched as any).topic_title || (matched as any).title || '';
        const mSubj = (matched as any).subject_name || '';
        conceptLabState.activeSim = recommendSimulationForTopic(mTitle, mSubj);
      }
    }
  } catch (err: any) {
    conceptLabState.error = err?.message || 'Unable to load Concept Lab.';
  } finally {
    conceptLabState.loading = false;
  }
}

function renderActiveSimulation(): string {
  if (conceptLabState.activeSim === 'OHMS_LAW') {
    const res = calculateOhmsLawCircuit(
      conceptLabState.ohm.v,
      conceptLabState.ohm.r1,
      conceptLabState.ohm.r2,
      conceptLabState.ohm.topology
    );
    return `
    <div id="simOhmsLaw" aria-label="Ohm's Law Resistor Circuit Simulation">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
        <strong>Ohm's Law &amp; Resistor Network</strong>
        <button type="button" class="btn btn-xs btn-outline" id="btnSimReset">Reset Defaults</button>
      </div>
      <p class="tiny mb-3" style="color:var(--text-3)">
        Assumptions: Ideal DC source, ohmic resistors at constant temperature (V ∈ [0, 240] V, R ∈ [0.5, 500] Ω).
      </p>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px">
        <label class="tiny">Voltage V (V): <strong id="ohmVVal">${conceptLabState.ohm.v}</strong>
          <input id="simOhmV" type="range" min="1" max="60" step="1" value="${conceptLabState.ohm.v}" style="width:100%" />
        </label>
        <label class="tiny">Resistor R1 (Ω): <strong id="ohmR1Val">${conceptLabState.ohm.r1}</strong>
          <input id="simOhmR1" type="range" min="1" max="50" step="1" value="${conceptLabState.ohm.r1}" style="width:100%" />
        </label>
        <label class="tiny">Resistor R2 (Ω): <strong id="ohmR2Val">${conceptLabState.ohm.r2}</strong>
          <input id="simOhmR2" type="range" min="1" max="50" step="1" value="${conceptLabState.ohm.r2}" style="width:100%" />
        </label>
        <label class="tiny">Topology:
          <select id="simOhmTopo" class="inp">
            <option value="SERIES" ${conceptLabState.ohm.topology === 'SERIES' ? 'selected' : ''}>Series (R1 + R2)</option>
            <option value="PARALLEL" ${conceptLabState.ohm.topology === 'PARALLEL' ? 'selected' : ''}>Parallel (R1 || R2)</option>
          </select>
        </label>
      </div>
      <svg viewBox="0 0 420 110" style="width:100%;max-width:460px;height:auto;background:#f8fafc;border:1px solid var(--border-2);border-radius:10px;margin-bottom:10px" role="img" aria-label="Circuit diagram">
        <rect x="20" y="25" width="380" height="60" rx="8" fill="none" stroke="#334155" stroke-width="2" />
        <rect x="105" y="14" width="70" height="22" rx="4" fill="#e0e7ff" stroke="#4f46e5" />
        <text x="140" y="29" text-anchor="middle" font-size="11" fill="#1e1b4b">R1=${conceptLabState.ohm.r1}Ω</text>
        <rect x="245" y="14" width="70" height="22" rx="4" fill="#dcfce7" stroke="#16a34a" />
        <text x="280" y="29" text-anchor="middle" font-size="11" fill="#14532d">R2=${conceptLabState.ohm.r2}Ω</text>
        <circle cx="210" cy="85" r="16" fill="#fef3c7" stroke="#d97706" />
        <text x="210" y="89" text-anchor="middle" font-size="10" font-weight="bold" fill="#78350f">${conceptLabState.ohm.v}V</text>
      </svg>
      <div id="simOutputMetrics" style="display:flex;gap:14px;flex-wrap:wrap;font-size:13px">
        <span>R_eq: <strong>${res.equivalentResistanceOhm} Ω</strong></span>
        <span>Current I: <strong>${res.currentAmp} A</strong></span>
        <span>Power P: <strong>${res.powerWatt} W</strong></span>
        <span>V1 / V2: <strong>${res.voltageDropR1} V / ${res.voltageDropR2} V</strong></span>
      </div>
    </div>`;
  }

  if (conceptLabState.activeSim === 'KINEMATICS') {
    const res = calculateKinematics(conceptLabState.kin.u, conceptLabState.kin.a, conceptLabState.kin.t);
    const barPct = Math.min(100, Math.max(5, Math.round(Math.abs(res.displacementM) / 2)));
    return `
    <div id="simKinematics" aria-label="Constant-Acceleration Kinematics Simulation">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
        <strong>1D Constant-Acceleration Motion (s = ut + ½at²)</strong>
        <button type="button" class="btn btn-xs btn-outline" id="btnSimReset">Reset Defaults</button>
      </div>
      <p class="tiny mb-3" style="color:var(--text-3)">
        Assumptions: Point mass in 1D without air drag (u ∈ [-50, 50] m/s, a ∈ [-20, 20] m/s², t ∈ [0, 30] s).
      </p>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px">
        <label class="tiny">Initial Velocity u (m/s): <strong>${conceptLabState.kin.u}</strong>
          <input id="simKinU" type="range" min="-20" max="30" step="1" value="${conceptLabState.kin.u}" style="width:100%" />
        </label>
        <label class="tiny">Acceleration a (m/s²): <strong>${conceptLabState.kin.a}</strong>
          <input id="simKinA" type="range" min="-10" max="15" step="1" value="${conceptLabState.kin.a}" style="width:100%" />
        </label>
        <label class="tiny">Time t (s): <strong>${conceptLabState.kin.t}</strong>
          <input id="simKinT" type="range" min="0" max="15" step="0.5" value="${conceptLabState.kin.t}" style="width:100%" />
        </label>
      </div>
      <div style="background:#f1f5f9;border-radius:10px;padding:12px;margin-bottom:10px">
        <div style="height:14px;background:#cbd5e1;border-radius:999px;overflow:hidden">
          <div style="width:${barPct}%;height:100%;background:#4f46e5"></div>
        </div>
      </div>
      <div id="simOutputMetrics" style="display:flex;gap:14px;flex-wrap:wrap;font-size:13px">
        <span>Displacement s: <strong>${res.displacementM} m</strong></span>
        <span>Final Velocity v: <strong>${res.finalVelocityMs} m/s</strong></span>
        <span>Avg Velocity: <strong>${res.averageVelocityMs} m/s</strong></span>
      </div>
    </div>`;
  }

  if (conceptLabState.activeSim === 'PROJECTILE') {
    const pRes = calculateProjectileMotion(conceptLabState.proj.v0, conceptLabState.proj.angle, conceptLabState.proj.g);
    return `
    <div id="simProjectile" aria-label="Projectile Motion Simulation">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
        <strong>Projectile Motion (Flat-Ground Ideal Model)</strong>
        <button type="button" class="btn btn-xs btn-outline" id="btnSimReset">Reset Defaults</button>
      </div>
      <p class="tiny mb-3" style="color:var(--text-3)">Assumptions: Zero air resistance, constant g (v0 ∈ [1, 100] m/s, θ ∈ [5°, 85°]).</p>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px">
        <label class="tiny">Initial Speed v0 (m/s): <strong>${conceptLabState.proj.v0}</strong>
          <input id="simProjV0" type="range" min="5" max="60" step="1" value="${conceptLabState.proj.v0}" style="width:100%" />
        </label>
        <label class="tiny">Launch Angle θ (°): <strong>${conceptLabState.proj.angle}</strong>
          <input id="simProjAng" type="range" min="10" max="80" step="1" value="${conceptLabState.proj.angle}" style="width:100%" />
        </label>
      </div>
      <div id="simOutputMetrics" style="display:flex;gap:14px;flex-wrap:wrap;font-size:13px">
        <span>Time of Flight T: <strong>${pRes.timeOfFlightS} s</strong></span>
        <span>Max Height H: <strong>${pRes.maxHeightM} m</strong></span>
        <span>Range R: <strong>${pRes.rangeM} m</strong></span>
      </div>
    </div>`;
  }

  if (conceptLabState.activeSim === 'IDEAL_GAS') {
    const gRes = calculateIdealGas(conceptLabState.gas.n, conceptLabState.gas.t, conceptLabState.gas.v);
    return `
    <div id="simIdealGas" aria-label="Ideal Gas Law Simulation">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
        <strong>Ideal Gas Law (PV = nRT)</strong>
        <button type="button" class="btn btn-xs btn-outline" id="btnSimReset">Reset Defaults</button>
      </div>
      <p class="tiny mb-3" style="color:var(--text-3)">Assumptions: Ideal gas constant R = 0.0821 L·atm/(mol·K), low-pressure regime.</p>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:14px">
        <label class="tiny">Moles n (mol): <strong>${conceptLabState.gas.n}</strong>
          <input id="simGasN" type="range" min="0.5" max="10" step="0.5" value="${conceptLabState.gas.n}" style="width:100%" />
        </label>
        <label class="tiny">Temperature T (K): <strong>${conceptLabState.gas.t}</strong>
          <input id="simGasT" type="range" min="200" max="600" step="10" value="${conceptLabState.gas.t}" style="width:100%" />
        </label>
        <label class="tiny">Volume V (L): <strong>${conceptLabState.gas.v}</strong>
          <input id="simGasV" type="range" min="1" max="50" step="1" value="${conceptLabState.gas.v}" style="width:100%" />
        </label>
      </div>
      <div id="simOutputMetrics" style="display:flex;gap:14px;flex-wrap:wrap;font-size:13px">
        <span>Pressure P (atm): <strong>${gRes.pressureAtm} atm</strong></span>
        <span>Pressure P (kPa): <strong>${gRes.pressureKpa} kPa</strong></span>
      </div>
    </div>`;
  }

  const qRes = evaluateQuadratic(conceptLabState.quad.a, conceptLabState.quad.b, conceptLabState.quad.c);
  const pts = qRes.samples
    .map((pt) => {
      const sx = 210 + pt.x * 28;
      const sy = Math.max(10, Math.min(130, 80 - pt.y * 4));
      return `${sx.toFixed(1)},${sy.toFixed(1)}`;
    })
    .join(' ');
  return `
  <div id="simQuadratic" aria-label="Quadratic Function Graph Explorer">
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px">
      <strong>Quadratic Function Explorer (y = ax² + bx + c)</strong>
      <button type="button" class="btn btn-xs btn-outline" id="btnSimReset">Reset Defaults</button>
    </div>
    <p class="tiny mb-3" style="color:var(--text-3)">
      Assumptions: Real coefficients with a ≠ 0; plotted over x ∈ [-6, 6].
    </p>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:14px">
      <label class="tiny">a: <strong>${conceptLabState.quad.a}</strong>
        <input id="simQuadA" type="range" min="-5" max="5" step="1" value="${conceptLabState.quad.a}" style="width:100%" />
      </label>
      <label class="tiny">b: <strong>${conceptLabState.quad.b}</strong>
        <input id="simQuadB" type="range" min="-10" max="10" step="1" value="${conceptLabState.quad.b}" style="width:100%" />
      </label>
      <label class="tiny">c: <strong>${conceptLabState.quad.c}</strong>
        <input id="simQuadC" type="range" min="-10" max="10" step="1" value="${conceptLabState.quad.c}" style="width:100%" />
      </label>
    </div>
    <svg viewBox="0 0 420 140" style="width:100%;max-width:460px;height:auto;background:#f8fafc;border:1px solid var(--border-2);border-radius:10px;margin-bottom:10px" role="img" aria-label="Parabola plot">
      <line x1="10" y1="80" x2="410" y2="80" stroke="#cbd5e1" stroke-width="1" />
      <line x1="210" y1="10" x2="210" y2="130" stroke="#cbd5e1" stroke-width="1" />
      <polyline fill="none" stroke="#4f46e5" stroke-width="2.5" points="${pts}" />
    </svg>
    <div id="simOutputMetrics" style="display:flex;gap:14px;flex-wrap:wrap;font-size:13px">
      <span>Discriminant D: <strong>${qRes.discriminant}</strong></span>
      <span>Roots: <strong>${escapeHtml(qRes.nature)}</strong></span>
      <span>Vertex: <strong>(${qRes.vertexX}, ${qRes.vertexY})</strong></span>
    </div>
  </div>`;
}

export function studentConceptLab(): string {
  const lab = conceptLabState.labData;
  return `
  <div class="page" id="conceptLabContainer">
    <div class="page-head mb-5">
      <div class="flex-b items-center wrap gap-2 mb-1">
        <span class="tiny" style="color:var(--text-3);font-weight:700">Interactive Science Models</span>
        <button type="button" class="btn btn-sm btn-ghost" data-go="student/learning">&larr; Back to My Learning</button>
      </div>
      <h1 class="h2" style="margin:2px 0">Concept Lab</h1>
      <p style="font-size:13.5px;color:var(--text-2);margin:0">
        Explore interactive simulations, concept explanations, and related practice.
      </p>
    </div>

    ${
      conceptLabState.error
        ? `<div class="card pad mb-4" style="border-left:4px solid #dc2626;color:#991b1b;background:#fef2f2">${escapeHtml(
            conceptLabState.error
          )}</div>`
        : ''
    }

    <div class="card pad mb-5">
      <label class="tiny" for="conceptLabTopicSelect" style="display:block;font-weight:700;margin-bottom:6px">Select Curriculum Concept / Topic</label>
      <select id="conceptLabTopicSelect" class="inp" style="max-width:460px">
        ${conceptLabState.topics
          .map(
            (t) => `<option value="${escapeHtml(t.topic_id)}" ${
              t.topic_id === conceptLabState.selectedTopicId ? 'selected' : ''
            }>Class ${t.grade_number} · ${escapeHtml(t.subject_name)} · ${escapeHtml(t.concept_title)}</option>`
          )
          .join('')}
      </select>
    </div>

    ${
      lab
        ? `
      <div class="grid g-2 mb-5" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px">
        <div class="card pad">
          <div class="tiny" style="color:var(--text-3);font-weight:700">${escapeHtml(lab.subject_name)} · ${escapeHtml(
            lab.chapter_title
          )}</div>
          <h3 class="h3" style="margin:4px 0 8px 0">${escapeHtml(lab.topic_title)}</h3>
          ${
            lab.learning_objective
              ? `<p style="font-size:13px;color:var(--text-2);margin-bottom:10px">${escapeHtml(
                  lab.learning_objective
                )}</p>`
              : ''
          }
          ${
            lab.content_status === 'APPROVED_CONTENT_AVAILABLE'
              ? lab.approved_explanations
                  .map(
                    (ex) => `
                  <div style="padding:10px;border:1px solid var(--border-2);border-radius:8px;margin-bottom:8px">
                    <div style="font-weight:700;font-size:13px">${escapeHtml(ex.title)}</div>
                    <div style="font-size:13px;margin-top:4px">${escapeHtml(ex.content_text)}</div>
                    <div class="tiny" style="color:var(--text-3);margin-top:4px">Source: ${escapeHtml(
                      ex.source_document || 'NCERT'
                    )} p.${ex.source_page ?? '—'}</div>
                  </div>`
                  )
                  .join('')
              : `<div class="card pad" style="background:#fef3c7;color:#92400e;font-size:12.5px">
                  <strong>Content Pending Academic Review:</strong> Staged textbook explanations for this concept are awaiting qualified human reviewer approval before publication.
                </div>`
          }
        </div>

        <div class="card pad">
          <h3 class="h4 mb-3">Observed Performance &amp; Connected Workflow</h3>
          <div style="font-size:13px;margin-bottom:10px">
            Observed Attempts: <strong>${lab.observed_performance.attempt_count}</strong> ·
            Correct: <strong>${lab.observed_performance.correct_count}</strong> ·
            Verified PYQs: <strong>${lab.verified_pyq_count}</strong> ·
            Eligible Practice Qs: <strong>${lab.eligible_practice_count}</strong>
          </div>
          <p class="tiny mb-4" style="color:var(--text-2)">${escapeHtml(lab.recommended_next_action)}</p>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            ${
              lab.eligible_practice_count > 0
                ? `<button type="button" class="btn btn-xs btn-primary" data-go="student/exams">Practice Chapter Exam (${lab.eligible_practice_count})</button>`
                : `<button type="button" class="btn btn-xs btn-outline" disabled title="Requires academically approved practice items">No Eligible Practice Qs Yet</button>`
            }
            <button type="button" class="btn btn-xs btn-outline" data-go="student/pyqs">Verified PYQs</button>
            <button type="button" class="btn btn-xs btn-outline" data-go="student/knowledge">Concept Map</button>
            <button type="button" class="btn btn-xs btn-outline" data-go="student/checkpoints">Knowledge Checkpoints</button>
          </div>
        </div>
      </div>`
        : ''
    }

    <div class="card pad-lg">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px">
        <h3 class="h4" style="margin:0">Interactive Scientific Simulations</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn btn-xs ${
            conceptLabState.activeSim === 'OHMS_LAW' ? 'btn-primary' : 'btn-outline'
          }" data-sim-tab="OHMS_LAW">Ohm's Law Circuit</button>
          <button type="button" class="btn btn-xs ${
            conceptLabState.activeSim === 'KINEMATICS' ? 'btn-primary' : 'btn-outline'
          }" data-sim-tab="KINEMATICS">1D Kinematics</button>
          <button type="button" class="btn btn-xs ${
            conceptLabState.activeSim === 'QUADRATIC' ? 'btn-primary' : 'btn-outline'
          }" data-sim-tab="QUADRATIC">Quadratic Explorer</button>
          <button type="button" class="btn btn-xs ${
            conceptLabState.activeSim === 'PROJECTILE' ? 'btn-primary' : 'btn-outline'
          }" data-sim-tab="PROJECTILE">Projectile Motion</button>
          <button type="button" class="btn btn-xs ${
            conceptLabState.activeSim === 'IDEAL_GAS' ? 'btn-primary' : 'btn-outline'
          }" data-sim-tab="IDEAL_GAS">Ideal Gas Law</button>
        </div>
      </div>
      ${renderActiveSimulation()}
    </div>
    ${renderCopilotWidget({
      title: lab ? `Concept Lab: ${lab.topic_title}` : 'Concept Lab Copilot',
      topicId: lab?.topic_id,
      suggestions: [
        lab ? `Explain ${lab.topic_title}` : 'Explain this concept',
        'Show related verified PYQs',
        'What should I practice next?',
      ],
    })}
  </div>`;
}

export function bindConceptLabEvents(rerender: () => void): void {
  if (!document.getElementById('conceptLabContainer')) return;

  if (!labTopicsLoaded && !conceptLabState.loading) {
    loadConceptLab().then(() => rerender());
    return;
  }

  const topSel = document.getElementById('conceptLabTopicSelect') as HTMLSelectElement | null;
  if (topSel) {
    topSel.onchange = async () => {
      await loadConceptLab(topSel.value);
      rerender();
    };
  }

  document.querySelectorAll<HTMLButtonElement>('button[data-sim-tab]').forEach((btn) => {
    btn.onclick = () => {
      conceptLabState.activeSim = (btn.getAttribute('data-sim-tab') || 'OHMS_LAW') as SimulationKind;
      rerender();
    };
  });

  const btnReset = document.getElementById('btnSimReset');
  if (btnReset) {
    btnReset.onclick = () => {
      conceptLabState.ohm = { v: 12, r1: 4, r2: 8, topology: 'SERIES' };
      conceptLabState.kin = { u: 5, a: 2, t: 4 };
      conceptLabState.quad = { a: 1, b: -2, c: -3 };
      conceptLabState.proj = { v0: 20, angle: 45, g: 9.8 };
      conceptLabState.gas = { n: 1, t: 300, v: 10 };
      rerender();
    };
  }

  const bindRange = (id: string, cb: (val: number) => void) => {
    const el = document.getElementById(id) as HTMLInputElement | null;
    if (el) {
      el.oninput = () => {
        cb(Number(el.value));
        rerender();
      };
    }
  };
  bindRange('simOhmV', (v) => (conceptLabState.ohm.v = v));
  bindRange('simOhmR1', (v) => (conceptLabState.ohm.r1 = v));
  bindRange('simOhmR2', (v) => (conceptLabState.ohm.r2 = v));
  const topoEl = document.getElementById('simOhmTopo') as HTMLSelectElement | null;
  if (topoEl) {
    topoEl.onchange = () => {
      conceptLabState.ohm.topology = topoEl.value as 'SERIES' | 'PARALLEL';
      rerender();
    };
  }

  bindRange('simKinU', (v) => (conceptLabState.kin.u = v));
  bindRange('simKinA', (v) => (conceptLabState.kin.a = v));
  bindRange('simKinT', (v) => (conceptLabState.kin.t = v));

  bindRange('simQuadA', (v) => (conceptLabState.quad.a = v));
  bindRange('simQuadB', (v) => (conceptLabState.quad.b = v));
  bindRange('simQuadC', (v) => (conceptLabState.quad.c = v));

  bindRange('simProjV0', (v) => (conceptLabState.proj.v0 = v));
  bindRange('simProjAng', (v) => (conceptLabState.proj.angle = v));

  const lab = conceptLabState.labData;
  bindCopilotWidgetEvents(
    {
      title: lab ? `Concept Lab: ${lab.topic_title}` : 'Concept Lab Copilot',
      topicId: lab?.topic_id,
      suggestions: [
        lab ? `Explain ${lab.topic_title}` : 'Explain this concept',
        'Show related verified PYQs',
        'What should I practice next?',
      ],
    },
    rerender
  );

  bindRange('simGasN', (v) => (conceptLabState.gas.n = v));
  bindRange('simGasT', (v) => (conceptLabState.gas.t = v));
  bindRange('simGasV', (v) => (conceptLabState.gas.v = v));
}
