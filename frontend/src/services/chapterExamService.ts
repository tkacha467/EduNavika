// Typed API Service for EduNavika Unified Chapter & Combined-Chapter Examination Engine (Sprint 1)

import { request } from './api';

export interface CatalogChapterItem {
  chapter_id: string;
  chapter_number: number;
  title: string;
  topic_count: number;
  concept_count: number;
  approved_question_count: number;
  validated_learning_content_count: number;
  eligible_practice_count?: number;
  formal_assessment_eligible_count?: number;
  verified_pyq_count?: number;
  review_pending_content_count?: number;
  quarantined_content_count?: number;
  readiness_flags?: string[];
  primary_readiness_state?: string;
  content_publication_status: string;
}

export interface CatalogSubjectItem {
  subject_id: string;
  name: string;
  code: string;
  chapter_count: number;
  approved_question_count: number;
  chapters: CatalogChapterItem[];
}

export interface CatalogStandardItem {
  standard_id: string;
  grade_number: number;
  name: string;
  subjects: CatalogSubjectItem[];
}

export interface CurriculumCatalogResponse {
  standards: CatalogStandardItem[];
}

export interface ExamAvailabilityResponse {
  chapter_ids: string[];
  eligible_total?: number;
  unseen_available?: number;
  total_eligible_questions?: number;
  unseen_questions?: number;
  previously_attempted_questions?: number;
  insufficient_capacity_reason?: string | null;
}

export interface ExamQuestionOption {
  option_key?: string;
  option_text?: string;
  key?: string;
  text?: string;
  diagram_asset_url?: string | null;
}

export interface ExamSavedResponseState {
  selected_options: string[];
  numerical_value: number | null;
  status: string;
  time_spent_seconds: number;
}

export interface ExamPublicQuestion {
  question_id: string;
  order: number;
  question_type: 'SCQ' | 'MCQ_MULTIPLE' | 'NUMERICAL' | string;
  question_text: string;
  diagram_asset_url?: string | null;
  options: ExamQuestionOption[];
  topic_id?: string | null;
  topic_title?: string | null;
  chapter_id?: string | null;
  chapter_title?: string | null;
  subject_name?: string | null;
  saved_response: ExamSavedResponseState;
}

export interface ExamSessionResponse {
  session_id: string;
  exam_code: string;
  mode: string;
  status: 'IN_PROGRESS' | 'SUBMITTED' | 'EXPIRED' | string;
  started_at: string;
  expires_at: string;
  duration_seconds: number;
  time_remaining_seconds: number;
  total_questions: number;
  questions: ExamPublicQuestion[];
}

export interface ExamSessionSummary {
  session_id: string;
  exam_code: string;
  mode: string;
  status: string;
  total_questions: number;
  total_score: number | null;
  max_possible_score: number | null;
  started_at: string | null;
}

export interface SaveExamAnswerPayload {
  question_id: string;
  selected_options?: string[] | null;
  numerical_value?: number | null;
  status: 'ANSWERED' | 'MARKED_FOR_REVIEW' | 'ANSWERED_AND_MARKED' | 'UNANSWERED' | string;
  time_spent_seconds: number;
}

export interface SaveExamAnswerResponse {
  success: boolean;
  session_id: string;
  question_id: string;
  status: string;
  selected_options: string[];
  numerical_value: number | null;
  saved_at_utc: string;
}

export interface ChapterPerformanceItem {
  chapter_id: string | null;
  chapter_title: string;
  attempted: number;
  correct: number;
  accuracy: number | null;
  evidence_status: 'INSUFFICIENT_EVIDENCE' | 'NEEDS_PRACTICE' | 'ADEQUATE_OBSERVED_PERFORMANCE' | string;
}

export interface ConceptPerformanceItem {
  topic_id: string | null;
  concept_title: string;
  attempted: number;
  correct: number;
  accuracy: number | null;
  evidence_status: 'INSUFFICIENT_EVIDENCE' | 'NEEDS_PRACTICE' | 'ADEQUATE_OBSERVED_PERFORMANCE' | string;
}

export interface QuestionReviewItem {
  order: number;
  question_id: string;
  question_text: string;
  options: ExamQuestionOption[];
  chapter_title: string | null;
  topic_title: string | null;
  selected_options: string[];
  numerical_value: number | null;
  correct_answer: string | null;
  is_correct: boolean;
  points_awarded: number;
  solution: string | null;
  ncert_citation: string | null;
}

