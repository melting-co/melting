import { ChevronDown } from 'lucide-react';
import { MessageList } from './MessageList';
import { cn } from '@/lib/utils';
import type { ReactNode } from 'react';

interface ChatBarExpandedProps {
  sessionId: string | null;
  onCollapse: () => void;
  chatInput: ReactNode;
  className?: string;
}

export function ChatBarExpanded({ sessionId, onCollapse, chatInput, className }: ChatBarExpandedProps) {
  return (
    <div className={cn('flex flex-col', className)}>
      <div className="flex items-center justify-center border-b border-border py-1">
        <button
          type="button"
          onClick={onCollapse}
          className="flex h-6 w-6 items-center justify-center rounded text-muted-foreground hover:text-foreground hover:bg-elevated transition-colors"
          aria-label="Collapse chat"
        >
          <ChevronDown className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 overflow-hidden">
        {sessionId ? (
          <MessageList sessionId={sessionId} className="h-full" />
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
            No active session
          </div>
        )}
      </div>

      <div className="border-t border-border px-3 py-2">
        {chatInput}
      </div>
    </div>
  );
}
