/**
 * ChatPanel — Full-page chat conversation view.
 *
 * Shows EmptyState when no session is active or no messages exist.
 * Otherwise shows scrollable message list with streaming text and
 * a fixed input bar at the bottom.
 *
 * When the user types without an active session, auto-creates one.
 */

import { useState, useCallback } from 'react';
import { useAgentSession } from '@/contexts/AgentSessionContext';
import { useToast } from '@/contexts/ToastContext';
import { EmptyState } from './EmptyState';
import { MessageList } from './chat/MessageList';
import { ChatInput } from './chat/ChatInput';
import { ModelToggle } from './chat/ModelToggle';
import { Loader2, Square } from 'lucide-react';
import { Button } from '@/components/ui/button';

export function ChatPanel() {
  const { activeTabId, tabs, messages, sendMessage, createSession, stopSession } = useAgentSession();
  const { toast } = useToast();
  const [selectedModel, setSelectedModel] = useState('claude-sonnet-4-6');

  const activeTab = tabs.find((t) => t.id === activeTabId);
  const isRunning = activeTab?.isRunning ?? false;
  const sessionMessages = activeTabId ? (messages[activeTabId] ?? []) : [];
  const hasMessages = sessionMessages.length > 0;

  const handleSend = useCallback(
    async (content: string) => {
      try {
        if (activeTabId) {
          await sendMessage(activeTabId, content, hasMessages ? undefined : selectedModel);
        } else {
          const session = await createSession(selectedModel);
          await sendMessage(session.id, content, selectedModel);
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to send message';
        toast({ title: 'Message failed', description: message, variant: 'error' });
      }
    },
    [activeTabId, hasMessages, sendMessage, createSession, selectedModel, toast]
  );

  const handleStop = useCallback(() => {
    if (activeTabId) stopSession(activeTabId);
  }, [activeTabId, stopSession]);

  // No session active — show empty state
  if (!activeTabId || !hasMessages) {
    return (
      <div className="flex flex-1 flex-col overflow-hidden">
        <EmptyState />
        <InputBar
          onSend={handleSend}
          disabled={isRunning}
          isRunning={isRunning}
          onStop={handleStop}
          selectedModel={selectedModel}
          onModelChange={setSelectedModel}
          modelLocked={false}
        />
      </div>
    );
  }

  // Active session with messages — show conversation
  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      <MessageList sessionId={activeTabId} className="flex-1" />
      <InputBar
        onSend={handleSend}
        disabled={isRunning}
        isRunning={isRunning}
        onStop={handleStop}
        selectedModel={selectedModel}
        onModelChange={setSelectedModel}
        modelLocked={hasMessages}
      />
    </div>
  );
}

// =============================================================================
// Input bar (fixed bottom)
// =============================================================================

interface InputBarProps {
  onSend: (content: string) => void;
  disabled: boolean;
  isRunning: boolean;
  onStop: () => void;
  selectedModel: string;
  onModelChange: (model: string) => void;
  modelLocked: boolean;
}

function InputBar({
  onSend,
  disabled,
  isRunning,
  onStop,
  selectedModel,
  onModelChange,
  modelLocked,
}: InputBarProps) {
  return (
    <div className="shrink-0 border-t border-border bg-surface px-4 py-3">
      {isRunning && (
        <div className="mb-2 flex items-center gap-2 text-xs text-accent">
          <Loader2 className="h-3 w-3 animate-spin" />
          <span>Agent is working...</span>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={onStop}
            className="ml-auto h-6 gap-1 px-2 text-xs text-muted-foreground hover:text-foreground"
          >
            <Square className="h-3 w-3" />
            Stop
          </Button>
        </div>
      )}
      <div className="flex items-end gap-2">
        <div className="flex-1">
          <ChatInput
            onSend={onSend}
            disabled={disabled}
          />
        </div>
        <ModelToggle value={selectedModel} onChange={onModelChange} disabled={modelLocked} />
      </div>
    </div>
  );
}
