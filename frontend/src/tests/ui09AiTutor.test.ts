import { describe, expect, it, beforeEach } from 'vitest';
import {
  formatSafeTutorMarkdown,
  openCopilotWithContext,
  renderCopilotWidget,
  resetCopilotCache,
} from '../features/student/CopilotDrawer';
import {
  isAiTutorExamBlocked,
  renderAiTutorPanelHtml,
} from '../features/student/StudentViews';
import { examWorkspaceState } from '../features/student/ExamWorkspace';

describe('UI-09 Student-Friendly AI Tutor & Grounded Copilot', () => {
  beforeEach(() => {
    resetCopilotCache();
    examWorkspaceState.phase = 'DASHBOARD';
    examWorkspaceState.activeSession = null;
  });

  it('renders simple student-friendly AI Tutor empty state without unsupported voice or retired Std 10 prompts', () => {
    const html = renderAiTutorPanelHtml();
    expect(html).toContain('What would you like to understand today?');
    expect(html).toContain('Explore Class 11–12 Science questions');
    expect(html).toContain('dimensional analysis');
    expect(html).toContain('id="aiInput"');
    expect(html).toContain('id="btnSendAiTutor"');
    expect(html).not.toContain('btnVoiceInput');
    expect(html).not.toContain('balance chemical equations');
    expect(html).not.toContain('5a321a44-bc06-4db4-a50f-5e53f913b612');
  });

  it('blocks AI Tutor composer during an active timed CBT examination', () => {
    examWorkspaceState.phase = 'ACTIVE_CBT';
    examWorkspaceState.activeSession = {
      session_id: 'sess-active',
      exam_code: 'JEE_MAIN',
      mode: 'SINGLE_CHAPTER',
      status: 'IN_PROGRESS',
      started_at: '2026-12-31T05:00:00Z',
      expires_at: '2026-12-31T05:20:00Z',
      duration_seconds: 1200,
      time_remaining_seconds: 900,
      total_questions: 1,
      questions: [],
    };
    expect(isAiTutorExamBlocked()).toBe(true);
    const html = renderAiTutorPanelHtml();
    expect(html).toContain('Timed Test in Progress');
    expect(html).not.toContain('id="btnSendAiTutor"');
    expect(html).not.toContain('id="aiInput"');
  });

  it('escapes untrusted HTML/XSS and safely formats inline & display mathematical expressions', () => {
    const raw = 'Force is $F = ma$ and $$E = mc^2$$ <script>alert(1)</script> **Newton**';
    const safeHtml = formatSafeTutorMarkdown(raw);
    expect(safeHtml).toContain('<code class="ai-math-inline">F = ma</code>');
    expect(safeHtml).toContain('<code class="ai-math-block">E = mc^2</code>');
    expect(safeHtml).toContain('<strong>Newton</strong>');
    expect(safeHtml).toContain('&lt;script&gt;alert(1)&lt;/script&gt;');
    expect(safeHtml).not.toContain('<script>');
  });

  it('renders CopilotDrawer with multiline textarea, accessible copy action, and resets cleanly on logout', () => {
    openCopilotWithContext(
      {
        title: 'SI Base Units',
        topicId: 'top-phys-1',
        suggestions: ['Explain Ampere'],
      },
      () => {}
    );
    const html = renderCopilotWidget({
      title: 'SI Base Units',
      topicId: 'top-phys-1',
      suggestions: ['Explain Ampere'],
    });
    expect(html).toContain('<textarea id="copilotPromptInput"');
    expect(html).toContain('id="copilotDrawer"');

    resetCopilotCache();
    const closed = renderCopilotWidget({
      title: 'SI Base Units',
      topicId: 'top-phys-1',
      suggestions: ['Explain Ampere'],
    });
    expect(closed).toContain('Ask Learning Copilot');
  });
});