export interface ExamResultsResponse {
  session_id: string;
  status: string;
  exam_code: string;
  mode: string;
  submitted_at: string | null;
  total_score: number;
  max_possible_score: number;
  correct_count: number;
  incorrect_count: number;
  unattempted_count: number;
  accuracy: number | null;
  time_consumed_seconds: number;
  chapter_performance: ChapterPerformanceItem[];
  concept_performance: ConceptPerformanceItem[];
  recommendations: string[];
  question_review: QuestionReviewItem[];
  analytics_note: string;
}

export interface StartExamPayload {
  exam_code: string;
  mode: 'SINGLE_CHAPTER' | 'COMBINED_CHAPTERS' | 'FULL_SUBJECT' | string;
  chapter_ids: string[];
  question_count: number;
  duration_minutes: number;
  allow_repeat?: boolean;
}

export const chapterExamService = {
  getCurriculumCatalog(standardId?: string): Promise<CurriculumCatalogResponse> {
    const qs = standardId ? `?standard_id=${encodeURIComponent(standardId)}` : '';
    return request<CurriculumCatalogResponse>(`/curriculum/catalog${qs}`);
  },

  checkAvailability(chapterIds: string[]): Promise<ExamAvailabilityResponse> {
    const params = chapterIds.map((id) => `chapter_ids=${encodeURIComponent(id)}`).join('&');
    return request<ExamAvailabilityResponse>(`/exams/availability?${params}`);
  },

  startExam(payload: StartExamPayload): Promise<ExamSessionResponse> {
    return request<ExamSessionResponse>('/exams/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listSessions(): Promise<ExamSessionSummary[]> {
    return request<ExamSessionSummary[]>('/exams/sessions');
  },

  getSession(sessionId: string): Promise<ExamSessionResponse> {
    return request<ExamSessionResponse>(`/exams/${encodeURIComponent(sessionId)}`);
  },

  saveResponse(sessionId: string, payload: SaveExamAnswerPayload): Promise<SaveExamAnswerResponse> {
    return request<SaveExamAnswerResponse>(`/exams/${encodeURIComponent(sessionId)}/save`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  submitExam(sessionId: string): Promise<ExamResultsResponse> {
    return request<ExamResultsResponse>(`/exams/${encodeURIComponent(sessionId)}/submit`, {
      method: 'POST',
    });
  },

  getResults(sessionId: string): Promise<ExamResultsResponse> {
    return request<ExamResultsResponse>(`/exams/${encodeURIComponent(sessionId)}/results`);
  },

  getPyqPapers(examFamily?: string): Promise<PyqPapersCatalogResponse> {
    const qs = examFamily ? `?exam_family=${encodeURIComponent(examFamily)}` : '';
    return request<PyqPapersCatalogResponse>(`/exams/pyq-papers${qs}`);
  },

  getPyqCatalogue(query: PyqCatalogueQuery = {}): Promise<PyqCatalogueResponse> {
    const params: string[] = [];
    if (query.exam_code) params.push(`exam_code=${encodeURIComponent(query.exam_code)}`);
    if (query.year !== undefined && query.year !== null) params.push(`year=${encodeURIComponent(String(query.year))}`);
    if (query.exam_date) params.push(`exam_date=${encodeURIComponent(query.exam_date)}`);
    if (query.session) params.push(`session=${encodeURIComponent(query.session)}`);
    if (query.shift) params.push(`shift=${encodeURIComponent(query.shift)}`);
    if (query.paper) params.push(`paper=${encodeURIComponent(query.paper)}`);
    if (query.language) params.push(`language=${encodeURIComponent(query.language)}`);
    if (query.subject_id) params.push(`subject_id=${encodeURIComponent(query.subject_id)}`);
    if (query.chapter_id) params.push(`chapter_id=${encodeURIComponent(query.chapter_id)}`);
    if (query.topic_id) params.push(`topic_id=${encodeURIComponent(query.topic_id)}`);
    if (query.question_type) params.push(`question_type=${encodeURIComponent(query.question_type)}`);
    if (query.eligibility) params.push(`eligibility=${encodeURIComponent(query.eligibility)}`);
    if (query.page) params.push(`page=${encodeURIComponent(String(query.page))}`);
    if (query.page_size) params.push(`page_size=${encodeURIComponent(String(query.page_size))}`);
    const qs = params.length ? `?${params.join('&')}` : '';
    return request<PyqCatalogueResponse>(`/exams/pyq-catalogue${qs}`);
  },

  startPyqPaper(
    paperIdentifier: string,
    payload: { simulation: boolean; question_count?: number; duration_minutes: number }
  ): Promise<ExamSessionResponse> {
    return request<ExamSessionResponse>(`/exams/pyq-papers/${encodeURIComponent(paperIdentifier)}/start`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getPyqConceptStats(examCode?: string): Promise<PyqConceptStatsResponse> {
    const qs = examCode ? `?exam_code=${encodeURIComponent(examCode)}` : '';
    return request<PyqConceptStatsResponse>(`/exams/pyq-concept-stats${qs}`);
  },

  getConceptPerformanceMap(): Promise<ConceptPerformanceMapResponse> {
    return request<ConceptPerformanceMapResponse>('/exams/concept-performance-map');
  },

  getConceptLab(topicId: string): Promise<ConceptLabResponse> {
    return request<ConceptLabResponse>(`/exams/concept-lab/${encodeURIComponent(topicId)}`);
  },

  getMistakeNotebook(params?: {
    subject?: string;
    chapter?: string;
    resolved?: boolean;
  }): Promise<MistakeNotebookResponse> {
    const q: string[] = [];
    if (params?.subject) q.push(`subject=${encodeURIComponent(params.subject)}`);
    if (params?.chapter) q.push(`chapter=${encodeURIComponent(params.chapter)}`);
    if (params?.resolved !== undefined) q.push(`resolved=${String(params.resolved)}`);
    return request<MistakeNotebookResponse>(`/exams/mistake-notebook${q.length ? `?${q.join('&')}` : ''}`);
  },

  getRecommendedActions(): Promise<RecommendedActionsResponse> {
    return request<RecommendedActionsResponse>('/exams/navigator');
  },
};

export interface PyqPaperRecord {
  record_id: string;
  paper_identifier: string;
  year: number;
  exam_family: 'NEET_UG' | 'JEE_MAIN' | 'JEE_ADVANCED' | string;
  examination_authority: string;
  session: string;
  shift: string;
  paper_number: number;
  paper_code: string;
  language: string;
  expected_question_count: number | null;
  official_answer_key_version: string | null;
  official_answer_key_verified: boolean;
  marking_scheme: { rule?: string };
  source_url: string;
  availability_status:
    | 'COMPLETE_VERIFIED'
    | 'PARTIALLY_VERIFIED'
    | 'LOCAL_PDF_ONLY'
    | 'MISSING_FROM_LOCAL_CORPUS'
    | string;
  verified_question_count: number;
  review_pending_count: number;
  simulation_eligible: boolean;
}

export interface PyqPapersCatalogResponse {
  summary: {
    total_granular_records: number;
    complete_verified_count: number;
    local_pdf_only_count: number;
    missing_count: number;
  };
  papers: PyqPaperRecord[];
}

export interface PyqCatalogueQuery {
  exam_code?: string;
  year?: number | null;
  exam_date?: string;
  session?: string;
  shift?: string;
  paper?: string;
  language?: string;
  subject_id?: string;
  chapter_id?: string;
  topic_id?: string;
  question_type?: string;
  eligibility?: string;
  page?: number;
  page_size?: number;
}

export interface PyqCataloguePaperItem {
  entry_kind: 'PAPER_SLOT';
  canonical_paper_id: string;
  exam_code: string;
  year: number;
  exam_date: string | null;
  session: string | null;
  shift: string | null;
  paper: string | null;
  available_languages: string[];
  availability_status: string;
  extraction_status: string;
  answer_verification_status: string;
  curriculum_mapping_status: string;
  marking_policy_status: string;
  publication_rights_status: string;
  publication_eligible: boolean;
  official_source_url: string | null;
}

export interface PyqCatalogueQuestionItem {
  entry_kind: 'QUESTION';
  question_id: string;
  canonical_question_id: string;
  exam_code: string;
  year: number | null;
  exam_date: string | null;
  session: string | null;
  shift: string | null;
  paper: string | null;
  language: string;
  available_languages: string[];
  variant_count: number;
  subject_code: string | null;
  subject_id: string | null;
  chapter_id: string | null;
  topic_id: string | null;
  question_type: string;
  official_question_number: number | null;
  identity_resolved: boolean;
  availability_status: string;
  extraction_status: string;
  answer_verification_status: string;
  curriculum_mapping_status: string;
  marking_policy_id: string | null;
  marking_policy_status: string;
  publication_rights_status: string;
  publication_eligible: boolean;
  eligibility_bucket: string;
  quarantine_status: string;
  question_text?: string;
  diagram_asset_url?: string | null;
}

export interface PyqCatalogueResponse {
  summary: {
    total_paper_slots: number;
    total_unique_questions: number;
    unmapped_questions_total: number;
    unresolved_identity_questions_total: number;
    publication_eligible_count: number;
  };
  pagination: {
    page: number;
    page_size: number;
    total_items: number;
    total_pages: number;
  };
  papers: PyqCataloguePaperItem[];
  questions: PyqCatalogueQuestionItem[];
}

export interface PyqConceptStatItem {
  topic_id: string;
  topic_title: string;
  chapter_title: string;
  subject_name: string;
  standard_grade: number;
  verified_question_count: number;
  covered_paper_count: number;
  distinct_years: number[];
  observed_marks_total: number;
  normalized_questions_per_verified_paper: number;
}

export interface PyqConceptStatsResponse {
  total_verified_papers_covered: number;
  concepts: PyqConceptStatItem[];
  interpretation_note: string;
}

export interface ConceptMapItem {
  topic_id: string;
  concept_title: string;
  chapter_id: string;
  chapter_title: string;
  subject_name: string;
  grade_number: number;
  attempt_count: number;
  correct_count: number;
  observed_accuracy: number | null;
  evidence_status:
    | 'UNASSESSED'
    | 'INSUFFICIENT_EVIDENCE'
    | 'NEEDS_PRACTICE'
    | 'ADEQUATE_OBSERVED_PERFORMANCE'
    | string;
  verified_pyq_count: number;
}

export interface ConceptPerformanceMapResponse {
  summary: {
    total_concepts: number;
    assessed_concepts: number;
    unassessed_concepts: number;
  };
  concepts: ConceptMapItem[];
  recommendations: string[];
  governance_note: string;
}

export interface ConceptLabResponse {
  topic_id: string;
  topic_title: string;
  chapter_id: string | null;
  chapter_title: string;
  subject_name: string;
  learning_objective: string | null;
  formulas: string[];
  content_status: 'APPROVED_CONTENT_AVAILABLE' | 'CONTENT_PENDING_REVIEW' | string;
  approved_explanations: Array<{
    content_id: string;
    title: string;
    content_text: string;
    source_document: string | null;
    source_page: number | null;
  }>;
  verified_pyq_count: number;
  verified_pyqs_preview: Array<{ question_id: string; question_text: string }>;
  eligible_practice_count: number;
  observed_performance: {
    attempt_count: number;
    correct_count: number;
    observed_accuracy: number | null;
    evidence_status: string;
  };
  recommended_next_action: string;
}

export interface MistakeEntry {
  session_id: string;
  exam_code: string;
  question_id: string;
  question_text: string;
  question_type: string;
  subject_name: string;
  chapter_id: string | null;
  chapter_title: string;
  topic_id: string | null;
  topic_title: string;
  submitted_response: string;
  correct_answer: string | null;
  solution: string | null;
  time_spent_seconds: number;
  mistake_count: number;
  incorrect_count: number;
  classification: 'OBSERVED_INCORRECT' | 'REPEATED_INCORRECT' | 'UNATTEMPTED' | string;
  resolved: boolean;
  resolution_evidence: string;
  submitted_at: string | null;
}

export interface MistakeNotebookResponse {
  summary: {
    total_entries: number;
    unresolved_count: number;
    resolved_count: number;
    repeated_count: number;
    unattempted_count: number;
  };
  entries: MistakeEntry[];
  governance_note: string;
}

export interface RecommendedActionItem {
  action_type: string;
  topic_id?: string | null;
  chapter_id?: string | null;
  target_title: string;
  reason: string;
  evidence_basis: string;
  evidence_sufficiency?: string;
  supporting_evidence?: Record<string, unknown>;
  completion_criteria?: string;
  content_availability?: { primary_readiness_state?: string; [key: string]: unknown };
  route: string;
}

export interface TeacherAssignedActivityItem {
  id: string;
  source: string;
  intervention_kind: string;
  status: string;
  topic_id: string;
  topic_title?: string | null;
  chapter_id?: string | null;
  chapter_title?: string | null;
  subject_id?: string | null;
  institution_id?: string | null;
  section_id?: string | null;
  assignment_scope?: string;
  reason: string;
  due_at?: string | null;
  created_at?: string | null;
  route: string;
}

export interface RecommendedActionsResponse {
  student_id?: string;
  policy_version?: string;
  primary_action: RecommendedActionItem;
  alternative_action?: RecommendedActionItem | null;
  secondary_actions: RecommendedActionItem[];
  teacher_assigned_activities?: TeacherAssignedActivityItem[];
  recommended_actions?: RecommendedActionItem[];
  governance_note: string;
}
