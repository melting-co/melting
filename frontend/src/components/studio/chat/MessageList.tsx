import { useEffect, useRef } from 'react';
import { useAgentSession } from '@/contexts/AgentSessionContext';
import { UserMessage } from './UserMessage';
import { AssistantMessage } from './AssistantMessage';
import { AgentActivity } from './AgentActivity';
import { cn } from '@/lib/utils';

interface MessageListProps {
  sessionId: string;
  className?: string;
}

export function MessageList({ sessionId, className }: MessageListProps) {
  const { messages, tabs } = useAgentSession();
  const sessionMessages = messages[sessionId] ?? [];
  const bottomRef = useRef<HTMLDivElement>(null);

  const activeTab = tabs.find((t) => t.id === sessionId);
  const isRunning = activeTab?.isRunning ?? false;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [sessionMessages.length, isRunning]);

  return (
    <div className={cn('flex flex-col gap-4 overflow-y-auto px-4 py-4', className)}>
      <div className="mx-auto w-full max-w-3xl flex flex-col gap-4">
        {sessionMessages.map((msg) =>
          msg.role === 'user' ? (
            <UserMessage key={msg.id} message={msg} />
          ) : (
            <AssistantMessage key={msg.id} message={msg} />
          )
        )}
        {isRunning && <AgentActivity sessionId={sessionId} />}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
