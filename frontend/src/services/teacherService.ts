// Typed Live API Service for Sprint 7D Teacher & Institutional Intelligence

import { request } from './api';

export interface TeacherCohortItem {
  institution_id: string;
  institution_name: string;
  academic_year_id: string;
  academic_year_label: string;
  section_id: string;
  section_name: string;
  grade_number: number;
  subject_id: string;
  subject_name: string;
  assignment_role: string;
  active_enrolled_students: number;
}

export interface ConceptPerformanceSummary {
  topic_id: string;
  topic_title: string;
  chapter_id: string;
  attempted_count: number;
  correct_count: number;
  observed_accuracy_pct: number | null;
  evidence_status: string;
}

export interface MisconceptionSummary {
  question_id: string;
  topic_id: string;
  topic_title: string;
  incorrect_count: number;
  affected_students: number;
}

export interface RevisionSummary {
  due_count: number;
  completed_count: number;
}

export interface SectionAnalyticsResponse {
  institution_id: string;
  section_id: string;
  subject_id: string;
  reporting_period_start: string;
  reporting_period_end: string;
  total_active_enrolled: number;
  assessed_students: number;
  unassessed_students: number;
  total_attempts: number;
  observed_accuracy_pct: number | null;
  assessment_participation_pct: number | null;
  evidence_sufficiency: string;
  unresolved_mistake_count: number;
  concept_performance: ConceptPerformanceSummary[];
  common_misconceptions: MisconceptionSummary[];
  revision_summary: RevisionSummary;
  intervention_recommendations: Array<Record<string, any>>;
  epistemic_contract: {
    observed_evidence_note: string;
    deterministic_indicators_note: string;
    scientific_ml_predictions: {
      model_status: string;
      authorized_longitudinal_observations: number;
      forgetting_probabilities_available: boolean;
    };
  };
}

export interface SectionStudentSummary {
  student_id: string;
  roll_number: string | null;
  assessed: boolean;
  attempt_count: number;
  observed_accuracy_pct: number | null;
  unresolved_mistakes: number;
  due_revisions: number;
  evidence_sufficiency: string;
}

export interface SectionStudentsPageResponse {
  institution_id: string;
  section_id: string;
  subject_id: string;
  total_count: number;
  limit: number;
  offset: number;
  students: SectionStudentSummary[];
}

export interface StudentIntelligenceResponse {
  institution_id: string;
  section_id: string;
  subject_id: string;
  student_id: string;
  roll_number: string | null;
  enrolled_at: string;
  reporting_period_start: string;
  reporting_period_end: string;
  observed_evidence: {
    attempt_count: number;
    correct_count: number;
    observed_accuracy_pct: number | null;
    unresolved_mistakes: number;
    due_revisions: number;
    evidence_sufficiency: string;
    mistake_resolution_note?: string;
  };
  deterministic_indicators: {
    learning_navigator_primary_action?: Record<string, any>;
    governance_note?: string;
  };
  scientific_ml_predictions: {
    model_status: string;
    authorized_longitudinal_observations: number;
    forgetting_probabilities_available: boolean;
  };
}

export interface TeacherInterventionItem {
  id: string;
  teacher_id: string;
  student_id: string;
  roll_number: string | null;
  institution_id: string | null;
  academic_year_id: string | null;
  section_id: string | null;
  subject_id: string | null;
  chapter_id: string | null;
  chapter_title: string | null;
  topic_id: string;
  topic_title: string | null;
  assignment_scope: string;
  classroom_batch_id: string | null;
  intervention_kind: string;
  status: string;
  stored_status: string;
  reason: string | null;
  supporting_evidence: Record<string, any> | null;
  completion_evidence: Record<string, any> | null;
  revision_plan_id: string | null;
  due_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  created_at: string | null;
  research_consent_required: boolean;
  source?: string | null;
}

export interface TeacherInterventionListResponse {
  summary: Record<string, number>;
  interventions: TeacherInterventionItem[];
}

export interface TeacherInterventionCreatePayload {
  institution_id: string;
  section_id: string;
  subject_id: string;
  intervention_kind: string;
  assignment_scope: string;
  student_id?: string | null;
  topic_id?: string | null;
  chapter_id?: string | null;
  reason: string;
  due_at?: string | null;
  supporting_evidence?: Record<string, any> | null;
  note?: string | null;
}

