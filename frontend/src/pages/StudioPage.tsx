import { AgentSessionProvider } from '@/contexts/AgentSessionContext';
import { TabBar } from '@/components/studio/TabBar';
import { ChatPanel } from '@/components/studio/ChatPanel';

export function StudioPage() {
  return (
    <AgentSessionProvider>
      <div className="flex h-[calc(100vh-57px)] flex-col overflow-hidden">
        <TabBar />
        <ChatPanel />
      </div>
    </AgentSessionProvider>
  );
}
