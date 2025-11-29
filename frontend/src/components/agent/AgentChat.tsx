import { useEffect, useState, useRef } from 'react';
import { Bot, Plus, RotateCcw, History, X } from 'lucide-react';
import { Card, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { MessageList } from './MessageList';
import { ChatInput } from './ChatInput';
import { ApprovalPanel } from './ApprovalPanel';
import { QuickActions } from './QuickActions';
import { ConversationList } from './ConversationList';
import { useAgentChat } from '@/hooks/useAgentChat';
import { useConversations } from '@/hooks/useConversations';

interface AgentChatProps {
  companyId: string;
  companyName: string;
  onError?: (error: string) => void;
  onQuickAction?: (action: string) => void;
  onDataChanged?: (dataType: 'jobs' | 'contacts' | 'messages') => void;
}

export function AgentChat({
  companyId,
  companyName,
  onError,
  onQuickAction,
  onDataChanged,
}: AgentChatProps) {
  const [showHistory, setShowHistory] = useState(false);
  const historyRef = useRef<HTMLDivElement>(null);

  const {
    messages,
    isStreaming,
    conversationId,
    approvalRequest,
    sendMessage,
    createConversation,
    loadConversation,
    respondToApproval,
    clearMessages,
  } = useAgentChat({
    companyId,
    onError,
    onDataChanged,
  });

  const {
    conversations,
    isLoading: isLoadingConversations,
    fetchConversations,
    updateTitle,
    deleteConversation,
  } = useConversations({ companyId });

  // Create a new conversation when the component mounts or companyId changes
  useEffect(() => {
    createConversation();

    return () => {
      clearMessages();
    };
  }, [companyId]);

  const handleSendMessage = (prompt: string) => {
    sendMessage(prompt);
    onQuickAction?.(prompt);
  };

  const handleNewConversation = () => {
    clearMessages();
    createConversation(true); // force_new = true
    setShowHistory(false);
  };

  const handleSelectConversation = async (selectedId: string) => {
    if (selectedId === conversationId) {
      setShowHistory(false);
      return;
    }
    await loadConversation(selectedId);
    setShowHistory(false);
  };

  const handleDeleteConversation = async (id: string) => {
    const success = await deleteConversation(id);
    if (success && id === conversationId) {
      // If we deleted the current conversation, create a new one
      handleNewConversation();
    }
  };

  const toggleHistory = () => {
    if (!showHistory) {
      fetchConversations();
    }
    setShowHistory(!showHistory);
  };

  // Close history when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (historyRef.current && !historyRef.current.contains(event.target as Node)) {
        setShowHistory(false);
      }
    };

    if (showHistory) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [showHistory]);

  return (
    <Card className="h-full flex flex-col overflow-hidden">
      {/* Header */}
      <CardHeader className="flex-shrink-0 flex flex-row items-center justify-between py-3 px-4 border-b border-border">
        <CardTitle className="flex items-center gap-2 text-base">
          <Bot className="h-4 w-4 text-accent" />
          Company Expert
        </CardTitle>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={toggleHistory}
            disabled={isStreaming}
            className="h-8 w-8 p-0"
            title="Conversation history"
          >
            <History className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleNewConversation}
            disabled={isStreaming}
            className="h-8 w-8 p-0"
            title="Clear and start fresh"
          >
            <RotateCcw className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleNewConversation}
            disabled={isStreaming}
            className="h-8 w-8 p-0"
            title="New conversation"
          >
            <Plus className="h-4 w-4" />
          </Button>
        </div>
      </CardHeader>

      {/* Conversation History Panel */}
      {showHistory && (
        <div
          ref={historyRef}
          className="flex-shrink-0 border-b border-border bg-surface max-h-64 overflow-y-auto"
        >
          <div className="flex items-center justify-between px-4 py-2 border-b border-border">
            <span className="text-sm font-medium text-primary">History</span>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowHistory(false)}
              className="h-6 w-6 p-0"
            >
              <X className="h-3.5 w-3.5" />
            </Button>
          </div>
          <ConversationList
            conversations={conversations}
            currentConversationId={conversationId}
            isLoading={isLoadingConversations}
            onSelect={handleSelectConversation}
            onUpdateTitle={updateTitle}
            onDelete={handleDeleteConversation}
            onFetch={fetchConversations}
          />
        </div>
      )}

      {/* Messages Area */}
      <div className="flex-1 overflow-hidden flex flex-col">
        {messages.length === 0 && !isStreaming ? (
          <WelcomeScreen
            companyName={companyName}
            onAction={handleSendMessage}
            disabled={isStreaming}
          />
        ) : (
          <MessageList messages={messages} isStreaming={isStreaming} />
        )}
      </div>

      {/* Approval Panel */}
      {approvalRequest && (
        <div className="flex-shrink-0 p-4 border-t border-border">
          <ApprovalPanel
            request={approvalRequest}
            onApprove={() => respondToApproval(true)}
            onReject={() => respondToApproval(false)}
            isLoading={isStreaming}
          />
        </div>
      )}

      {/* Input Area */}
      <ChatInput
        onSend={handleSendMessage}
        disabled={isStreaming || !!approvalRequest}
        placeholder={`Ask about ${companyName}...`}
      />
    </Card>
  );
}

interface WelcomeScreenProps {
  companyName: string;
  onAction: (prompt: string) => void;
  disabled: boolean;
}

function WelcomeScreen({ companyName, onAction, disabled }: WelcomeScreenProps) {
  return (
    <div className="flex-1 flex flex-col items-center justify-center p-6 text-center">
      <div className="h-12 w-12 rounded-full bg-accent/20 flex items-center justify-center mb-4">
        <Bot className="h-6 w-6 text-accent" />
      </div>
      <h3 className="text-lg font-medium text-primary mb-2">
        Company Expert
      </h3>
      <p className="text-sm text-secondary mb-6 max-w-[280px]">
        I can help you research {companyName}, find jobs, and identify contacts to reach out to.
      </p>
      <QuickActions onAction={onAction} disabled={disabled} />
    </div>
  );
}
