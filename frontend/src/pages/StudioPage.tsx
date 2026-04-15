import { useState } from 'react';
import { AgentSessionProvider } from '@/contexts/AgentSessionContext';
import { SessionSidebar } from '@/components/studio/SessionSidebar';
import { ChatPanel } from '@/components/studio/ChatPanel';

export function StudioPage() {
  return (
    <AgentSessionProvider>
      <StudioLayout />
    </AgentSessionProvider>
  );
}

function StudioLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  return (
    <div className="flex h-full overflow-hidden">
      <SessionSidebar
        collapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed((v) => !v)}
      />
      <ChatPanel />
    </div>
  );
}