export const teacherDashboardState = {
  epoch: 0,
  cohortsLoaded: false,
  loadingCohorts: false,
  loadingAnalytics: false,
  loadingStudents: false,
  loadingInterventions: false,
  creatingIntervention: false,
  interventionFeedback: null as { kind: 'good' | 'bad'; text: string } | null,
  loadingDrilldown: false,
  error: null as string | null,
  cohorts: [] as TeacherCohortItem[],
  selectedInstitutionId: '' as string,
  selectedSectionId: '' as string,
  selectedSubjectId: '' as string,
  analytics: null as SectionAnalyticsResponse | null,
  studentsPage: null as SectionStudentsPageResponse | null,
  interventionsData: null as TeacherInterventionListResponse | null,
  limit: 10,
  offset: 0,
  selectedStudentId: null as string | null,
  drilldown: null as StudentIntelligenceResponse | null,
};

const activeControllers: Record<string, AbortController | null> = {
  cohorts: null,
  analytics: null,
  students: null,
  interventions: null,
  drilldown: null,
};

function abortKey(key: string): AbortSignal {
  if (activeControllers[key]) {
    activeControllers[key]?.abort();
  }
  const ctrl = new AbortController();
  activeControllers[key] = ctrl;
  return ctrl.signal;
}

export function resetTeacherDashboardState(): void {
  teacherDashboardState.epoch += 1;
  Object.keys(activeControllers).forEach((k) => {
    activeControllers[k]?.abort();
    activeControllers[k] = null;
  });
  teacherDashboardState.cohortsLoaded = false;
  teacherDashboardState.loadingCohorts = false;
  teacherDashboardState.loadingAnalytics = false;
  teacherDashboardState.loadingStudents = false;
  teacherDashboardState.loadingInterventions = false;
  teacherDashboardState.creatingIntervention = false;
  teacherDashboardState.interventionFeedback = null;
  teacherDashboardState.loadingDrilldown = false;
  teacherDashboardState.error = null;
  teacherDashboardState.cohorts = [];
  teacherDashboardState.selectedInstitutionId = '';
  teacherDashboardState.selectedSectionId = '';
  teacherDashboardState.selectedSubjectId = '';
  teacherDashboardState.analytics = null;
  teacherDashboardState.studentsPage = null;
  teacherDashboardState.interventionsData = null;
  teacherDashboardState.offset = 0;
  teacherDashboardState.selectedStudentId = null;
  teacherDashboardState.drilldown = null;
}

