import { X, Plus, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useAgentSession } from '@/contexts/AgentSessionContext';
import { cn } from '@/lib/utils';

export function TabBar() {
  const { tabs, activeTabId, switchTab, closeTab, createSession } = useAgentSession();

  const handleNewChat = async () => {
    await createSession();
  };

  return (
    <div className="flex items-center gap-1 border-b border-border bg-background px-2 py-1 overflow-x-auto">
      {tabs.map((tab) => (
        <div
          key={tab.id}
          className={cn(
            'group flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm transition-colors cursor-pointer min-w-0 max-w-[200px]',
            tab.id === activeTabId
              ? 'bg-surface text-foreground shadow-sm'
              : 'text-muted-foreground hover:text-foreground hover:bg-elevated/50'
          )}
          onClick={() => switchTab(tab.id)}
          role="tab"
          aria-selected={tab.id === activeTabId}
        >
          {tab.isRunning && (
            <Loader2 className="h-3 w-3 shrink-0 animate-spin text-accent" />
          )}
          <span className="truncate text-xs font-medium">{tab.title}</span>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              closeTab(tab.id);
            }}
            className="ml-auto shrink-0 rounded p-0.5 opacity-0 group-hover:opacity-100 hover:bg-elevated transition-opacity"
            aria-label={`Close ${tab.title}`}
          >
            <X className="h-3 w-3" />
          </button>
        </div>
      ))}

      <Button
        type="button"
        variant="ghost"
        size="sm"
        onClick={handleNewChat}
        className="h-7 shrink-0 gap-1 px-2 text-xs text-muted-foreground"
        aria-label="New chat"
      >
        <Plus className="h-3 w-3" />
        New
      </Button>
    </div>
  );
}
