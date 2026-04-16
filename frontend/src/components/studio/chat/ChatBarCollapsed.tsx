import { ChevronUp, Square } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAgentSession } from '@/contexts/AgentSessionContext';
import { useAgentConnection } from '@/contexts/AgentConnectionContext';
import { cn } from '@/lib/utils';
import type { ReactNode } from 'react';

interface ChatBarCollapsedProps {
  onExpand: () => void;
  chatInput: ReactNode;
  className?: string;
}

export function ChatBarCollapsed({ onExpand, chatInput, className }: ChatBarCollapsedProps) {
  const { tabs, activeTabId } = useAgentSession();
  const { cancelRun, runToSession } = useAgentConnection();

  const activeTab = tabs.find((t) => t.id === activeTabId);
  const isRunning = activeTab?.isRunning ?? false;

  // Find the run ID for the active session so we can cancel it
  const activeRunId = Object.entries(runToSession).find(
    ([, sessionId]) => sessionId === activeTabId
  )?.[0];

  const handleStop = () => {
    if (activeRunId) {
      cancelRun(activeRunId);
    }
  };

  return (
    <div className={cn('flex items-center gap-2 px-3 py-2', className)}>
      <button
        type="button"
        onClick={onExpand}
        className="flex h-6 w-6 shrink-0 items-center justify-center rounded text-muted-foreground hover:text-foreground hover:bg-elevated transition-colors"
        aria-label="Expand chat"
      >
        <ChevronUp className="h-4 w-4" />
      </button>

      <div className="flex flex-1 flex-col gap-0.5 min-w-0">
        {isRunning && (
          <p className="truncate text-xs text-accent animate-pulse">
            Agent is working...
          </p>
        )}
        {chatInput}
      </div>

      {isRunning && (
        <Button
          type="button"
          size="icon"
          variant="ghost"
          onClick={handleStop}
          className="h-8 w-8 shrink-0 text-muted-foreground hover:text-foreground"
          aria-label="Stop agent"
        >
          <Square className="h-4 w-4" />
        </Button>
      )}
    </div>
  );
}
