import { useEffect, useRef } from 'react';
import { Sparkles, RotateCcw } from 'lucide-react';
import { Card, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { ChatInput } from '@/components/agent/ChatInput';
import type { UseHuntReturn } from '@/hooks/useHunt';

interface HuntChatProps {
  companyName: string;
  huntState: UseHuntReturn;
  onDataChanged?: (dataType: 'jobs' | 'contacts' | 'messages') => void;
}

export function HuntChat({ companyName, huntState, onDataChanged }: HuntChatProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  // Use shared hunt state
  const {
    hasResults,
    jobMatches,
    contactMatches,
    chatMessages,
    error,
    isProcessing,
    sendMessage,
    clearChat,
  } = huntState;

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    if (bottomRef.current) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatMessages]);

  // Track previous match counts to detect actual changes (not initial load)
  const prevJobCountRef = useRef(jobMatches.length);
  const prevContactCountRef = useRef(contactMatches.length);

  // Notify parent when NEW matches are added (not on initial load)
  useEffect(() => {
    if (jobMatches.length > prevJobCountRef.current) {
      onDataChanged?.('jobs');
    }
    prevJobCountRef.current = jobMatches.length;
  }, [jobMatches.length, onDataChanged]);

  useEffect(() => {
    if (contactMatches.length > prevContactCountRef.current) {
      onDataChanged?.('contacts');
    }
    prevContactCountRef.current = contactMatches.length;
  }, [contactMatches.length, onDataChanged]);

  const handleSendMessage = async (prompt: string) => {
    if (!prompt.trim() || isProcessing) return;
    await sendMessage(prompt);
  };

  const handleClear = () => {
    clearChat();
  };

  const hasContext = hasResults && (jobMatches.length > 0 || contactMatches.length > 0);

  return (
    <Card className="h-full flex flex-col overflow-hidden">
      {/* Header */}
      <CardHeader className="flex-shrink-0 flex flex-row items-center justify-between py-3 px-4 border-b border-border">
        <CardTitle className="flex items-center gap-2 text-base">
          <Sparkles className="h-4 w-4 text-accent" />
          Discovery Assistant
        </CardTitle>
        <Button
          variant="ghost"
          size="sm"
          onClick={handleClear}
          disabled={isProcessing}
          className="h-8 w-8 p-0"
          title="Clear chat"
        >
          <RotateCcw className="h-4 w-4" />
        </Button>
      </CardHeader>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto">
        {chatMessages.length === 0 ? (
          <WelcomeScreen
            companyName={companyName}
            hasContext={hasContext}
            jobCount={jobMatches.length}
            contactCount={contactMatches.length}
            onAction={handleSendMessage}
            disabled={isProcessing}
          />
        ) : (
          <div className="px-4 py-4 space-y-4">
            {chatMessages.map((message, index) => (
              <MessageBubble key={index} message={message} />
            ))}

            {/* Streaming indicator */}
            {isProcessing && chatMessages[chatMessages.length - 1]?.role !== 'assistant' && (
              <div className="flex gap-3">
                <div className="h-8 w-8 rounded-full bg-elevated flex items-center justify-center">
                  <div className="flex gap-1">
                    <span className="w-1.5 h-1.5 bg-secondary rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                    <span className="w-1.5 h-1.5 bg-secondary rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                    <span className="w-1.5 h-1.5 bg-secondary rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                  </div>
                </div>
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Error display */}
      {error && (
        <div className="px-4 pb-2">
          <div className="text-sm text-error bg-error/10 rounded-lg p-2">
            {error}
          </div>
        </div>
      )}

      {/* Input Area */}
      <ChatInput
        onSend={handleSendMessage}
        disabled={isProcessing}
        placeholder={hasContext ? `Ask about your discovery results at ${companyName}...` : `Start discovery at ${companyName} first...`}
      />
    </Card>
  );
}

interface WelcomeScreenProps {
  companyName: string;
  hasContext: boolean;
  jobCount: number;
  contactCount: number;
  onAction: (prompt: string) => void;
  disabled: boolean;
}

function WelcomeScreen({ companyName, hasContext, jobCount, contactCount, onAction, disabled }: WelcomeScreenProps) {
  const suggestions = hasContext
    ? [
        'Why did you match these specific jobs for me?',
        'Which contact should I reach out to first?',
        'Help me write an outreach message',
        'What makes me a good fit for these roles?',
      ]
    : [
        'What jobs are available here?',
        'Find me relevant roles at this company',
      ];

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-6 text-center">
      <div className="h-12 w-12 rounded-full bg-accent/20 flex items-center justify-center mb-4">
        <Sparkles className="h-6 w-6 text-accent" />
      </div>
      <h3 className="text-lg font-medium text-primary mb-2">
        Discovery Assistant
      </h3>
      {hasContext ? (
        <>
          <p className="text-sm text-secondary mb-2 max-w-[280px]">
            I can help you understand your discovery results and plan your outreach at {companyName}.
          </p>
          <p className="text-xs text-muted mb-4">
            {jobCount} matched jobs, {contactCount} recommended contacts
          </p>
        </>
      ) : (
        <p className="text-sm text-secondary mb-6 max-w-[280px]">
          Run discovery first to find jobs and contacts at {companyName}, then ask me questions about your matches.
        </p>
      )}

      <div className="space-y-2 w-full max-w-[300px]">
        {suggestions.map((suggestion, index) => (
          <button
            key={index}
            onClick={() => onAction(suggestion)}
            disabled={disabled || (!hasContext && index > 1)}
            className="w-full px-3 py-2 text-sm text-left bg-elevated hover:bg-surface border border-border rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {suggestion}
          </button>
        ))}
      </div>
    </div>
  );
}

interface MessageBubbleProps {
  message: { role: 'user' | 'assistant'; content: string };
}

function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === 'user';

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`max-w-[85%] rounded-lg px-4 py-2 ${
          isUser
            ? 'bg-accent text-white'
            : 'bg-elevated text-primary'
        }`}
      >
        <p className="text-sm whitespace-pre-wrap">{message.content}</p>
      </div>
    </div>
  );
}
