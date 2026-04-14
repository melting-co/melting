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

export function AssistantMessage({ message, className }: AssistantMessageProps) {
  const safeContent = message.content
    ? DOMPurify.sanitize(message.content)
    : '';

  return (
    <div className={cn('flex flex-col gap-2', className)}>
      {safeContent && (
        <div className="agent-markdown text-sm text-foreground leading-relaxed">
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
            {safeContent}
          </ReactMarkdown>
        </div>
      )}
      {message.tool_results && message.tool_results.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {groupToolResults(message.tool_results).map(({ label, count }) => (
            <InlineToolChip key={label} label={label} count={count} />
          ))}
        </div>
      )}
    </div>
  );
}
