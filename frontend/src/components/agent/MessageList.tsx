import { useEffect, useRef } from 'react';
import { ChatMessage } from './ChatMessage';
import type { Message } from '@/types/agent';

interface MessageListProps {
  messages: Message[];
  isStreaming: boolean;
}

export function MessageList({ messages, isStreaming }: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (bottomRef.current) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, isStreaming]);

  if (messages.length === 0) {
    return null;
  }

  return (
    <div
      ref={containerRef}
      className="flex-1 overflow-y-auto px-4 py-4 space-y-4"
    >
      {messages.map((message, index) => {
        // Animate the last assistant message (TypewriterText handles animation state internally)
        const isLastMessage = index === messages.length - 1;
        const shouldAnimate = isLastMessage && message.role === 'assistant';

        return (
          <ChatMessage
            key={index}
            message={message}
            animate={shouldAnimate}
          />
        );
      })}

      {/* Streaming indicator */}
      {isStreaming && messages[messages.length - 1]?.role !== 'assistant' && (
        <div className="flex gap-3">
          <div className="h-8 w-8 rounded-full bg-elevated flex items-center justify-center">
            <div className="flex gap-1">
              <span className="w-1.5 h-1.5 bg-secondary rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <span className="w-1.5 h-1.5 bg-secondary rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <span className="w-1.5 h-1.5 bg-secondary rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
