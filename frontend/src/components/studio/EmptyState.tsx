import { MessageSquare } from 'lucide-react';
import { useAgentSession } from '@/contexts/AgentSessionContext';

export function EmptyState() {
  const { recentSessions, openTab, loadSession } = useAgentSession();

  const handleOpenRecent = async (session: { id: string; title: string | null }) => {
    openTab(session.id, session.title ?? 'Chat');
    await loadSession(session.id);
  };

  if (recentSessions.length === 0) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-muted-foreground">
        <MessageSquare className="h-8 w-8 opacity-40" />
        <p className="text-sm">Start a conversation below</p>
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col p-6 overflow-hidden">
      <p className="mb-3 text-xs font-medium uppercase tracking-wider text-muted-foreground">
        Recent conversations
      </p>
      <div className="space-y-0.5 overflow-y-auto min-h-0 flex-1">
        {recentSessions.map((session) => (
          <button
            key={session.id}
            type="button"
            onClick={() => handleOpenRecent(session)}
            className="flex w-full items-center justify-between rounded-md px-3 py-2 text-sm text-foreground hover:bg-elevated transition-colors"
          >
            <span className="truncate">{session.title ?? 'Untitled'}</span>
            <span className="shrink-0 ml-4 text-xs text-muted-foreground">
              {formatRelativeTime(session.updated_at)}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

function formatRelativeTime(isoString: string): string {
  const diff = Date.now() - new Date(isoString).getTime();
  const minutes = Math.floor(diff / 60000);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}
