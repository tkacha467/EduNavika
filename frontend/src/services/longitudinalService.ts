// Typed API Service for EduNavika Five-Round Longitudinal Assessment Engine (Phase E.4)

import { request } from './api';

export interface RoundSummaryResponse {
  round_record_id: string;
  round_number: number;
  round_type: string;
  lifecycle_state: string;
  observation_validity: string;
  outcome_available: boolean;
  eligibility_reason_code: string | null;
  scheduled_delay_hours: number | null;
  actual_delay_hours: number | null;
  available_at: string | null;
  expires_at: string | null;
  started_at: string | null;
  submitted_at: string | null;
  expected_item_count: number;
  observed_item_count: number;
  correct_count: number;
  normalized_score: number | null;
  intervening_practice_count: number;
  intervening_revision_count: number;
  r4_retrieval_occurred: boolean | null;
}

export interface CycleResponse {
  cycle_id: string;
  student_id: string;
  topic_id: string;
  protocol_id: string;
  lifecycle_state: string;
  current_round: number;
  started_at: string | null;
  r3_prediction_cutoff_at: string | null;
  completed_at: string | null;
  withdrawn_at: string | null;
  research_eligible: boolean | null;
  research_eligibility_reason: string | null;
  rounds: RoundSummaryResponse[];
}

export interface CycleListResponse {
  student_id: string;
  server_utc: string;
  cycles: CycleResponse[];
}

export interface CycleReadinessResponse {
  cycle_id: string;
  lifecycle_state: string;
  current_round: number;
  server_utc: string;
  available_rounds: number[];
  next_round_number: number | null;
  next_available_at: string | null;
  rounds: RoundSummaryResponse[];
}

export interface LongitudinalTopicReadinessItem {
  topic_id: string;
  topic_title: string;
  chapter_title: string;
  subject_name: string;
  grade_number: number;
  eligible_question_count: number;
  unseen_question_count: number;
  required_strict_items: number;
  strict_research_eligible: boolean;
  strict_research_reason: string;
  learning_practice_eligible: boolean;
  active_cycle_id: string | null;
}

export interface LongitudinalTopicsResponse {
  student_id: string;
  protocol_version: string;
  topics: LongitudinalTopicReadinessItem[];
}

export interface LearnerSafeItemContent {
  question_id: string;
  topic_id: string;
  question_text: string;
  option_a: string;
  option_b: string;
  option_c: string;
  option_d: string;
  difficulty_metadata?: string;
}

export interface LearnerSafeItemResponse {
  assignment_id: string;
  question_id: string;
  item_order: number;
  prior_exposure_count: number;
  selected_option: string | null;
  is_locked: boolean;
  content: LearnerSafeItemContent;
}

export interface RoundStartResponse {
  cycle_id: string;
  round_record_id: string;
  round_number: number;
  round_type: string;
  lifecycle_state: string;
  started_at: string | null;
  expires_at: string | null;
  items: LearnerSafeItemResponse[];
}

export interface RoundSaveResponse {
  round_record_id: string;
  question_id: string;
  selected_option: string;
  answered_at: string | null;
  is_locked: boolean;
}

export interface ScheduleItemResponse {
  cycle_id: string;
  topic_id: string;
  round_number: number;
  round_type: string;
  lifecycle_state: string;
  available_at: string | null;
  expires_at: string | null;
  scheduled_delay_hours: number | null;
}

export interface StudentScheduleResponse {
  student_id: string;
  server_utc: string;
  upcoming_rounds: ScheduleItemResponse[];
}

export type SelectionMode = 'STRICT_RESEARCH' | 'LEARNING_PRACTICE';

export const longitudinalService = {
  async listCycles(): Promise<CycleListResponse> {
    return request<CycleListResponse>('/longitudinal/cycles');
  },

  async listEligibleTopics(): Promise<LongitudinalTopicsResponse> {
    return request<LongitudinalTopicsResponse>('/longitudinal/topics');
  },

  async createOrResumeCycle(payload: {
    topic_id: string;
    selection_mode?: SelectionMode;
    protocol_version?: string;
    resume_if_exists?: boolean;
  }): Promise<CycleResponse> {
    return request<CycleResponse>('/longitudinal/cycles', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async getCycleStatus(cycleId: string): Promise<CycleResponse> {
    return request<CycleResponse>(`/longitudinal/cycles/${encodeURIComponent(cycleId)}`);
  },

  async getCycleReadiness(cycleId: string): Promise<CycleReadinessResponse> {
    return request<CycleReadinessResponse>(`/longitudinal/cycles/${encodeURIComponent(cycleId)}/readiness`);
  },

  async startRound(cycleId: string, roundNumber: number): Promise<RoundStartResponse> {
    return request<RoundStartResponse>(
      `/longitudinal/cycles/${encodeURIComponent(cycleId)}/rounds/${roundNumber}/start`,
      { method: 'POST', body: JSON.stringify({}) }
    );
  },

  async saveResponse(
    cycleId: string,
    roundNumber: number,
    payload: { question_id: string; selected_option: string; response_time_ms?: number }
  ): Promise<RoundSaveResponse> {
    return request<RoundSaveResponse>(
      `/longitudinal/cycles/${encodeURIComponent(cycleId)}/rounds/${roundNumber}/save`,
      { method: 'POST', body: JSON.stringify(payload) }
    );
  },

  async completeGuidedPractice(
    cycleId: string,
    activePracticeDurationSeconds?: number
  ): Promise<RoundSummaryResponse> {
    return request<RoundSummaryResponse>(
      `/longitudinal/cycles/${encodeURIComponent(cycleId)}/rounds/2/complete-practice`,
      {
        method: 'POST',
        body: JSON.stringify(
          activePracticeDurationSeconds !== undefined
            ? { active_practice_duration_seconds: activePracticeDurationSeconds }
            : {}
        ),
      }
    );
  },

  async submitRound(
    cycleId: string,
    roundNumber: number,
    payload: {
      responses: Array<{ question_id: string; selected_option: string; response_time_ms?: number }>;
      idempotency_key: string;
    }
  ): Promise<RoundSummaryResponse> {
    return request<RoundSummaryResponse>(
      `/longitudinal/cycles/${encodeURIComponent(cycleId)}/rounds/${roundNumber}/submit`,
      { method: 'POST', body: JSON.stringify(payload) }
    );
  },

  async getSchedule(): Promise<StudentScheduleResponse> {
    return request<StudentScheduleResponse>('/longitudinal/schedule');
  },

  async withdrawCycle(cycleId: string, reason?: string): Promise<CycleResponse> {
    return request<CycleResponse>(`/longitudinal/cycles/${encodeURIComponent(cycleId)}/withdraw`, {
      method: 'POST',
      body: JSON.stringify(reason ? { reason } : {}),
    });
  },
};
