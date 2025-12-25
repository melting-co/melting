import { useState, useEffect, useRef } from 'react';
import { User, Bot, ChevronDown, ChevronRight } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Message, ToolCall } from '@/types/agent';

interface ChatMessageProps {
  message: Message;
  animate?: boolean;
}

export function ChatMessage({ message, animate = false }: ChatMessageProps) {
  const isUser = message.role === 'user';
  const hasContent = message.content && message.content.trim().length > 0;
  const hasToolCalls = message.tool_calls && message.tool_calls.length > 0;

  // Tool-only message (no avatar, just tool calls)
  if (!hasContent && hasToolCalls) {
    return (
      <div className="flex gap-3">
        {/* Spacer to align with other messages */}
        <div className="w-8 flex-shrink-0" />
        <div className="flex flex-col gap-1 max-w-[80%]">
          {message.tool_calls!.map((toolCall) => (
            <ToolCallDisplay key={toolCall.id} toolCall={toolCall} />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div
      className={cn(
        'flex gap-3',
        isUser ? 'flex-row-reverse' : 'flex-row'
      )}
    >
      {/* Avatar */}
      <div
        className={cn(
          'h-8 w-8 rounded-full flex items-center justify-center flex-shrink-0',
          isUser ? 'bg-accent' : 'bg-elevated'
        )}
      >
        {isUser ? (
          <User className="h-4 w-4 text-white" />
        ) : (
          <Bot className="h-4 w-4 text-primary" />
        )}
      </div>

      {/* Content */}
      <div
        className={cn(
          'flex flex-col gap-2 max-w-[80%]',
          isUser ? 'items-end' : 'items-start'
        )}
      >
        {hasContent && (
          <div
            className={cn(
              'rounded-lg px-3 py-2 text-sm',
              isUser
                ? 'bg-accent text-white'
                : 'bg-elevated text-primary'
            )}
          >
            <MessageContent content={message.content} isUser={isUser} animate={animate} />
          </div>
        )}

        {/* Tool Calls (for messages that have both content and tools) */}
        {hasToolCalls && (
          <div className="w-full space-y-1">
            {message.tool_calls!.map((toolCall) => (
              <ToolCallDisplay key={toolCall.id} toolCall={toolCall} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

interface MessageContentProps {
  content: string;
  isUser: boolean;
  animate?: boolean;
}

function MessageContent({ content, isUser, animate = false }: MessageContentProps) {
  if (isUser) {
    return <span className="whitespace-pre-wrap">{content}</span>;
  }

  // Use typewriter effect for animated assistant messages
  if (animate) {
    return <TypewriterText content={content} speed={10} />;
  }

  // Simple markdown-like rendering for assistant messages
  // Split by code blocks and render accordingly
  const parts = content.split(/(```[\s\S]*?```)/g);

  return (
    <div className="space-y-2">
      {parts.map((part, index) => {
        if (part.startsWith('```') && part.endsWith('```')) {
          const codeContent = part.slice(3, -3);
          const firstNewline = codeContent.indexOf('\n');
          const code = firstNewline > -1 ? codeContent.slice(firstNewline + 1) : codeContent;

          return (
            <pre
              key={index}
              className="bg-background rounded p-2 text-xs overflow-x-auto"
            >
              <code>{code}</code>
            </pre>
          );
        }

        // Render regular text with basic formatting
        return (
          <span key={index} className="whitespace-pre-wrap">
            {renderTextWithFormatting(part)}
          </span>
        );
      })}
    </div>
  );
}

interface TypewriterTextProps {
  content: string;
  speed?: number; // ms per character
}

function TypewriterText({ content, speed = 10 }: TypewriterTextProps) {
  const [displayedLength, setDisplayedLength] = useState(0);
  const [isAnimating, setIsAnimating] = useState(true);
  const contentRef = useRef(content);

  // Track if this is new content we should animate
  useEffect(() => {
    if (content !== contentRef.current) {
      // Content changed - if it grew, continue animating from where we were
      // If it's completely new (reset), start from 0
      if (!content.startsWith(contentRef.current)) {
        setDisplayedLength(0);
      }
      contentRef.current = content;
      setIsAnimating(true);
    }
  }, [content]);

  useEffect(() => {
    if (isAnimating && displayedLength < content.length) {
      const timer = setTimeout(() => {
        // Reveal multiple characters at once for faster feel
        const charsToAdd = Math.min(3, content.length - displayedLength);
        setDisplayedLength((prev) => prev + charsToAdd);
      }, speed);
      return () => clearTimeout(timer);
    } else if (displayedLength >= content.length) {
      setIsAnimating(false);
    }
  }, [content, displayedLength, speed, isAnimating]);

  const displayedContent = content.slice(0, displayedLength);

  // Simple rendering for typewriter (no markdown during animation)
  return (
    <span className="whitespace-pre-wrap">
      {displayedContent}
      {isAnimating && displayedLength < content.length && (
        <span className="animate-pulse">▊</span>
      )}
    </span>
  );
}

function renderTextWithFormatting(text: string): React.ReactNode {
  // Handle bold (**text**)
  const boldParts = text.split(/(\*\*[^*]+\*\*)/g);

  return boldParts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={index} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return part;
  });
}

interface ToolCallDisplayProps {
  toolCall: ToolCall;
}

function ToolCallDisplay({ toolCall }: ToolCallDisplayProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  // Melting theme: 🧊 (loading) → 💧 (success) → ❄️ (frozen/error)
  const isLoading = toolCall.status === 'pending' || toolCall.status === 'executing';
  const isSuccess = toolCall.status === 'complete';
  const isError = toolCall.status === 'error';

  const statusEmoji = isLoading ? '🧊' : isSuccess ? '💧' : '❄️';
  const statusText = isLoading ? 'Melting...' : isSuccess ? '' : 'Frozen';

  // Get result summary for header (e.g., "Found 10 contacts")
  const resultSummary = getResultSummary(toolCall.result);

  return (
    <div className="border border-border rounded-lg bg-surface/50 text-xs overflow-hidden">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center gap-2 px-3 py-2 hover:bg-elevated/50 transition-colors cursor-pointer"
      >
        {/* Status emoji with spin animation when loading */}
        <span className={cn("text-sm", isLoading && "animate-spin")}>
          {statusEmoji}
        </span>

        {/* Tool name */}
        <span className="text-primary font-medium">{formatToolName(toolCall.name)}</span>

        {/* Result summary when complete (instead of args) */}
        {resultSummary && (
          <span className="text-muted truncate max-w-[250px]">
            {resultSummary}
          </span>
        )}

        {/* Spacer */}
        <span className="flex-1" />

        {/* Status text */}
        <span className={cn(
          "text-xs",
          isLoading && "text-blue-400",
          isSuccess && "text-emerald-400",
          isError && "text-red-400"
        )}>
          {statusText}
        </span>

        {/* Expand indicator (only show when has result) */}
        {toolCall.result !== undefined && (
          isExpanded ? (
            <ChevronDown className="h-3 w-3 text-muted" />
          ) : (
            <ChevronRight className="h-3 w-3 text-muted" />
          )
        )}
      </button>

      {/* Expanded content - show results only */}
      {isExpanded && toolCall.result !== undefined && (
        <div className="border-t border-border px-3 py-2">
          <pre className="bg-background rounded p-2 overflow-x-auto max-h-60 text-xs">
            <code className="text-secondary whitespace-pre-wrap break-words">
              {formatToolResult(toolCall.result)}
            </code>
          </pre>
        </div>
      )}
    </div>
  );
}

function getResultSummary(result: unknown): string {
  if (result === undefined || result === null) return '';

  try {
    const data = typeof result === 'string' ? JSON.parse(result) : result;

    // Handle common result patterns
    if (data.message) {
      return data.message;
    }
    if (data.contacts && Array.isArray(data.contacts)) {
      return `Found ${data.contacts.length} contacts`;
    }
    if (data.jobs && Array.isArray(data.jobs)) {
      return `Found ${data.jobs.length} jobs`;
    }
    if (data.count !== undefined) {
      return `Found ${data.count} results`;
    }
    if (data.status === 'success') {
      return 'Success';
    }
    if (data.status === 'failed') {
      return data.error || 'Failed';
    }
    return '';
  } catch {
    return '';
  }
}

function formatToolResult(result: unknown): string {
  if (typeof result === 'string') {
    // Try to parse as JSON for pretty printing
    try {
      const parsed = JSON.parse(result);
      return JSON.stringify(parsed, null, 2);
    } catch {
      return result;
    }
  }
  return JSON.stringify(result, null, 2);
}

function formatToolName(name: string): string {
  return name
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}
