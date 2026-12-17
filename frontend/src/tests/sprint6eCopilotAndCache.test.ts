import { describe, expect, it, vi } from 'vitest';
import {
  intelligenceHubState,
  loadIntelligenceHub,
  loadMistakeNotebook,
  mistakeNotebookState,
} from '../features/student/MistakeNotebook';
import { chapterExamService } from '../services/chapterExamService';
import { conceptMapState } from '../features/student/ConceptPerformanceMap';
import { clearStudentViewsExamCache } from '../features/student/StudentViews';
import { openCopilotWithContext, renderCopilotWidget } from '../features/student/CopilotDrawer';

describe('Sprint 6E — Account Cache Isolation & Honest Copilot Provider States', () => {
  it('resets intelligence, mistake, concept map, and window load flags on logout/account switch', () => {
    intelligenceHubState.data = {
      student_id: 'stu-old',
      primary_action: {
        action_type: 'REVISION',
        target_title: 'Old Student Topic',
        reason: 'Old reason',
        evidence_basis: 'OLD',
        route: 'student/revision',
      },
      secondary_actions: [],
      governance_note: 'old',
    };
    mistakeNotebookState.summary.unresolved_count = 4;
    conceptMapState.summary.assessed_concepts = 3;

    clearStudentViewsExamCache();

    expect(intelligenceHubState.data).toBeNull();
    expect(mistakeNotebookState.summary.unresolved_count).toBe(0);
    expect(conceptMapState.summary.assessed_concepts).toBe(0);
  });

  it('displays MODEL_UNAVAILABLE and never claims LOCAL_GENERATIVE_GROUNDED without model output', () => {
    openCopilotWithContext(
      {
        title: 'Ohm Law Review',
        topicId: 'top-1',
        suggestions: ['Explain Ohm Law'],
      },
      () => {}
    );
    const html = renderCopilotWidget({
      title: 'Ohm Law Review',
      topicId: 'top-1',
      suggestions: ['Explain Ohm Law'],
    });
    expect(html).toContain('DETERMINISTIC_GROUNDED');
    expect(html).toContain('MODEL_UNAVAILABLE');
    expect(html).not.toContain('LOCAL_GENERATIVE_GROUNDED');
  });

  it('discards late in-flight responses from an earlier session after logout or account switch', async () => {
    clearStudentViewsExamCache();

    let resolveHub!: (v: any) => void;
    let resolveMn!: (v: any) => void;
    const hubSpy = vi.spyOn(chapterExamService, 'getRecommendedActions').mockImplementation(
      () => new Promise((res) => { resolveHub = res; })
    );
    const mnSpy = vi.spyOn(chapterExamService, 'getMistakeNotebook').mockImplementation(
      () => new Promise((res) => { resolveMn = res; })
    );

    const pHub = loadIntelligenceHub(true);
    const pMn = loadMistakeNotebook(true);

    // Account switches / logs out while requests are in flight
    clearStudentViewsExamCache();

    // Earlier student's responses arrive late
    resolveHub({
      student_id: 'stu-earlier',
      primary_action: {
        action_type: 'REVISION',
        target_title: 'Stale Earlier Student Topic',
        reason: 'Stale',
        evidence_basis: 'STALE',
        route: 'student/revision',
      },
      secondary_actions: [],
      governance_note: 'stale',
    });
    resolveMn({
      summary: { total_entries: 9, unresolved_count: 9, resolved_count: 0, repeated_count: 3, unattempted_count: 0 },
      entries: [{ question_id: 'q-stale' }],
      governance_note: 'stale',
    });

    await Promise.all([pHub, pMn]);

    expect(intelligenceHubState.data).toBeNull();
    expect(mistakeNotebookState.summary.unresolved_count).toBe(0);
    expect(mistakeNotebookState.entries).toHaveLength(0);

    hubSpy.mockRestore();
    mnSpy.mockRestore();
  });
});
