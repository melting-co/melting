/**
 * AgentActivity — Shows real-time agent status in the message list.
 *
 * Reads from runStatusRef and streamingTextRef via rAF to avoid re-renders.
 * Shows accumulated tool calls + streaming text simultaneously:
 *   - Thinking dots when nothing has happened yet
 *   - Expandable tool rows with status icons (click to inspect)
 *   - Streaming markdown text below as it arrives (rendered via marked)
 */

import { useEffect, useRef } from 'react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import { useAgentSession, type ToolActivity } from '@/contexts/AgentSessionContext';

// Configure marked for inline rendering (no wrapping <p> for single lines)
marked.setOptions({ breaks: true, gfm: true });

interface AgentActivityProps {
  sessionId: string;
}

export function AgentActivity({ sessionId }: AgentActivityProps) {
  const { runStatusRef, streamingTextRef } = useAgentSession();
  const toolsContainerRef = useRef<HTMLDivElement>(null);
  const textContainerRef = useRef<HTMLDivElement>(null);
  const textRef = useRef<HTMLDivElement>(null);
  const thinkingRef = useRef<HTMLDivElement>(null);
  const rafRef = useRef<number | null>(null);
  const lastTextRef = useRef('');
  const lastToolHashRef = useRef('');

  useEffect(() => {
    const update = () => {
      const status = runStatusRef.current[sessionId];
      const phase = status?.phase ?? 'thinking';
      const tools = status?.tools ?? [];
      const text = streamingTextRef.current[sessionId] ?? '';

      // Update thinking indicator
      if (thinkingRef.current) {
        const showThinking = phase === 'thinking' && tools.length === 0 && !text;
        thinkingRef.current.style.display = showThinking ? '' : 'none';
      }

      // Update tool rows when tools change
      const toolHash = tools.map((t) => `${t.name}:${t.done}:${t.success}`).join('|');
      if (toolsContainerRef.current && toolHash !== lastToolHashRef.current) {
        lastToolHashRef.current = toolHash;

        if (tools.length > 0) {
          toolsContainerRef.current.style.display = '';
          toolsContainerRef.current.innerHTML = tools.map((t) => renderToolRow(t)).join('');
          // Attach click handlers for expandable rows
          toolsContainerRef.current.querySelectorAll('[data-tool-row]').forEach((row) => {
            row.addEventListener('click', () => {
              const detail = row.querySelector('[data-tool-detail]') as HTMLElement;
              const chevron = row.querySelector('[data-chevron]') as HTMLElement;
              if (detail && chevron) {
                const isOpen = detail.style.display !== 'none';
                detail.style.display = isOpen ? 'none' : '';
                chevron.style.transform = isOpen ? '' : 'rotate(90deg)';
              }
            });
          });
        } else {
          toolsContainerRef.current.style.display = 'none';
        }
      }

      // Update streaming text with markdown rendering
      if (text !== lastTextRef.current && textRef.current) {
        lastTextRef.current = text;
        const html = marked.parse(text) as string;
        textRef.current.innerHTML = DOMPurify.sanitize(html);
        if (textContainerRef.current) {
          textContainerRef.current.style.display = text ? '' : 'none';
        }
      }

      rafRef.current = requestAnimationFrame(update);
    };

    rafRef.current = requestAnimationFrame(update);
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    };
  }, [sessionId, runStatusRef, streamingTextRef]);

  return (
    <div className="flex flex-col gap-2">
      {/* Thinking dots */}
      <div ref={thinkingRef} className="flex items-center gap-2 text-xs text-muted-foreground">
        <span className="flex gap-1">
          <span className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse" style={{ animationDelay: '0ms' }} />
          <span className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse" style={{ animationDelay: '200ms' }} />
          <span className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse" style={{ animationDelay: '400ms' }} />
        </span>
        <span>Thinking...</span>
      </div>

      {/* Tool activity rows (expandable) */}
      <div ref={toolsContainerRef} className="flex flex-col gap-0.5" style={{ display: 'none' }} />

      {/* Streaming text (markdown rendered) */}
      <div ref={textContainerRef} className="agent-markdown text-sm text-foreground leading-relaxed" style={{ display: 'none' }}>
        <div ref={textRef} />
        <span className="ml-0.5 inline-block h-[1em] w-[3px] animate-pulse bg-accent align-middle rounded-sm" />
      </div>
    </div>
  );
}

const SVG_SPINNER = '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="animate-spin shrink-0"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>';
const SVG_CHECK = '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-emerald-500 shrink-0"><path d="M20 6 9 17l-5-5"/></svg>';
const SVG_X = '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-red-400 shrink-0"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>';
const SVG_CHEVRON = '<svg data-chevron xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="shrink-0 transition-transform duration-150"><path d="m9 18 6-6-6-6"/></svg>';

function renderToolRow(tool: ToolActivity): string {
  const icon = !tool.done ? SVG_SPINNER : tool.success === false ? SVG_X : SVG_CHECK;
  const opacity = tool.done ? 'opacity-70' : '';
  const hasDetail = tool.done && tool.summary;

  const summaryLine = tool.summary
    ? `<div data-tool-detail style="display:none" class="mt-1 ml-5 text-xs text-muted-foreground bg-elevated rounded px-2 py-1.5 font-mono whitespace-pre-wrap break-all max-h-32 overflow-y-auto">${escapeHtml(tool.summary)}</div>`
    : '';

  return `<div data-tool-row class="group ${hasDetail ? 'cursor-pointer' : ''} ${opacity}">
    <div class="flex items-center gap-1.5 py-0.5 text-xs text-muted-foreground hover:text-foreground transition-colors">
      ${hasDetail ? SVG_CHEVRON : '<span class="w-3"></span>'}
      ${icon}
      <span>${escapeHtml(tool.label)}</span>
      ${tool.done && tool.success === false ? '<span class="text-red-400 text-[10px] ml-1">failed</span>' : ''}
    </div>
    ${summaryLine}
  </div>`;
}

function escapeHtml(str: string): string {
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
