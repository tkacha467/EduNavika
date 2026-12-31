// Teacher View Renderers for EduNavika

import { icon } from '../../utils/icons';
import { sparkline } from '../../utils/charts';
import {
  statBlock,
  progressBar,
  statusBadge,
  pageHead,
  closeOverlay,
  toast,
} from '../../components/common';
import { getCurrentUser } from '../../services/authService';
import {
  TEACHER_ASSESSMENTS,
  TEACHER_CONTENT,
} from './teacherData';
import {
  teacherDashboardState,
  loadTeacherCohorts,
  loadSelectedCohortData,
  loadTeacherStudentDrilldown,
  createCohortIntervention,
  cancelCohortIntervention,
  TeacherCohortItem,
} from '../../services/teacherService';

declare const window: any;

export const teacherRosterUiState: {
  search: string;
  statusFilter: 'ALL' | 'ASSESSED' | 'UNASSESSED' | 'NEEDS_ATTENTION';
} = {
  search: '',
  statusFilter: 'ALL',
};

export function filterTeacherStudents<
  T extends {
    student_id: string;
    roll_number: string | null;
    assessed: boolean;
    unresolved_mistakes: number;
    due_revisions: number;
    observed_accuracy_pct: number | null;
  }
>(students: T[]): T[] {
  const q = teacherRosterUiState.search.trim().toLowerCase();
  return students.filter((s) => {
    if (teacherRosterUiState.statusFilter === 'ASSESSED' && !s.assessed) return false;
    if (teacherRosterUiState.statusFilter === 'UNASSESSED' && s.assessed) return false;
    if (
      teacherRosterUiState.statusFilter === 'NEEDS_ATTENTION' &&
      !(s.unresolved_mistakes > 0 || s.due_revisions > 0 || (s.observed_accuracy_pct !== null && s.observed_accuracy_pct < 60))
    ) {
      return false;
    }
    if (q) {
      const hay = `${s.roll_number || ''} ${s.student_id}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

function renderResponsiveStudentDirectory(
  students: Array<{
    student_id: string;
    roll_number: string | null;
    assessed: boolean;
    attempt_count: number;
    observed_accuracy_pct: number | null;
    unresolved_mistakes: number;
    due_revisions: number;
    evidence_sufficiency: string;
  }>
): string {
  const filtered = filterTeacherStudents(students);
  const filterControls = `
    <div class="teacher-filter-row mb-3">
      <input id="teacherStudentSearch" type="search" class="inp" style="max-width:240px"
        placeholder="Search roll number or ID..." value="${esc(teacherRosterUiState.search)}" aria-label="Search students" />
      <select id="teacherStudentFilter" class="inp" style="max-width:210px" aria-label="Filter students by status">
        <option value="ALL" ${teacherRosterUiState.statusFilter === 'ALL' ? 'selected' : ''}>All Students</option>
        <option value="ASSESSED" ${teacherRosterUiState.statusFilter === 'ASSESSED' ? 'selected' : ''}>Assessed</option>
        <option value="UNASSESSED" ${teacherRosterUiState.statusFilter === 'UNASSESSED' ? 'selected' : ''}>Not Assessed Yet</option>
        <option value="NEEDS_ATTENTION" ${teacherRosterUiState.statusFilter === 'NEEDS_ATTENTION' ? 'selected' : ''}>Needs Attention</option>
      </select>
    </div>`;

  if (filtered.length === 0) {
    return `${filterControls}<div class="small muted" style="text-align:center;padding:28px">No enrolled students match the current filter.</div>`;
  }

  return `
    ${filterControls}
    <div class="teacher-student-table-wrap" style="overflow-x:auto">
      <table class="tbl">
        <thead>
          <tr><th>Student / Roll</th><th>Status</th><th>Attempts</th><th>Observed accuracy</th><th>Unresolved mistakes</th><th>Due revisions</th><th></th></tr>
        </thead>
        <tbody>
          ${filtered
            .map(
              (s) => `
            <tr>
              <td class="nm">${esc(s.roll_number || s.student_id)}</td>
              <td>${s.assessed ? '<span class="badge green dot">Assessed</span>' : '<span class="badge grey dot">Not assessed</span>'}</td>
              <td>${s.attempt_count}</td>
              <td><b>${s.observed_accuracy_pct !== null ? `${s.observed_accuracy_pct}%` : 'N/A'}</b></td>
              <td>${s.unresolved_mistakes}</td>
              <td>${s.due_revisions}</td>
              <td class="right"><button class="btn btn-sm btn-outline" type="button" data-td-inspect-student="${esc(s.student_id)}">Inspect</button></td>
            </tr>`
            )
            .join('')}
        </tbody>
      </table>
    </div>
    <div class="teacher-student-cards">
      ${filtered
        .map(
          (s) => `
        <div class="teacher-student-card">
          <div class="flex-b items-center">
            <strong>${esc(s.roll_number || s.student_id)}</strong>
            ${s.assessed ? '<span class="badge green">Assessed</span>' : '<span class="badge grey">Not assessed</span>'}
          </div>
          <div class="tiny" style="color:var(--text-2)">
            Accuracy: <strong>${s.observed_accuracy_pct !== null ? `${s.observed_accuracy_pct}%` : 'N/A'}</strong> (${s.attempt_count} attempts) ·
            Mistakes: <strong>${s.unresolved_mistakes}</strong> · Due revisions: <strong>${s.due_revisions}</strong>
          </div>
          <div>
            <button class="btn btn-xs btn-outline" type="button" data-td-inspect-student="${esc(s.student_id)}">Inspect Student</button>
          </div>
        </div>`
        )
        .join('')}
    </div>`;
}

function esc(value: unknown): string {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function uniqueInstitutions(cohorts: TeacherCohortItem[]): Array<{ id: string; name: string }> {
  const seen = new Map<string, string>();
  for (const c of cohorts) {
    if (!seen.has(c.institution_id)) seen.set(c.institution_id, c.institution_name);
  }
  return Array.from(seen.entries()).map(([id, name]) => ({ id, name }));
}

function sectionsForInstitution(
  cohorts: TeacherCohortItem[],
  institutionId: string
): Array<{ id: string; label: string }> {
  const seen = new Map<string, string>();
  for (const c of cohorts) {
    if (c.institution_id === institutionId && !seen.has(c.section_id)) {
      seen.set(
        c.section_id,
        `Grade ${c.grade_number} · ${c.section_name} (${c.academic_year_label})`
      );
    }
  }
  return Array.from(seen.entries()).map(([id, label]) => ({ id, label }));
}

function subjectsForSection(
  cohorts: TeacherCohortItem[],
  institutionId: string,
  sectionId: string
): Array<{ id: string; name: string; enrolled: number }> {
  const seen = new Map<string, { name: string; enrolled: number }>();
  for (const c of cohorts) {
    if (c.institution_id === institutionId && c.section_id === sectionId && !seen.has(c.subject_id)) {
      seen.set(c.subject_id, { name: c.subject_name, enrolled: c.active_enrolled_students });
    }
  }
  return Array.from(seen.entries()).map(([id, v]) => ({ id, name: v.name, enrolled: v.enrolled }));
}

function renderCohortSelectorBar(): string {
  const { cohorts, selectedInstitutionId, selectedSectionId, selectedSubjectId } = teacherDashboardState;
  const insts = uniqueInstitutions(cohorts);
  const secs = sectionsForInstitution(cohorts, selectedInstitutionId);
  const subjs = subjectsForSection(cohorts, selectedInstitutionId, selectedSectionId);

  return `
    <div class="card pad-sm mb-6" data-testid="td-selector-bar">
      <div class="flex wrap gap-3" style="align-items:flex-end;justify-content:space-between">
        <div class="flex wrap gap-3" style="flex:1;min-width:240px">
          <label style="display:flex;flex-direction:column;gap:4px;min-width:170px;flex:1">
            <span class="tiny">Institution</span>
            <select id="td-inst-select" class="input" aria-label="Select institution">
              ${insts
                .map(
                  (i) =>
                    `<option value="${esc(i.id)}" ${i.id === selectedInstitutionId ? 'selected' : ''}>${esc(i.name)}</option>`
                )
                .join('')}
            </select>
          </label>
          <label style="display:flex;flex-direction:column;gap:4px;min-width:170px;flex:1">
            <span class="tiny">Class &amp; Section</span>
            <select id="td-sec-select" class="input" aria-label="Select class and section">
              ${secs
                .map(
                  (s) =>
                    `<option value="${esc(s.id)}" ${s.id === selectedSectionId ? 'selected' : ''}>${esc(s.label)}</option>`
                )
                .join('')}
            </select>
          </label>
          <label style="display:flex;flex-direction:column;gap:4px;min-width:150px;flex:1">
            <span class="tiny">Subject</span>
            <select id="td-subj-select" class="input" aria-label="Select subject">
              ${subjs
                .map(
                  (sb) =>
                    `<option value="${esc(sb.id)}" ${sb.id === selectedSubjectId ? 'selected' : ''}>${esc(sb.name)} (${sb.enrolled})</option>`
                )
                .join('')}
            </select>
          </label>
        </div>
        <div class="flex wrap gap-2">
          <button id="td-refresh-btn" class="btn btn-sm" type="button">${icon('refresh')} Refresh</button>
          <button id="td-review-link" class="btn btn-sm btn-primary" type="button">${icon('check')} Question Review</button>
        </div>
      </div>
    </div>`;
}

function renderEpistemicNotice(
  mlStatus = 'NOT_READY',
  authorizedObs = 0
): string {
  return `
    <div class="card pad-sm mt-6" data-testid="td-epistemic-notice" style="border-left:3px solid var(--indigo)">
      <div class="flex wrap gap-3" style="justify-content:space-between;align-items:flex-start">
        <div style="flex:1;min-width:220px">
          <div class="flex wrap gap-2 mb-2">
            <span class="badge indigo">OBSERVED_EVIDENCE</span>
            <span class="badge teal">DETERMINISTIC_INDICATORS</span>
            <span class="badge amber">SCIENTIFIC_ML_PREDICTIONS: ${esc(mlStatus)}</span>
          </div>
          <p class="small" style="margin:0;color:var(--text-2)">
            Classroom accuracy, participation, unresolved mistakes, and revision counts reflect observed enrollment-scoped evidence only.
            Intervention suggestions are rule-based deterministic indicators.
            Scientific forgetting predictions remain <b>${esc(mlStatus)}</b> (${authorizedObs} authorized longitudinal observations; no forgetting probabilities are fabricated).
          </p>
        </div>
      </div>
    </div>`;
}

function renderDrilldownPanel(): string {
  const { selectedStudentId, loadingDrilldown, drilldown } = teacherDashboardState;
  if (!selectedStudentId) {
    return `
      <div class="card pad-sm mb-6" id="td-drilldown-panel">
        <div class="flex-b">
          <div>
            <h3 class="h4" style="margin:0">Student intelligence drill-down</h3>
            <div class="small muted">Select any student in the cohort directory to inspect enrollment-scoped observed evidence and deterministic indicators.</div>
          </div>
        </div>
      </div>`;
  }
  if (loadingDrilldown) {
    return `
      <div class="card pad-sm mb-6" id="td-drilldown-panel">
        <div class="small muted">Loading student intelligence…</div>
      </div>`;
  }
  if (!drilldown) return '';

  const oe = drilldown.observed_evidence;
  const di = drilldown.deterministic_indicators;
  const ml = drilldown.scientific_ml_predictions;
  const navAction = di.learning_navigator_primary_action || {};

  return `
    <div class="card mb-6" id="td-drilldown-panel" data-testid="td-drilldown-panel">
      <div class="card-h">
        <div>
          <h3>Student Drill-Down · ${esc(drilldown.roll_number || drilldown.student_id)}</h3>
          <div class="sub">Enrollment-scoped window: ${esc(drilldown.reporting_period_start.slice(0, 10))} to ${esc(drilldown.reporting_period_end.slice(0, 10))}</div>
        </div>
        <div class="right">
          <button id="td-close-drilldown" class="btn btn-sm" type="button">${icon('x')} Close</button>
        </div>
      </div>
      <div class="card-b">
        <div class="flex wrap gap-2 mb-4">
          <span class="badge indigo">OBSERVED_EVIDENCE</span>
          <span class="badge grey">Sufficiency: ${esc(oe.evidence_sufficiency)}</span>
        </div>
        <div class="grid g-4 mb-4">
          ${statBlock('Attempts', `${oe.attempt_count}`, `${oe.correct_count} correct`, 'clipboard')}
          ${statBlock('Observed accuracy', oe.observed_accuracy_pct !== null ? `${oe.observed_accuracy_pct}%` : 'N/A', oe.attempt_count > 0 ? 'Enrollment window' : 'Unassessed', 'chart')}
          ${statBlock('Unresolved mistakes', `${oe.unresolved_mistakes}`, 'Verified mistake bank', 'alert')}
          ${statBlock('Due revisions', `${oe.due_revisions}`, 'Subject-scoped', 'refresh')}
        </div>
        ${oe.mistake_resolution_note ? `<p class="tiny muted mb-3">${esc(oe.mistake_resolution_note)}</p>` : ''}
        <div class="grid g-2">
          <div class="card pad-sm">
            <div class="flex wrap gap-2 mb-2">
              <span class="badge teal">DETERMINISTIC_INDICATORS</span>
            </div>
            <div class="h4 mb-1">Learning Navigator primary action</div>
            <div class="small"><b>${esc(navAction.action_type || 'NONE')}</b> — ${esc(navAction.reason || di.governance_note || 'No deterministic recommendation available')}</div>
          </div>
          <div class="card pad-sm">
            <div class="flex wrap gap-2 mb-2">
              <span class="badge amber">SCIENTIFIC_ML_PREDICTIONS</span>
            </div>
            <div class="h4 mb-1">Model status: ${esc(ml.model_status)}</div>
            <div class="small muted">Authorized longitudinal observations: ${ml.authorized_longitudinal_observations}. Forgetting probabilities available: ${ml.forgetting_probabilities_available ? 'Yes' : 'No'}.</div>
          </div>
        </div>
      </div>
    </div>`;
}

function renderInterventionsSection(): string {
  const {
    analytics,
    studentsPage,
    interventionsData,
    loadingInterventions,
    creatingIntervention,
    interventionFeedback,
    selectedStudentId,
  } = teacherDashboardState;
  const students = studentsPage?.students || [];
  const concepts = analytics?.concept_performance || [];
  const items = interventionsData?.interventions || [];
  const summary = interventionsData?.summary || {
    total: 0,
    assigned: 0,
    in_progress: 0,
    completed: 0,
    overdue: 0,
    cancelled: 0,
  };

  return `
    <div class="card mb-6" id="td-interventions-section" data-testid="td-interventions-section">
      <div class="card-h">
        <div>
          <h3>Teaching Interventions &amp; Assessment Assignments</h3>
          <div class="sub">Assign approved practice, mistake remediation, revisions, or chapter assessments</div>
        </div>
        <div class="right flex wrap gap-2">
          <span class="badge indigo">Assigned: ${summary.assigned ?? 0}</span>
          <span class="badge teal">In Progress: ${summary.in_progress ?? 0}</span>
          <span class="badge green">Completed: ${summary.completed ?? 0}</span>
          <span class="badge coral">Overdue: ${summary.overdue ?? 0}</span>
        </div>
      </div>
      <div class="card-b">
        ${interventionFeedback ? `
          <div class="card pad-sm mb-4" style="border-left:3px solid ${interventionFeedback.kind === 'good' ? 'var(--green)' : 'var(--coral)'}">
            <div class="small">${esc(interventionFeedback.text)}</div>
          </div>
        ` : ''}

        <div class="card pad-sm mb-4" id="td-intervention-form">
          <div class="h4 mb-3">Create New Assignment</div>
          <div class="grid g-4 mb-3">
            <label style="display:flex;flex-direction:column;gap:4px">
              <span class="tiny">Scope</span>
              <select id="td-int-scope" class="input" aria-label="Assignment scope">
                <option value="INDIVIDUAL">Individual Student</option>
                <option value="CLASSROOM">Entire Classroom</option>
              </select>
            </label>
            <label style="display:flex;flex-direction:column;gap:4px">
              <span class="tiny">Student (for Individual)</span>
              <select id="td-int-student" class="input" aria-label="Target student">
                ${students.length === 0 ? `<option value="">No enrolled students</option>` : students.map((s) =>
                  `<option value="${esc(s.student_id)}" ${s.student_id === selectedStudentId ? 'selected' : ''}>${esc(s.roll_number || s.student_id)}</option>`
                ).join('')}
              </select>
            </label>
            <label style="display:flex;flex-direction:column;gap:4px">
              <span class="tiny">Intervention Type</span>
              <select id="td-int-kind" class="input" aria-label="Intervention type">
                <option value="TARGETED_PRACTICE">Targeted Concept Practice</option>
                <option value="MISTAKE_REMEDIATION">Mistake Remediation</option>
                <option value="REVISION_ASSIGNMENT">Revision Assignment</option>
                <option value="CHAPTER_ASSESSMENT">Approved Chapter Assessment</option>
              </select>
            </label>
            <label style="display:flex;flex-direction:column;gap:4px">
              <span class="tiny">Due Date</span>
              <input id="td-int-due" type="date" class="input" aria-label="Due date" />
            </label>
          </div>
          <div class="grid g-2 mb-3">
            <label style="display:flex;flex-direction:column;gap:4px">
              <span class="tiny">Target Topic</span>
              ${concepts.length > 0 ? `
                <select id="td-int-topic" class="input" aria-label="Target topic">
                  ${concepts.map((c) => `<option value="${esc(c.topic_id)}" data-chapter-id="${esc(c.chapter_id)}">${esc(c.topic_title)}</option>`).join('')}
                </select>
              ` : `
                <input id="td-int-topic" type="text" class="input" placeholder="Enter Topic ID (from curriculum)" aria-label="Target topic ID" />
              `}
            </label>
            <label style="display:flex;flex-direction:column;gap:4px">
              <span class="tiny">Pedagogical Reason</span>
              <input id="td-int-reason" type="text" class="input" placeholder="e.g. Address observed mistakes in balancing equations" aria-label="Intervention reason" />
            </label>
          </div>
          <button id="td-int-submit" class="btn btn-primary btn-sm" type="button" ${creatingIntervention || students.length === 0 ? 'disabled' : ''}>
            ${creatingIntervention ? 'Assigning…' : 'Assign Intervention'}
          </button>
        </div>

        ${loadingInterventions && !interventionsData ? `
          <div class="small muted">Loading assigned interventions…</div>
        ` : items.length === 0 ? `
          <div class="small muted" style="text-align:center;padding:20px">No interventions assigned in this cohort yet.</div>
        ` : `
          <div style="overflow-x:auto">
            <table class="tbl">
              <thead>
                <tr><th>Student</th><th>Type</th><th>Scope</th><th>Topic / Chapter</th><th>Reason</th><th>Due</th><th>Status</th><th></th></tr>
              </thead>
              <tbody>
                ${items.map((it) => {
                  const stColor = it.status === 'COMPLETED' ? 'green' : it.status === 'OVERDUE' ? 'coral' : it.status === 'IN_PROGRESS' ? 'teal' : it.status === 'CANCELLED' ? 'grey' : 'indigo';
                  const canCancel = it.status === 'ASSIGNED' || it.status === 'IN_PROGRESS' || it.status === 'OVERDUE';
                  return `
                    <tr>
                      <td class="nm">${esc(it.roll_number || it.student_id)}</td>
                      <td><span class="badge grey">${esc(it.intervention_kind)}</span></td>
                      <td>${esc(it.assignment_scope)}</td>
                      <td>${esc(it.topic_title || it.topic_id)}${it.chapter_title ? `<div class="tiny muted">${esc(it.chapter_title)}</div>` : ''}</td>
                      <td class="small">${esc(it.reason || '')}</td>
                      <td class="tiny">${it.due_at ? esc(it.due_at.slice(0, 10)) : '—'}</td>
                      <td><span class="badge ${stColor}">${esc(it.status)}</span></td>
                      <td class="right">
                        ${canCancel ? `<button class="btn btn-sm" type="button" data-td-cancel-intervention="${esc(it.id)}">Cancel</button>` : '—'}
                      </td>
                    </tr>`;
                }).join('')}
              </tbody>
            </table>
          </div>
        `}
      </div>
    </div>`;
}

/* ---------- Teacher Dashboard ---------- */
export function teacherDashboard(): string {
  const user = getCurrentUser();
  const {
    cohortsLoaded,
    loadingCohorts,
    loadingAnalytics,
    loadingStudents,
    error,
    cohorts,
    analytics,
    studentsPage,
    limit,
    offset,
  } = teacherDashboardState;

  if (loadingCohorts && !cohortsLoaded) {
    return `
      <div class="page">
        <div class="card pad-lg" style="text-align:center;padding:48px 24px">
          <div class="h3 mb-2">Loading institutional cohorts…</div>
          <div class="small muted">Fetching your verified institution, section, and subject assignments.</div>
        </div>
      </div>`;
  }

  if (error) {
    return `
      <div class="page">
        <div class="card pad-lg" style="border-left:4px solid var(--coral)">
          <div class="h3 mb-2">Unable to load live teacher intelligence</div>
          <p class="small muted mb-4">${esc(error)}</p>
          <button id="td-retry-btn" class="btn btn-primary btn-sm" type="button">${icon('refresh')} Retry</button>
        </div>
      </div>`;
  }

  if (cohortsLoaded && cohorts.length === 0) {
    return `
      <div class="page">
        <div class="welcome mb-6">
          <div class="welcome-c">
            <div class="welcome-l">
              <div class="hi">Welcome, ${esc(user.name || 'Faculty Reviewer')}</div>
              <h1>Faculty &amp; Reviewer Workspace</h1>
              <p>You have 0 active institutional cohort assignments. Classroom analytics appear here once an institution administrator assigns a class section and subject.</p>
            </div>
          </div>
        </div>
        <div class="card pad-lg" style="text-align:center;padding:40px 24px">
          <div class="h3 mb-2">No assigned cohorts yet</div>
          <p class="small muted mb-4">You can still review pending academic questions and PYQ diagrams while awaiting cohort assignment.</p>
          <button id="td-review-link" class="btn btn-primary" type="button">${icon('check')} Open Question Review</button>
        </div>
        ${renderEpistemicNotice('NOT_READY', 0)}
      </div>`;
  }

  const accDisplay = analytics?.observed_accuracy_pct !== null && analytics?.observed_accuracy_pct !== undefined
    ? `${analytics.observed_accuracy_pct}%`
    : 'N/A';
  const partDisplay = analytics?.assessment_participation_pct !== null && analytics?.assessment_participation_pct !== undefined
    ? `${analytics.assessment_participation_pct}%`
    : 'N/A';
  const concepts = analytics?.concept_performance || [];
  const misconceptions = analytics?.common_misconceptions || [];
  const interventions = analytics?.intervention_recommendations || [];
  const students = studentsPage?.students || [];
  const totalStudents = studentsPage?.total_count ?? analytics?.total_active_enrolled ?? 0;
  const mlInfo = analytics?.epistemic_contract?.scientific_ml_predictions;

  return `
  <div class="page">
    <div class="welcome mb-6">
      <div class="welcome-c">
        <div class="welcome-l">
          <div class="hi">Teacher Workspace · ${esc(user.name || 'Teacher')}</div>
          <h1>Class Overview</h1>
          <p>${analytics ? `${analytics.assessed_students} of ${analytics.total_active_enrolled} enrolled students assessed in this cohort` : 'Select an assigned class to review student progress and common difficulties.'}</p>
        </div>
      </div>
    </div>

    ${renderCohortSelectorBar()}

    ${(loadingAnalytics || loadingStudents) && !analytics ? `
      <div class="card pad-lg mb-6" style="text-align:center">
        <div class="small muted">Loading cohort analytics and student roster…</div>
      </div>
    ` : ''}

    <div class="prog-overview-grid mb-6">
      ${statBlock('Active enrolled', `${analytics?.total_active_enrolled ?? 0}`, `${analytics?.unassessed_students ?? 0} unassessed`, 'users')}
      ${statBlock('Observed accuracy', accDisplay, analytics ? `${analytics.total_attempts} recorded attempts` : 'Awaiting cohort', 'chart', 'up')}
      ${statBlock('Participation', partDisplay, analytics ? `${analytics.assessed_students}/${analytics.total_active_enrolled} assessed` : '--', 'check', 'up')}
      ${statBlock('Unresolved mistakes', `${analytics?.unresolved_mistake_count ?? 0}`, `Due revisions: ${analytics?.revision_summary?.due_count ?? 0}`, 'alert')}
    </div>

    <div class="prog-two-col mb-6">
      <div class="card">
        <div class="card-h">
          <div><h3>Topic performance</h3><div class="sub">Observed accuracy with sample counts</div></div>
        </div>
        <div class="card-b" role="region" aria-label="Concept performance chart">
          ${concepts.length === 0 ? `
            <div class="small muted" style="text-align:center;padding:28px">No topic attempts recorded in this enrollment window yet.</div>
          ` : concepts.map((c) => {
            const pct = c.observed_accuracy_pct ?? 0;
            const color = c.observed_accuracy_pct === null ? 'grey' : pct >= 70 ? 'green' : pct >= 50 ? 'amber' : 'coral';
            return `
              <div style="padding:10px 0;border-bottom:1px solid var(--border-2)">
                <div class="flex-b mb-1">
                  <span style="font-size:13px;font-weight:600">${esc(c.topic_title)}</span>
                  <span class="tiny">${c.observed_accuracy_pct !== null ? `${c.observed_accuracy_pct}%` : 'N/A'} (${c.correct_count}/${c.attempted_count})</span>
                </div>
                ${progressBar(pct, color)}
              </div>`;
          }).join('')}
        </div>
      </div>

      <div class="card">
        <div class="card-h">
          <div><h3>Common mistakes &amp; revisions</h3><div class="sub">Frequently missed topics and revision status</div></div>
          <span class="badge grey">${analytics?.revision_summary?.completed_count ?? 0} completed revisions</span>
        </div>
        <div class="card-b">
          ${misconceptions.length === 0 ? `
            <div class="small muted" style="text-align:center;padding:28px">No recurring mistakes observed yet.</div>
          ` : misconceptions.map((m) => `
            <div class="flex-b" style="padding:10px 0;border-bottom:1px solid var(--border-2)">
              <div>
                <div style="font-size:13px;font-weight:600">${esc(m.topic_title)}</div>
                <div class="tiny muted">Question ${esc(m.question_id)}</div>
              </div>
              <span class="badge coral">${m.incorrect_count} wrong · ${m.affected_students} students</span>
            </div>`).join('')}
        </div>
      </div>
    </div>

    <div class="card mb-6">
      <div class="card-h">
        <div><h3>Suggested class actions</h3><div class="sub">Recommendations based on observed cohort activity</div></div>
      </div>
      <div class="card-b">
        ${interventions.length === 0 ? `
          <div class="small muted" style="text-align:center;padding:24px">No class actions flagged for the current cohort activity.</div>
        ` : interventions.map((rec) => `
          <div class="flex-b" style="padding:10px 0;border-bottom:1px solid var(--border-2)">
            <div>
              <div style="font-size:13px;font-weight:600">${esc(rec.title || rec.type || 'Recommended action')}</div>
              <div class="tiny muted">${esc(rec.rationale || rec.description || '')}</div>
            </div>
            <span class="badge amber">${esc(rec.priority || 'INFO')}</span>
          </div>`).join('')}
      </div>
    </div>

    <div class="card mb-6">
      <div class="card-h">
        <div><h3>Student directory</h3><div class="sub">Showing ${students.length} of ${totalStudents} enrolled students</div></div>
        <div class="right flex gap-2">
          <button id="td-prev-page" class="btn btn-sm" type="button" ${offset <= 0 ? 'disabled' : ''}>Prev</button>
          <button id="td-next-page" class="btn btn-sm" type="button" ${offset + limit >= totalStudents ? 'disabled' : ''}>Next</button>
        </div>
      </div>
      <div class="card-b">
        ${renderResponsiveStudentDirectory(students)}
      </div>
    </div>

    ${renderDrilldownPanel()}
    ${renderInterventionsSection()}
    ${renderEpistemicNotice(mlInfo?.model_status || 'NOT_READY', mlInfo?.authorized_longitudinal_observations ?? 0)}
  </div>`;
}

/* ---------- My Classes ---------- */
export function teacherClasses(): string {
  const cohorts = teacherDashboardState.cohorts;
  return `
  <div class="page">
    ${pageHead('My Classes', 'Assigned institutional sections', `${cohorts.length} active teacher assignments.`)}
    ${cohorts.length === 0 ? `
      <div class="card pad-lg" style="text-align:center;color:var(--text-3);padding:48px 24px">
        No classes assigned yet. Institutional sections assigned by your administrator will appear here.
      </div>
    ` : `
      <div class="grid g-2">
        ${cohorts.map((c) => `
          <div class="card pad-lg">
            <div class="flex-b mb-2">
              <h3 class="h3">${esc(c.institution_name)}</h3>
              <span class="badge indigo">${c.active_enrolled_students} enrolled</span>
            </div>
            <div class="small muted mb-3">Grade ${c.grade_number} · ${esc(c.section_name)} · ${esc(c.subject_name)} (${esc(c.academic_year_label)})</div>
            <button class="btn btn-sm btn-primary" type="button" onclick="navigate('teacher/dashboard')">Open Live Intelligence</button>
          </div>`).join('')}
      </div>`}
  </div>`;
}

/* ---------- Students ---------- */
export function teacherStudents(): string {
  const students = teacherDashboardState.studentsPage?.students || [];
  const total = teacherDashboardState.studentsPage?.total_count ?? 0;

  return `
  <div class="page">
    ${pageHead('Students', 'Assigned class roster', 'Search, filter, and inspect enrolled students in your selected class.')}
    ${teacherDashboardState.cohorts.length > 0 ? renderCohortSelectorBar() : ''}
    <div class="card mb-6">
      <div class="card-h">
        <h3>Enrolled students</h3>
        <div class="right"><span class="badge grey">Showing ${students.length} of ${total}</span></div>
      </div>
      <div class="card-b">
        ${renderResponsiveStudentDirectory(students)}
      </div>
    </div>
    ${renderDrilldownPanel()}
  </div>`;
}

/* ---------- Student Drawer View ---------- */
export function openStudent(_id: string): void {
  loadTeacherStudentDrilldown(_id);
}

/* ---------- Subjects ---------- */
export function teacherSubjects(): string {
  const classes = teacherDashboardState.cohorts;
  const subjects = [
    { n: 'Mathematics', c: 'MTH', color: '#243B6B', bg: '#E8EDF7', topics: 12, classes: classes.length, avg: '--', kh: '--', weak: 'None flagged' },
    { n: 'Physics', c: 'PHY', color: '#18A6A6', bg: '#E3F5F5', topics: 10, classes: classes.length, avg: '--', kh: '--', weak: 'None flagged' },
  ];

  return `
  <div class="page">
    ${pageHead('Subjects', 'Subjects you teach', 'Physics, Chemistry, Mathematics & Biology · Class 11–12 Science stream.')}
    <div class="grid g-2">
      ${subjects.map(s => `
        <div class="card pad-lg">
          <div class="flex gap-3 mb-4">
            <div class="subj-ic" style="background:${s.bg};color:${s.color};width:52px;height:52px;font-size:15px;border-radius:14px">${s.c}</div>
            <div style="flex:1"><h3 class="h3">${s.n}</h3><div class="small">${s.topics} topics · ${s.classes} classes</div></div>
          </div>
          <div class="grid g-3 mb-4">
            <div><div class="tiny">Class avg</div><div style="font-size:20px;font-weight:800;font-family:Manrope">${s.avg}</div></div>
            <div><div class="tiny">Knowledge health</div><div style="font-size:20px;font-weight:800;font-family:Manrope">${s.kh}</div></div>
            <div><div class="tiny">Topics</div><div style="font-size:20px;font-weight:800;font-family:Manrope">${s.topics}</div></div>
          </div>
          <div class="card pad-sm" style="background:var(--bg);border-color:var(--border)">
            <div class="tiny" style="font-weight:700;color:var(--text-3);text-transform:uppercase;letter-spacing:.04em;margin-bottom:4px">Weak topics</div>
            <div style="font-size:13px;color:var(--text-2)">${s.weak}</div>
          </div>
          <div class="flex gap-2 mt-4">
            <button class="btn btn-primary btn-sm" style="flex:1" onclick="openBuilder()">Create exam</button>
            <button class="btn btn-sm" onclick="navigate('teacher/analytics')">Analytics</button>
          </div>
        </div>`).join('')}
    </div>
  </div>`;
}

/* ---------- Assessments ---------- */
export function teacherAssessments(): string {
  const count = TEACHER_ASSESSMENTS.length;
  return `
  <div class="page">
    ${pageHead('Assessments', 'Your assessments', 'Generate fresh MCQ exams in real time, review and publish, then act on results.',
      `<button class="btn btn-primary" onclick="openBuilder()">${icon('plus')} Create MCQ exam</button>`)}

    <div class="grid g-4 mb-6">
      ${statBlock('Total assessments', `${count}`, count > 0 ? 'This term' : 'None yet', 'clipboard')}
      ${statBlock('Avg. class score', '--', 'No tests taken', 'chart')}
      ${statBlock('Pending review', '0', 'Drafts ready', 'alert')}
      ${statBlock('Questions generated', '0', 'All curriculum-grounded', 'sparkles')}
    </div>

    <div class="card mb-6">
      <div class="card-h"><h3>Your assessments</h3></div>
      <table class="tbl">
        <thead><tr><th>Title</th><th>Subject</th><th>Questions</th><th>Submissions</th><th>Average</th><th>Status</th><th>Date</th><th></th></tr></thead>
        <tbody>
          ${count === 0 ? `
            <tr>
              <td colspan="8" style="text-align:center;padding:36px;color:var(--text-3)">
                No assessments created yet. Click "Create MCQ exam" to generate your first test.
              </td>
            </tr>
          ` : TEACHER_ASSESSMENTS.map(a => `
            <tr>
              <td class="nm">${a.title}</td>
              <td class="muted">${a.subject}</td>
              <td>${a.questions}</td>
              <td>${a.taken || '—'}</td>
              <td>${a.avg ? `<b>${a.avg}%</b>` : '<span class="muted">—</span>'}</td>
              <td>${statusBadge(a.status)}</td>
              <td class="muted">${a.date}</td>
              <td class="right">
                ${a.status === 'completed' ? `<button class="btn btn-sm" onclick="toast('Viewing results for ${a.title}','','good')">Results</button>` : a.status === 'draft' ? `<button class="btn btn-sm btn-primary" onclick="openBuilder()">Review</button>` : `<button class="btn btn-sm" onclick="toast('Viewing assessment ${a.title}','','good')">View</button>`}
              </td>
            </tr>`).join('')}
        </tbody>
      </table>
    </div>

    <div class="grid g-2">
      <div class="card pad">
        <div class="h4 mb-3">${icon('sparkles', 'ic-sm')} How generation works</div>
        <div class="flex-c" style="gap:10px">
          ${[
            { l: 'Teacher selects a topic', done: true },
            { l: 'Relevant curriculum content is retrieved', done: true },
            { l: 'Fresh MCQs are generated from that content', done: true },
            { l: 'Validation & duplicate check', done: true },
            { l: 'Teacher reviews and approves', done: false },
            { l: 'Exam is published to students', done: false },
          ].map((s, i) => `
            <div class="flex gap-3" style="font-size:13px">
              <div style="width:22px;height:22px;border-radius:50%;display:grid;place-items:center;flex:0 0 auto;background:${s.done ? 'var(--green-50)' : 'var(--bg)'};color:${s.done ? 'var(--green)' : 'var(--text-3)'}">${s.done ? icon('check', 'ic-xs') : `<span style="font-size:11px;font-weight:700">${i + 1}</span>`}</div>
              <span style="color:${s.done ? 'var(--text)' : 'var(--text-3)'}">${s.l}</span>
            </div>`).join('')}
        </div>
      </div>

      <div class="card pad">
        <div class="h4 mb-3">${icon('bulb', 'ic-sm')} Quality rules</div>
        <ul style="list-style:none;font-size:13px;color:var(--text-2);line-height:1.7">
          <li>• Every question is grounded in approved curriculum material.</li>
          <li>• Retrieval and teacher approval are required safeguards.</li>
          <li>• Each new exam attempts fresh questions, checked against history.</li>
          <li>• Exactly one correct answer per question.</li>
          <li>• No unsupported facts or off-syllabus content.</li>
        </ul>
      </div>
    </div>
  </div>`;
}

/* ---------- Assignments ---------- */
export function teacherAssignments(): string {
  return `
  <div class="page">
    ${pageHead('Assignments', 'Manage assignments', 'Create, assign and grade work across your classes.', '<button class="btn btn-primary" onclick="toast(\'Create assignment wizard ready\',\'\',\'good\')">' + icon('plus') + ' New assignment</button>')}
    <div class="grid g-4 mb-6">
      ${statBlock('Active', 0, 'Currently assigned', 'edit')}
      ${statBlock('Submitted', 0, 'This week', 'check')}
      ${statBlock('Pending', 0, 'Awaiting students', 'clock')}
      ${statBlock('Avg. score', '--', 'Across graded work', 'award')}
    </div>
    <div class="card">
      <div class="card-h"><h3>All assignments</h3></div>
      <table class="tbl">
        <thead><tr><th>Assignment</th><th>Subject</th><th>Class</th><th>Due date</th><th>Submitted</th><th>Avg. score</th><th></th></tr></thead>
        <tbody>
          <tr>
            <td colspan="7" style="text-align:center;padding:36px;color:var(--text-3)">
              No assignments created yet. Click "New assignment" to create your first class assignment.
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>`;
}

/* ---------- Attendance ---------- */
export function teacherAttendance(): string {
  return `
  <div class="page">
    ${pageHead('Attendance', 'Daily attendance', 'Mark and review attendance for today across your classes.', '<button class="btn btn-primary" onclick="toast(\'Today attendance marked\',\'Saved to database\',\'good\')">' + icon('check') + ' Mark today\'s attendance</button>')}
    <div class="grid g-4 mb-6">
      ${statBlock('Present today', '0', 'of 0 students', 'check')}
      ${statBlock('Absent', '0', 'Marked absent', 'alert')}
      ${statBlock('Attendance rate', '--', 'No records today', 'chart')}
      ${statBlock('Low attendance', '0', 'Below 75%', 'alert')}
    </div>
    <div class="card mb-6">
      <div class="card-h"><h3>Today · Live Record</h3></div>
      <table class="tbl">
        <thead><tr><th>Class</th><th>Present</th><th>Absent</th><th>Rate</th><th>Marked by</th><th></th></tr></thead>
        <tbody>
          <tr>
            <td colspan="6" style="text-align:center;padding:36px;color:var(--text-3)">
              No attendance records found for today. Click "Mark today's attendance" to record class presence.
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="card">
      <div class="card-h"><h3>Attendance trend</h3></div>
      <div class="card-b">${sparkline([0, 0, 0, 0, 0, 0, 0], 600, 160, '#2E9B68')}</div>
    </div>
  </div>`;
}

/* ---------- Content ---------- */
export function teacherContent(): string {
  const count = TEACHER_CONTENT.length;
  return `
  <div class="page">
    ${pageHead('Content', 'Content management', 'Upload, organise and publish learning materials for your subjects.', '<button class="btn btn-primary" onclick="toast(\'Upload dialog opened\',\'\',\'good\')">' + icon('plus') + ' Upload material</button>')}
    <div class="grid g-4 mb-6">
      ${statBlock('Total files', `${count}`, 'Across all subjects', 'folder')}
      ${statBlock('Published', '0', 'Visible to students', 'check')}
      ${statBlock('Drafts', '0', 'Pending review', 'edit')}
      ${statBlock('Downloads', '0', 'This month', 'download')}
    </div>
    <div class="grid g-3">
      ${count === 0 ? `
        <div class="card pad-lg" style="grid-column:1/-1;text-align:center;color:var(--text-3);padding:48px 24px">
          No study materials uploaded yet. Click "Upload material" to add content for your students.
        </div>
      ` : TEACHER_CONTENT.map(c => `
        <div class="card hoverable pad" style="cursor:pointer" onclick="toast('Selected ${c.title}','','good')">
          <div class="flex gap-3 mb-4">
            <div class="qa-tile" style="padding:0;border:0;background:var(--indigo-50);width:44px;height:44px;justify-content:center;border-radius:11px">
              <span style="color:var(--indigo);display:grid;place-items:center">${icon(c.type === 'Video' ? 'video' : c.type === 'Presentation' ? 'layers' : c.type === 'Practice' ? 'target' : 'file')}</span>
            </div>
            <div style="flex:1;min-width:0"><div class="h4" style="font-size:13.5px;line-height:1.35">${c.title}</div><div class="tiny mt-1">${c.subject}</div></div>
          </div>
          <div class="flex-b"><span class="badge indigo">${c.type}</span><span class="tiny">${c.size} · ${c.updated}</span></div>
        </div>`).join('')}
    </div>
  </div>`;
}

/* ---------- Analytics ---------- */
export function teacherAnalytics(): string {
  const an = teacherDashboardState.analytics;
  return `
  <div class="page">
    ${pageHead('Analytics', 'Cohort analytics', 'Observed classroom performance, participation, and concept-level accuracy.')}
    ${teacherDashboardState.cohorts.length > 0 ? renderCohortSelectorBar() : ''}
    <div class="grid g-4 mb-6">
      ${statBlock('Observed accuracy', an?.observed_accuracy_pct !== null && an?.observed_accuracy_pct !== undefined ? `${an.observed_accuracy_pct}%` : 'N/A', an ? `Evidence: ${an.evidence_sufficiency}` : 'No cohort selected', 'chart')}
      ${statBlock('Participation', an?.assessment_participation_pct !== null && an?.assessment_participation_pct !== undefined ? `${an.assessment_participation_pct}%` : 'N/A', 'Enrolled cohort', 'check')}
      ${statBlock('Due revisions', `${an?.revision_summary?.due_count ?? 0}`, `${an?.revision_summary?.completed_count ?? 0} completed`, 'refresh')}
      ${statBlock('Unresolved mistakes', `${an?.unresolved_mistake_count ?? 0}`, 'Verified mistake bank', 'alert')}
    </div>
    ${renderEpistemicNotice(an?.epistemic_contract?.scientific_ml_predictions?.model_status || 'NOT_READY', an?.epistemic_contract?.scientific_ml_predictions?.authorized_longitudinal_observations ?? 0)}
  </div>`;
}

/* ---------- Revision Insights ---------- */
export function teacherRevision(): string {
  const an = teacherDashboardState.analytics;
  const due = an?.revision_summary?.due_count ?? 0;
  const completed = an?.revision_summary?.completed_count ?? 0;

  return `
  <div class="page">
    ${pageHead('Revision Insights', 'Class revision overview', 'Subject-scoped revision monitoring for the active cohort.')}
    ${teacherDashboardState.cohorts.length > 0 ? renderCohortSelectorBar() : ''}
    <div class="grid g-3 mb-6">
      ${statBlock('Due revisions', `${due}`, 'Active enrollment window', 'refresh')}
      ${statBlock('Completed revisions', `${completed}`, 'Active enrollment window', 'check')}
      ${statBlock('ML forgetting predictions', 'NOT_READY', '0 authorized longitudinal obs', 'alert')}
    </div>
    ${renderEpistemicNotice(an?.epistemic_contract?.scientific_ml_predictions?.model_status || 'NOT_READY', an?.epistemic_contract?.scientific_ml_predictions?.authorized_longitudinal_observations ?? 0)}
  </div>`;
}

/* ---------- Notifications ---------- */
export function teacherNotifications(): string {
  const notifs = [
    { t: 'Welcome to EduNavika Teacher Portal', b: 'Your teacher workspace is ready. You can generate assessments and manage your curriculum from here.', time: 'Just now', urgent: false },
  ];
  return `
  <div class="page">
    ${pageHead('Notifications', 'Notification center', 'System alerts, student activity and academic updates.', '<button class="btn" onclick="toast(\'All marked as read\',\'You are up to date\',\'good\')">' + icon('check') + ' Mark all read</button>')}
    <div class="card">
      <div class="card-b">
        ${notifs.map(n => `
          <div class="notice">
            <span class="n-dot teal"></span>
            <div class="n-body"><b>${n.t}</b><p>${n.b}</p><div class="n-time">${icon('clock', 'ic-xs')} ${n.time}</div></div>
          </div>`).join('')}
      </div>
    </div>
  </div>`;
}

/* ---------- Teacher Profile ---------- */
export function teacherProfile(): string {
  const u = getCurrentUser();
  const studentsCount = teacherDashboardState.analytics?.total_active_enrolled ?? 0;
  return `
  <div class="page">
    ${pageHead('Profile', 'Your profile', 'Personal and professional information.', `<button class="btn btn-primary" onclick="window.openChangePasswordModal()">${icon('lock', 'ic-xs')} Change Password</button>`)}
    <div class="card mb-6">
      <div class="card-b" style="padding:28px">
        <div class="flex gap-5 wrap">
          <div class="av xl" style="background:linear-gradient(135deg,var(--violet),var(--indigo))">${u.initials}</div>
          <div style="flex:1;min-width:220px">
            <h1 class="h1 mb-2">${u.name}</h1>
            <p class="body mb-3">${u.subjects || 'Physics, Chemistry, Mathematics & Biology'} · Class 11–12 · Science stream</p>
            <div class="flex gap-2 wrap">
              <span class="badge indigo">${u.school}</span>
              <span class="badge grey">${u.email}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
    <div class="grid g-2">
      <div class="card">
        <div class="card-h"><h3>Professional information</h3></div>
        <div class="card-b">
          ${[
            ['Full name', u.name],
            ['Email', u.email],
            ['Department', 'Science'],
            ['Subjects', u.subjects || 'Mathematics, Physics'],
            ['Classes', 'Class 11–12 · Science'],
            ['Status', 'Active Faculty'],
          ].map(([k, v]) => `
            <div class="flex-b" style="padding:11px 0;border-bottom:1px solid var(--border-2);font-size:13px">
              <span class="muted">${k}</span><b>${v}</b>
            </div>`).join('')}
        </div>
      </div>
      <div class="card">
        <div class="card-h"><h3>Teaching snapshot</h3></div>
        <div class="card-b">
          <div class="grid g-2">
            ${statBlock('Students', `${studentsCount}`, 'Enrolled', 'users')}
            ${statBlock('Avg. class score', '--', 'No tests taken', 'chart')}
            ${statBlock('Assessments created', `${TEACHER_ASSESSMENTS.length}`, 'Published', 'clipboard')}
            ${statBlock('Content pieces', `${TEACHER_CONTENT.length}`, 'Published', 'folder')}
          </div>
        </div>
      </div>
    </div>
  </div>`;
}

export function bindTeacherDashboardEvents(rerender: () => void): void {
  if (!teacherDashboardState.cohortsLoaded && !teacherDashboardState.loadingCohorts) {
    loadTeacherCohorts()
      .then(() => {
        if (
          teacherDashboardState.selectedSectionId &&
          !teacherDashboardState.analytics &&
          !teacherDashboardState.loadingAnalytics
        ) {
          return loadSelectedCohortData();
        }
        return undefined;
      })
      .then(() => rerender());
  }

  const instSel = document.getElementById('td-inst-select') as HTMLSelectElement | null;
  if (instSel) {
    instSel.onchange = () => {
      const nextInst = instSel.value;
      const secs = sectionsForInstitution(teacherDashboardState.cohorts, nextInst);
      const nextSec = secs[0]?.id || '';
      const subjs = subjectsForSection(teacherDashboardState.cohorts, nextInst, nextSec);
      teacherDashboardState.selectedInstitutionId = nextInst;
      teacherDashboardState.selectedSectionId = nextSec;
      teacherDashboardState.selectedSubjectId = subjs[0]?.id || '';
      teacherDashboardState.offset = 0;
      teacherDashboardState.selectedStudentId = null;
      teacherDashboardState.drilldown = null;
      teacherDashboardState.analytics = null;
      teacherDashboardState.studentsPage = null;
      rerender();
      loadSelectedCohortData().then(() => rerender());
    };
  }

  const secSel = document.getElementById('td-sec-select') as HTMLSelectElement | null;
  if (secSel) {
    secSel.onchange = () => {
      const nextSec = secSel.value;
      const subjs = subjectsForSection(
        teacherDashboardState.cohorts,
        teacherDashboardState.selectedInstitutionId,
        nextSec
      );
      teacherDashboardState.selectedSectionId = nextSec;
      teacherDashboardState.selectedSubjectId = subjs[0]?.id || '';
      teacherDashboardState.offset = 0;
      teacherDashboardState.selectedStudentId = null;
      teacherDashboardState.drilldown = null;
      teacherDashboardState.analytics = null;
      teacherDashboardState.studentsPage = null;
      rerender();
      loadSelectedCohortData().then(() => rerender());
    };
  }

  const subjSel = document.getElementById('td-subj-select') as HTMLSelectElement | null;
  if (subjSel) {
    subjSel.onchange = () => {
      teacherDashboardState.selectedSubjectId = subjSel.value;
      teacherDashboardState.offset = 0;
      teacherDashboardState.selectedStudentId = null;
      teacherDashboardState.drilldown = null;
      teacherDashboardState.analytics = null;
      teacherDashboardState.studentsPage = null;
      rerender();
      loadSelectedCohortData().then(() => rerender());
    };
  }

  const refreshBtn = document.getElementById('td-refresh-btn');
  if (refreshBtn) {
    refreshBtn.onclick = () => {
      loadTeacherCohorts(true)
        .then(() => loadSelectedCohortData())
        .then(() => rerender());
    };
  }

  const retryBtn = document.getElementById('td-retry-btn');
  if (retryBtn) {
    retryBtn.onclick = () => {
      loadTeacherCohorts(true)
        .then(() => loadSelectedCohortData())
        .then(() => rerender());
    };
  }

  const reviewBtn = document.getElementById('td-review-link');
  if (reviewBtn) {
    reviewBtn.onclick = () => {
      window.navigate?.('teacher/review');
    };
  }

  const prevBtn = document.getElementById('td-prev-page');
  if (prevBtn) {
    prevBtn.onclick = () => {
      teacherDashboardState.offset = Math.max(0, teacherDashboardState.offset - teacherDashboardState.limit);
      loadSelectedCohortData().then(() => rerender());
    };
  }

  const nextBtn = document.getElementById('td-next-page');
  if (nextBtn) {
    nextBtn.onclick = () => {
      teacherDashboardState.offset += teacherDashboardState.limit;
      loadSelectedCohortData().then(() => rerender());
    };
  }

  const stuSearch = document.getElementById('teacherStudentSearch') as HTMLInputElement | null;
  if (stuSearch) {
    stuSearch.oninput = () => {
      teacherRosterUiState.search = stuSearch.value;
      rerender();
      const restored = document.getElementById('teacherStudentSearch') as HTMLInputElement | null;
      if (restored) {
        restored.focus();
        const len = restored.value.length;
        restored.setSelectionRange(len, len);
      }
    };
  }

  const stuFilter = document.getElementById('teacherStudentFilter') as HTMLSelectElement | null;
  if (stuFilter) {
    stuFilter.onchange = () => {
      teacherRosterUiState.statusFilter = (stuFilter.value || 'ALL') as any;
      rerender();
    };
  }

  document.querySelectorAll<HTMLButtonElement>('[data-td-inspect-student]').forEach((btn) => {
    btn.onclick = () => {
      const sid = btn.getAttribute('data-td-inspect-student');
      if (!sid) return;
      loadTeacherStudentDrilldown(sid).then(() => rerender());
    };
  });

  const closeDrilldown = document.getElementById('td-close-drilldown');
  if (closeDrilldown) {
    closeDrilldown.onclick = () => {
      teacherDashboardState.selectedStudentId = null;
      teacherDashboardState.drilldown = null;
      rerender();
    };
  }

  const intScope = document.getElementById('td-int-scope') as HTMLSelectElement | null;
  const intStudent = document.getElementById('td-int-student') as HTMLSelectElement | null;
  if (intScope && intStudent) {
    intScope.onchange = () => {
      intStudent.disabled = intScope.value === 'CLASSROOM';
    };
  }

  const intSubmit = document.getElementById('td-int-submit');
  if (intSubmit) {
    intSubmit.onclick = () => {
      const scope = (document.getElementById('td-int-scope') as HTMLSelectElement | null)?.value || 'INDIVIDUAL';
      const studentId = (document.getElementById('td-int-student') as HTMLSelectElement | null)?.value || '';
      const kind = (document.getElementById('td-int-kind') as HTMLSelectElement | null)?.value || 'TARGETED_PRACTICE';
      const topicEl = document.getElementById('td-int-topic') as HTMLSelectElement | HTMLInputElement | null;
      const topicId = topicEl?.value?.trim() || '';
      const reason = (document.getElementById('td-int-reason') as HTMLInputElement | null)?.value?.trim() || '';
      const dueRaw = (document.getElementById('td-int-due') as HTMLInputElement | null)?.value || '';
      if (!topicId || !reason) {
        teacherDashboardState.interventionFeedback = {
          kind: 'bad',
          text: 'Please provide both a target topic and a pedagogical reason.',
        };
        rerender();
        return;
      }
      let chapterId: string | null = null;
      if (topicEl && topicEl instanceof HTMLSelectElement) {
        const opt = topicEl.selectedOptions[0];
        chapterId = opt?.getAttribute('data-chapter-id') || null;
      }
      const dueAt = dueRaw ? `${dueRaw}T23:59:59Z` : null;
      rerender();
      createCohortIntervention({
        intervention_kind: kind,
        assignment_scope: scope,
        student_id: scope === 'INDIVIDUAL' ? studentId : null,
        topic_id: topicId,
        chapter_id: chapterId,
        reason,
        due_at: dueAt,
      }).then(() => rerender());
    };
  }

  document.querySelectorAll<HTMLButtonElement>('[data-td-cancel-intervention]').forEach((btn) => {
    btn.onclick = () => {
      const aid = btn.getAttribute('data-td-cancel-intervention');
      if (!aid) return;
      cancelCohortIntervention(aid).then(() => rerender());
    };
  });
}

// Global browser window bindings
if (typeof window !== 'undefined') {
  window.openStudent = openStudent;
  window.closeOverlay = closeOverlay;
  window.toast = toast;
}
