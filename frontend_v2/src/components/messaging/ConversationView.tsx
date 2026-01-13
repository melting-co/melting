import { useState } from 'react';
import {
  ArrowLeft,
  Mail,
  Linkedin,
  Paperclip,
  Send,
  ChevronDown,
  Check,
  Loader2,
} from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Textarea,
  Badge,
} from '@/components/ui';
import { cn } from '@/lib/utils';
import type { TrackedContact } from '@/types';

interface Message {
  id: string;
  direction: 'sent' | 'received';
  subject: string;
  body: string;
  timestamp: string;
  attachments?: {
    type: 'resume' | 'link';
    name: string;
    url?: string;
  }[];
  sequenceStep?: number;
  handled?: boolean;
}

interface ConversationViewProps {
  open: boolean;
  onClose: () => void;
  contact: TrackedContact | null;
  companyName?: string;
  messages?: Message[];
  onSendReply?: (body: string) => void | Promise<void>;
  isSending?: boolean;
}

// Mock messages for demo
const mockMessages: Message[] = [
  {
    id: 'msg-1',
    direction: 'sent',
    subject: 'Interested in Engineering roles at Stripe',
    body: `Hi Sarah,

I came across your profile while researching Stripe's payments infrastructure team. With 8 years building distributed systems at scale, I'd love to learn more about opportunities on your team.

Would you have 15 minutes for a quick chat?

Best,
Alex`,
    timestamp: '2025-01-03T11:00:00Z',
    attachments: [{ type: 'resume', name: 'resume_alex_2024.pdf' }],
    sequenceStep: 1,
  },
  {
    id: 'msg-2',
    direction: 'received',
    subject: 'Re: Interested in Engineering roles at Stripe',
    body: `Hi Alex,

Thanks for reaching out! I'd be happy to chat. Your background in distributed systems sounds very relevant to what we're building.

How does next Tuesday at 2pm work?

Best,
Sarah`,
    timestamp: '2025-01-05T14:30:00Z',
    handled: true,
  },
  {
    id: 'msg-3',
    direction: 'sent',
    subject: 'Re: Interested in Engineering roles at Stripe',
    body: `Hi Sarah,

Tuesday at 2pm works perfectly! I'll send a calendar invite shortly.

Looking forward to speaking with you.

Best,
Alex`,
    timestamp: '2025-01-05T15:45:00Z',
  },
];

