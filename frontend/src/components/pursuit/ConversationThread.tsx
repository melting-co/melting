import { useState, useEffect, useRef } from 'react';
import { Send, Loader2, MessageSquare } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { ConversationMessage } from './ConversationMessage';
import type { Message } from '@/types/message';

interface ConversationThreadProps {
  messages: Message[];
  isLoading: boolean;
  isSending: boolean;
  error: string | null;
  contactName: string;
  contactEmail?: string;
  onSendReply: (subject: string, body: string, receivedMessageId?: string) => Promise<boolean>;
}

export function ConversationThread({
  messages,
  isLoading,
  isSending,
  error,
  contactName,
  contactEmail,
  onSendReply,
}: ConversationThreadProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  // Initialize subject with "Re:" prefix from latest message
  useEffect(() => {
    if (messages.length > 0) {
      const lastMessage = messages[messages.length - 1];
      if (lastMessage) {
        const originalSubject = lastMessage.subject || '';
        const replySubject = originalSubject.toLowerCase().startsWith('re:')
          ? originalSubject
          : `Re: ${originalSubject}`;
        setSubject(replySubject);
      }
    }
  }, [messages]);

  const handleSend = async () => {
    if (!subject.trim() || !body.trim()) {
      setLocalError('Subject and body are required');
      return;
    }

    if (!contactEmail) {
      setLocalError('Contact does not have an email address');
      return;
    }

    setLocalError(null);

    // Find the most recent received message to mark as handled
    const lastReceivedMessage = [...messages]
      .reverse()
      .find((m) => m.direction === 'received' && !m.handled);

    const success = await onSendReply(
      subject,
      body,
      lastReceivedMessage?.id
    );

    if (success) {
      setBody('');
      // Keep subject as is for continued thread
    }
  };

  const displayError = localError || error;

  // Loading state
  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Check if we should show subject in each message (collapse if same as previous)
  const shouldShowSubject = (message: Message, index: number): boolean => {
    if (index === 0) return true;
    const prevMessage = messages[index - 1];
    if (!prevMessage) return true;
    // Normalize subjects for comparison (ignore case, "Re:" prefix)
    const normalize = (s: string) =>
      s.toLowerCase().replace(/^re:\s*/i, '').trim();
    return normalize(message.subject) !== normalize(prevMessage.subject);
  };

  return (
    <div className="flex flex-col flex-1 min-h-0">
      {/* Messages area */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-4 min-h-0">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <MessageSquare className="h-12 w-12 text-muted-foreground/50 mb-3" />
            <p className="text-muted-foreground">No messages yet</p>
            <p className="text-sm text-muted-foreground/70">
              Send your first message to {contactName} below
            </p>
          </div>
        ) : (
          messages.map((message, index) => (
            <ConversationMessage
              key={message.id}
              message={message}
              showSubject={shouldShowSubject(message, index)}
            />
          ))
        )}
      </div>

      {/* Reply composer */}
      <div className="flex-shrink-0 border-t border-border p-3 bg-elevated/30">
        {displayError && (
          <div className="rounded-md bg-error/10 border border-error/20 p-2 text-sm text-error mb-2">
            {displayError}
          </div>
        )}

        {!contactEmail && (
          <div className="rounded-md bg-warning/10 border border-warning/20 p-2 text-sm text-warning mb-2">
            This contact does not have an email address. Enrich the contact to get their email.
          </div>
        )}

        <div className="space-y-2">
          <Input
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="Subject"
            disabled={isSending || !contactEmail}
            className="h-8 text-sm"
          />

          <Textarea
            value={body}
            onChange={(e) => setBody(e.target.value)}
            placeholder="Write your reply..."
            className="min-h-[80px] resize-none text-sm"
            disabled={isSending || !contactEmail}
          />

          <div className="flex justify-end">
            <Button
              size="sm"
              onClick={handleSend}
              disabled={isSending || !subject.trim() || !body.trim() || !contactEmail}
            >
              {isSending ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Sending...
                </>
              ) : (
                <>
                  <Send className="h-4 w-4 mr-2" />
                  Send
                </>
              )}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
