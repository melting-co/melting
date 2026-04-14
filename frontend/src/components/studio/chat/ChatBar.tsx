import { useState, useCallback, useEffect, useRef } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { useAgentSession } from '@/contexts/AgentSessionContext';
import { ChatBarCollapsed } from './ChatBarCollapsed';
import { ChatBarExpanded } from './ChatBarExpanded';
import { ChatInput } from './ChatInput';
import { ModelToggle } from './ModelToggle';
import { cn } from '@/lib/utils';

interface ChatBarProps {
  className?: string;
}

export function ChatBar({ className }: ChatBarProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [selectedModel, setSelectedModel] = useState<string>('claude-sonnet-4-6');
  const { activeTabId, tabs, sendMessage } = useAgentSession();
  const barRef = useRef<HTMLDivElement>(null);

  const activeTab = tabs.find((t) => t.id === activeTabId);
  const isRunning = activeTab?.isRunning ?? false;

  const collapse = useCallback(() => setIsExpanded(false), []);
  const expand = useCallback(() => setIsExpanded(true), []);

  // Escape key collapses
  useEffect(() => {
    if (!isExpanded) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        collapse();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isExpanded, collapse]);

  // Click outside collapses
  useEffect(() => {
    if (!isExpanded) return;
    const handlePointerDown = (e: PointerEvent) => {
      if (barRef.current && !barRef.current.contains(e.target as Node)) {
        collapse();
      }
    };
    document.addEventListener('pointerdown', handlePointerDown);
    return () => document.removeEventListener('pointerdown', handlePointerDown);
  }, [isExpanded, collapse]);

  const handleSend = useCallback(
    (content: string) => {
      if (!activeTabId) return;
      sendMessage(activeTabId, content, selectedModel);
    },
    [activeTabId, sendMessage, selectedModel]
  );

  const chatInput = (
    <div className="flex items-end gap-2">
      <div className="flex-1">
        <ChatInput
          onSend={handleSend}
          disabled={isRunning || !activeTabId}
          placeholder={activeTabId ? 'Message the agent...' : 'Open a session to chat'}
        />
      </div>
      <ModelToggle value={selectedModel} onChange={setSelectedModel} />
    </div>
  );

  return (
    <div
      ref={barRef}
      className={cn('relative', className)}
    >
      <AnimatePresence initial={false} mode="wait">
        {isExpanded ? (
          <motion.div
            key="expanded"
            initial={{ height: 60, opacity: 0.8 }}
            animate={{ height: '50vh', opacity: 1 }}
            exit={{ height: 60, opacity: 0.8 }}
            transition={{ type: 'spring', stiffness: 300, damping: 30 }}
            className="flex flex-col overflow-hidden rounded-t-xl border border-border bg-surface/90 backdrop-blur-md shadow-lg"
          >
            <ChatBarExpanded
              sessionId={activeTabId}
              onCollapse={collapse}
              chatInput={chatInput}
              className="h-full"
            />
          </motion.div>
        ) : (
          <motion.div
            key="collapsed"
            initial={{ height: '50vh', opacity: 0.8 }}
            animate={{ height: 60, opacity: 1 }}
            exit={{ height: '50vh', opacity: 0.8 }}
            transition={{ type: 'spring', stiffness: 300, damping: 30 }}
            className="overflow-hidden rounded-t-xl border border-border bg-surface/90 backdrop-blur-md shadow-lg"
          >
            <ChatBarCollapsed
              onExpand={expand}
              chatInput={chatInput}
              className="h-full"
            />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
