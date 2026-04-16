import { Square } from 'lucide-react';
import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import DOMPurify from 'dompurify';
import type { ChatMessage } from '@/types';
import { getToolConfig } from '@/components/studio/toolRegistry';
import { InlineToolChip } from './InlineToolChip';
import { cn } from '@/lib/utils';

interface AssistantMessageProps {
  message: ChatMessage;
  className?: string;
}

const markdownComponents: Components = {
  table: ({ children, ...props }) => (
    <div className="table-wrapper">
      <table {...props}>{children}</table>
    </div>
  ),
};

function groupToolResults(results: NonNullable<ChatMessage['tool_results']>) {
  const counts = new Map<string, number>();
  for (const tr of results) {
    const config = tr.name ? getToolConfig(tr.name) : undefined;
    const label = config?.label ?? tr.name ?? tr.summary ?? 'Tool';
    counts.set(label, (counts.get(label) ?? 0) + 1);
  }
  return Array.from(counts.entries()).map(([label, count]) => ({ label, count }));
}

// Strip Anthropic SDK repr strings that leak when a run is interrupted
const MANAGED_AGENT_REPR_RE = /\[BetaManagedAgents\w+\(.*?\)\]/g;

function cleanContent(raw: string): string {
  return raw.replace(MANAGED_AGENT_REPR_RE, '').trim();
}

export function AssistantMessage({ message, className }: AssistantMessageProps) {
  const rawContent = message.content
    ? DOMPurify.sanitize(message.content)
    : '';
  const safeContent = cleanContent(rawContent);
  const isCancelled = message.id.startsWith('cancelled-');

  return (
    <div className={cn('flex flex-col gap-2', className)}>
      {safeContent && (
        <div className="agent-markdown text-sm text-foreground leading-relaxed">
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
            {safeContent}
          </ReactMarkdown>
        </div>
      )}
      {!isCancelled && message.tool_results && message.tool_results.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {groupToolResults(message.tool_results).map(({ label, count }) => (
            <InlineToolChip key={label} label={label} count={count} />
          ))}
        </div>
      )}
      {isCancelled && (
        <div className="flex items-center gap-1.5 text-xs text-muted-foreground mt-1">
          <Square className="h-3 w-3 fill-current" />
          <span>Stopped</span>
        </div>
      )}
    </div>
  );
}