export function ConversationView({
  open,
  onClose,
  contact,
  companyName: _companyName,
  messages = mockMessages,
  onSendReply,
  isSending = false,
}: ConversationViewProps) {
  const [replyBody, setReplyBody] = useState('');
  const [showReplyBox, setShowReplyBox] = useState(false);
  const lastMessageId = messages[messages.length - 1]?.id;
  const [expandedMessages, setExpandedMessages] = useState<Set<string>>(
    new Set(lastMessageId ? [lastMessageId] : [])
  );

  if (!contact) return null;

  const fullName = `${contact.first_name} ${contact.last_name}`;
  // Use fullName in the title
  void fullName;

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const isToday = date.toDateString() === now.toDateString();
    const isThisYear = date.getFullYear() === now.getFullYear();

    if (isToday) {
      return date.toLocaleTimeString('en-US', {
        hour: 'numeric',
        minute: '2-digit',
      });
    }

    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: isThisYear ? undefined : 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    });
  };

  const toggleExpanded = (messageId: string) => {
    const newExpanded = new Set(expandedMessages);
    if (newExpanded.has(messageId)) {
      newExpanded.delete(messageId);
    } else {
      newExpanded.add(messageId);
    }
    setExpandedMessages(newExpanded);
  };

  const handleSendReply = async () => {
    if (replyBody.trim() && !isSending) {
      await onSendReply?.(replyBody);
      setReplyBody('');
      setShowReplyBox(false);
    }
  };

  // Group messages by date
  const groupedMessages = messages.reduce(
    (groups, message) => {
      const date = new Date(message.timestamp).toDateString();
      if (!groups[date]) {
        groups[date] = [];
      }
      groups[date].push(message);
      return groups;
    },
    {} as Record<string, Message[]>
  );

  return (
    <Dialog open={open} onClose={onClose} position="right">
      <DialogHeader onClose={onClose}>
        <div className="flex items-center gap-3">
          <button
            onClick={onClose}
            className="p-1 hover:bg-elevated rounded transition-colors"
          >
            <ArrowLeft className="h-4 w-4 text-secondary" />
          </button>
          <div>
            <DialogTitle>Conversation with {contact.first_name}</DialogTitle>
            <p className="text-sm text-secondary">
              {contact.email}
              {contact.title && ` · ${contact.title}`}
            </p>
          </div>
        </div>
      </DialogHeader>

      <DialogContent>
        <div className="space-y-4">
          {/* Quick links */}
          <div className="flex items-center gap-3 pb-4 border-b border-border">
            {contact.email && (
              <a
                href={`mailto:${contact.email}`}
                className="flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover"
              >
                <Mail className="h-4 w-4" />
                Email
              </a>
            )}
            {contact.linkedin_url && (
              <a
                href={contact.linkedin_url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover"
              >
                <Linkedin className="h-4 w-4" />
                LinkedIn
              </a>
            )}
          </div>

          {/* Messages */}
          <div className="space-y-4">
            {Object.entries(groupedMessages).map(([date, dayMessages]) => (
              <div key={date}>
                <div className="flex items-center justify-center mb-4">
                  <span className="text-xs text-muted bg-background px-2">
                    {new Date(date).toLocaleDateString('en-US', {
                      weekday: 'long',
                      month: 'short',
                      day: 'numeric',
                    })}
                  </span>
                </div>

                <div className="space-y-3">
                  {dayMessages.map((message) => {
                    const isExpanded = expandedMessages.has(message.id);
                    const isSent = message.direction === 'sent';

                    return (
                      <div
                        key={message.id}
                        className={cn(
                          'rounded-lg border border-border p-4',
                          isSent ? 'bg-surface' : 'bg-accent/5 border-accent/20'
                        )}
                      >
                        {/* Header */}
                        <div
                          onClick={() => toggleExpanded(message.id)}
                          className="flex items-start justify-between cursor-pointer"
                        >
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="text-sm font-medium text-primary">
                                {isSent ? 'You' : contact.first_name}
                              </span>
                              <span className="text-xs text-muted">
                                {formatDate(message.timestamp)}
                              </span>
                              {message.sequenceStep && (
                                <Badge variant="secondary" className="text-[10px]">
                                  Step {message.sequenceStep}
                                </Badge>
                              )}
                              {message.direction === 'received' &&
                                message.handled && (
                                  <span className="flex items-center gap-1 text-xs text-success">
                                    <Check className="h-3 w-3" />
                                    Replied
                                  </span>
                                )}
                            </div>
                            {!isExpanded && (
                              <p className="text-sm text-secondary mt-1 truncate">
                                {message.body.split('\n')[0]}
                              </p>
                            )}
                          </div>
                          <ChevronDown
                            className={cn(
                              'h-4 w-4 text-muted transition-transform flex-shrink-0 ml-2',
                              isExpanded && 'rotate-180'
                            )}
                          />
                        </div>

                        {/* Expanded content */}
                        {isExpanded && (
                          <div className="mt-3 pt-3 border-t border-border">
                            <p className="text-xs text-muted mb-2">
                              Subject: {message.subject}
                            </p>
                            <pre className="text-sm text-primary whitespace-pre-wrap font-sans">
                              {message.body}
                            </pre>

                            {message.attachments &&
                              message.attachments.length > 0 && (
                                <div className="mt-3 pt-3 border-t border-border">
                                  <p className="text-xs text-muted mb-2">
                                    Attachments
                                  </p>
                                  <div className="flex flex-wrap gap-2">
                                    {message.attachments.map((att, i) => (
                                      <div
                                        key={i}
                                        className="flex items-center gap-1.5 px-2 py-1 rounded bg-elevated text-xs"
                                      >
                                        <Paperclip className="h-3 w-3 text-muted" />
                                        <span className="text-secondary">
                                          {att.name}
                                        </span>
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      </DialogContent>

      {/* Reply section */}
      <div className="p-6 border-t border-border">
        {showReplyBox ? (
          <div className="space-y-3">
            <Textarea
              value={replyBody}
              onChange={(e) => setReplyBody(e.target.value)}
              placeholder="Write your reply..."
              rows={4}
              autoFocus
            />
            <div className="flex items-center justify-between">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setShowReplyBox(false);
                  setReplyBody('');
                }}
              >
                Cancel
              </Button>
              <Button
                size="sm"
                onClick={handleSendReply}
                disabled={!replyBody.trim() || isSending}
              >
                {isSending ? (
                  <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                ) : (
                  <Send className="h-4 w-4 mr-1" />
                )}
                {isSending ? 'Sending...' : 'Send Reply'}
              </Button>
            </div>
          </div>
        ) : (
          <button
            onClick={() => setShowReplyBox(true)}
            className="w-full p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors text-left text-sm text-muted"
          >
            Write a reply...
          </button>
        )}
      </div>
    </Dialog>
  );
}
