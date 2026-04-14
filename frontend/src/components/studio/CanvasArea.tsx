import { useAgentSession } from '@/contexts/AgentSessionContext';
import { CardGrid } from './cards/CardGrid';
import { EmptyState } from './EmptyState';

export function CanvasArea() {
  const { activeTabId, cardIds, messages } = useAgentSession();

  if (!activeTabId) {
    return <EmptyState />;
  }

  const sessionCardIds = cardIds[activeTabId] ?? [];
  const sessionMessages = messages[activeTabId] ?? [];

  // Show empty state if no cards and no messages yet
  if (sessionCardIds.length === 0 && sessionMessages.length === 0) {
    return <EmptyState />;
  }

  return (
    <div className="flex-1 overflow-y-auto p-4">
      <CardGrid cardIds={sessionCardIds} sessionId={activeTabId} />
    </div>
  );
}
