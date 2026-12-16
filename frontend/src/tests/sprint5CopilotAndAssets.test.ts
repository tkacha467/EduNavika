import { describe, expect, it } from 'vitest';
import { isApprovedSameOriginAssetUrl } from '../services/api';
import { openCopilotWithContext, renderCopilotWidget } from '../features/student/CopilotDrawer';

describe('Sprint 5 Batch 4: Asset URL Guard & Grounded Copilot Drawer', () => {
  it('restricts protected image fetches to approved same-origin asset endpoints', () => {
    expect(isApprovedSameOriginAssetUrl('/api/v1/exams/assets/neet_2021_m4/q4.png')).toBe(true);
    expect(isApprovedSameOriginAssetUrl('https://evil.example.com/q4.png')).toBe(false);
    expect(isApprovedSameOriginAssetUrl('//evil.example.com/q4.png')).toBe(false);
    expect(isApprovedSameOriginAssetUrl('/api/v1/auth/login')).toBe(false);
    expect(isApprovedSameOriginAssetUrl(null)).toBe(false);
  });

  it('renders closed button and opens context-aware grounded Copilot drawer', () => {
    const ctx = {
      title: 'Concept Lab: Chemical Reactions',
      topicId: 'topic-1',
      suggestions: ['Explain this concept'],
    };
    const closedHtml = renderCopilotWidget(ctx);
    expect(closedHtml).toContain('Ask Learning Copilot');

    let rerendered = false;
    openCopilotWithContext(ctx, () => {
      rerendered = true;
    });
    expect(rerendered).toBe(true);
    const openHtml = renderCopilotWidget(ctx);
    expect(openHtml).toContain('Grounded Curriculum Copilot');
    expect(openHtml).toContain('DETERMINISTIC_GROUNDED');
    expect(openHtml).toContain('Explain this concept');
  });
});