export const teacherService = {
  getMyCohorts(signal?: AbortSignal): Promise<TeacherCohortItem[]> {
    return request<TeacherCohortItem[]>('/teacher/my-cohorts', { signal });
  },

  getCohortAnalytics(
    sectionId: string,
    institutionId: string,
    subjectId: string,
    signal?: AbortSignal
  ): Promise<SectionAnalyticsResponse> {
    const q = new URLSearchParams({ institution_id: institutionId, subject_id: subjectId });
    return request<SectionAnalyticsResponse>(`/teacher/cohorts/${encodeURIComponent(sectionId)}/analytics?${q}`, {
      signal,
    });
  },

  getCohortStudents(
    sectionId: string,
    institutionId: string,
    subjectId: string,
    limit = 10,
    offset = 0,
    signal?: AbortSignal
  ): Promise<SectionStudentsPageResponse> {
    const q = new URLSearchParams({
      institution_id: institutionId,
      subject_id: subjectId,
      limit: String(limit),
      offset: String(offset),
    });
    return request<SectionStudentsPageResponse>(`/teacher/cohorts/${encodeURIComponent(sectionId)}/students?${q}`, {
      signal,
    });
  },

  getStudentIntelligence(
    sectionId: string,
    studentId: string,
    institutionId: string,
    subjectId: string,
    signal?: AbortSignal
  ): Promise<StudentIntelligenceResponse> {
    const q = new URLSearchParams({ institution_id: institutionId, subject_id: subjectId });
    return request<StudentIntelligenceResponse>(
      `/teacher/cohorts/${encodeURIComponent(sectionId)}/students/${encodeURIComponent(studentId)}/intelligence?${q}`,
      { signal }
    );
  },

  listCohortInterventions(
    sectionId: string,
    institutionId: string,
    subjectId: string,
    signal?: AbortSignal
  ): Promise<TeacherInterventionListResponse> {
    const q = new URLSearchParams({ institution_id: institutionId, subject_id: subjectId });
    return request<TeacherInterventionListResponse>(
      `/teacher/cohorts/${encodeURIComponent(sectionId)}/interventions?${q}`,
      { signal }
    );
  },

  createIntervention(payload: TeacherInterventionCreatePayload): Promise<{
    created_count: number;
    skipped_duplicates: number;
    interventions: TeacherInterventionItem[];
  }> {
    return request('/teacher/interventions', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  cancelIntervention(actionId: string): Promise<TeacherInterventionItem> {
    return request(`/teacher/interventions/${encodeURIComponent(actionId)}/cancel`, {
      method: 'POST',
    });
  },

  listStudentInterventions(signal?: AbortSignal): Promise<TeacherInterventionItem[]> {
    return request<TeacherInterventionItem[]>('/student/interventions', { signal });
  },

  openStudentIntervention(actionId: string): Promise<TeacherInterventionItem> {
    return request<TeacherInterventionItem>(`/student/interventions/${encodeURIComponent(actionId)}/open`, {
      method: 'POST',
    });
  },

  completeStudentIntervention(actionId: string): Promise<TeacherInterventionItem> {
    return request<TeacherInterventionItem>(`/student/interventions/${encodeURIComponent(actionId)}/complete`, {
      method: 'POST',
    });
  },
};

export async function loadTeacherCohorts(force = false): Promise<void> {
  if (teacherDashboardState.loadingCohorts) return;
  if (teacherDashboardState.cohortsLoaded && !force) return;
  const epoch = teacherDashboardState.epoch;
  const signal = abortKey('cohorts');
  teacherDashboardState.loadingCohorts = true;
  teacherDashboardState.error = null;
  try {
    const cohorts = await teacherService.getMyCohorts(signal);
    if (epoch !== teacherDashboardState.epoch) return;
    teacherDashboardState.cohorts = cohorts || [];
    teacherDashboardState.cohortsLoaded = true;
    if (teacherDashboardState.cohorts.length > 0 && !teacherDashboardState.selectedSectionId) {
      const first = teacherDashboardState.cohorts[0];
      teacherDashboardState.selectedInstitutionId = first.institution_id;
      teacherDashboardState.selectedSectionId = first.section_id;
      teacherDashboardState.selectedSubjectId = first.subject_id;
    }
  } catch (err: any) {
    if (err?.name === 'AbortError' || epoch !== teacherDashboardState.epoch) return;
    teacherDashboardState.cohortsLoaded = true;
    teacherDashboardState.error = err?.message || 'Unable to load assigned cohorts.';
  } finally {
    if (epoch === teacherDashboardState.epoch) {
      teacherDashboardState.loadingCohorts = false;
    }
  }
}

export async function loadSelectedCohortData(): Promise<void> {
  const { selectedInstitutionId, selectedSectionId, selectedSubjectId, limit, offset } = teacherDashboardState;
  if (!selectedInstitutionId || !selectedSectionId || !selectedSubjectId) return;
  const epoch = teacherDashboardState.epoch;
  const sigA = abortKey('analytics');
  const sigS = abortKey('students');
  const sigI = abortKey('interventions');
  teacherDashboardState.loadingAnalytics = true;
  teacherDashboardState.loadingStudents = true;
  teacherDashboardState.loadingInterventions = true;
  teacherDashboardState.error = null;
  try {
    const [an, st, iv] = await Promise.all([
      teacherService.getCohortAnalytics(selectedSectionId, selectedInstitutionId, selectedSubjectId, sigA),
      teacherService.getCohortStudents(selectedSectionId, selectedInstitutionId, selectedSubjectId, limit, offset, sigS),
      teacherService.listCohortInterventions(selectedSectionId, selectedInstitutionId, selectedSubjectId, sigI),
    ]);
    if (epoch !== teacherDashboardState.epoch) return;
    teacherDashboardState.analytics = an;
    teacherDashboardState.studentsPage = st;
    teacherDashboardState.interventionsData = iv;
  } catch (err: any) {
    if (err?.name === 'AbortError' || epoch !== teacherDashboardState.epoch) return;
    teacherDashboardState.error = err?.message || 'Unable to load cohort analytics.';
  } finally {
    if (epoch === teacherDashboardState.epoch) {
      teacherDashboardState.loadingAnalytics = false;
      teacherDashboardState.loadingStudents = false;
      teacherDashboardState.loadingInterventions = false;
    }
  }
}

export async function createCohortIntervention(
  payload: Omit<TeacherInterventionCreatePayload, 'institution_id' | 'section_id' | 'subject_id'>
): Promise<boolean> {
  const { selectedInstitutionId, selectedSectionId, selectedSubjectId } = teacherDashboardState;
  if (!selectedInstitutionId || !selectedSectionId || !selectedSubjectId) return false;
  const epoch = teacherDashboardState.epoch;
  teacherDashboardState.creatingIntervention = true;
  teacherDashboardState.interventionFeedback = null;
  try {
    const res = await teacherService.createIntervention({
      institution_id: selectedInstitutionId,
      section_id: selectedSectionId,
      subject_id: selectedSubjectId,
      ...payload,
    });
    if (epoch !== teacherDashboardState.epoch) return false;
    teacherDashboardState.interventionFeedback = {
      kind: 'good',
      text: `Assigned ${res.created_count} intervention(s)${res.skipped_duplicates ? ` (${res.skipped_duplicates} duplicate skipped)` : ''}.`,
    };
    const iv = await teacherService.listCohortInterventions(
      selectedSectionId,
      selectedInstitutionId,
      selectedSubjectId
    );
    if (epoch === teacherDashboardState.epoch) {
      teacherDashboardState.interventionsData = iv;
    }
    return true;
  } catch (err: any) {
    if (epoch === teacherDashboardState.epoch) {
      teacherDashboardState.interventionFeedback = {
        kind: 'bad',
        text: err?.message || 'Unable to create intervention.',
      };
    }
    return false;
  } finally {
    if (epoch === teacherDashboardState.epoch) {
      teacherDashboardState.creatingIntervention = false;
    }
  }
}

export async function cancelCohortIntervention(actionId: string): Promise<void> {
  const { selectedInstitutionId, selectedSectionId, selectedSubjectId } = teacherDashboardState;
  const epoch = teacherDashboardState.epoch;
  try {
    await teacherService.cancelIntervention(actionId);
    if (epoch !== teacherDashboardState.epoch) return;
    if (selectedInstitutionId && selectedSectionId && selectedSubjectId) {
      teacherDashboardState.interventionsData = await teacherService.listCohortInterventions(
        selectedSectionId,
        selectedInstitutionId,
        selectedSubjectId
      );
    }
  } catch (err: any) {
    if (epoch === teacherDashboardState.epoch) {
      teacherDashboardState.interventionFeedback = {
        kind: 'bad',
        text: err?.message || 'Unable to cancel intervention.',
      };
    }
  }
}

export async function loadTeacherStudentDrilldown(studentId: string): Promise<void> {
  const { selectedInstitutionId, selectedSectionId, selectedSubjectId } = teacherDashboardState;
  if (!selectedInstitutionId || !selectedSectionId || !selectedSubjectId) return;
  const epoch = teacherDashboardState.epoch;
  const sig = abortKey('drilldown');
  teacherDashboardState.selectedStudentId = studentId;
  teacherDashboardState.loadingDrilldown = true;
  teacherDashboardState.drilldown = null;
  try {
    const res = await teacherService.getStudentIntelligence(
      selectedSectionId,
      studentId,
      selectedInstitutionId,
      selectedSubjectId,
      sig
    );
    if (epoch !== teacherDashboardState.epoch) return;
    teacherDashboardState.drilldown = res;
  } catch (err: any) {
    if (err?.name === 'AbortError' || epoch !== teacherDashboardState.epoch) return;
    teacherDashboardState.error = err?.message || 'Unable to load student intelligence.';
  } finally {
    if (epoch === teacherDashboardState.epoch) {
      teacherDashboardState.loadingDrilldown = false;
    }
  }
}
