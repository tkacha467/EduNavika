import { describe, expect, it } from 'vitest';
import type { CatalogChapterItem } from '../services/chapterExamService';

describe('Sprint 6A: Student Chapter Readiness Contract', () => {
  it('supports independent Study, Practice, Assessment, and Review Required flags', () => {
    const ch: CatalogChapterItem = {
      chapter_id: 'ch-1',
      chapter_number: 1,
      title: 'Chemical Reactions and Equations',
      topic_count: 3,
      concept_count: 5,
      approved_question_count: 8,
      validated_learning_content_count: 2,
      eligible_practice_count: 8,
      formal_assessment_eligible_count: 0,
      readiness_flags: ['LEARNING_AVAILABLE', 'PRACTICE_AVAILABLE', 'REVIEW_REQUIRED'],
      primary_readiness_state: 'LEARNING_AND_PRACTICE_AVAILABLE',
      content_publication_status: 'QUESTIONS_AVAILABLE',
    };

    expect(ch.readiness_flags).toContain('LEARNING_AVAILABLE');
    expect(ch.readiness_flags).toContain('PRACTICE_AVAILABLE');
    expect(ch.readiness_flags).not.toContain('ASSESSMENT_AVAILABLE');
  });
});
