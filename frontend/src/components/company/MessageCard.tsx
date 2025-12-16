import { useState } from 'react';
import { Mail, Inbox, Copy, Pencil, Trash2, ChevronDown, ChevronUp, Check, Send, Loader2, Reply } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import type { Message, MessageType } from '@/types/message';
import { cn } from '@/lib/utils';

interface MessageCardProps {
  message: Message;
  onEdit: (message: Message) => void;
  onDelete: (messageId: string) => void;
  onSend: (messageId: string) => Promise<void>;
  onReply?: (message: Message) => void;
}

const MESSAGE_TYPE_LABELS: Record<MessageType, string> = {
  cold_outreach: 'Cold Outreach',
  followup: 'Follow-up',
  thank_you: 'Thank You',
};

function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return 'just now';
  if (diffMins < 60) return `${diffMins} min ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString();
}

export function MessageCard({ message, onEdit, onDelete, onSend, onReply }: MessageCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const [isSending, setIsSending] = useState(false);

  const isDraft = message.status === 'draft';
  const isReceived = message.direction === 'received';
  const displayTime = isReceived
    ? message.received_at || message.created_at
    : message.sent_at || message.updated_at;

  const handleCopy = async (e: React.MouseEvent) => {
    e.stopPropagation();
    const emailContent = isReceived
      ? `From: ${message.from_email}\nSubject: ${message.subject}\n\n${message.body_text}`
      : `To: ${message.to_email}\nSubject: ${message.subject}\n\n${message.body_text}`;
    await navigator.clipboard.writeText(emailContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleEdit = (e: React.MouseEvent) => {
    e.stopPropagation();
    onEdit(message);
  };

  const handleDelete = (e: React.MouseEvent) => {
    e.stopPropagation();
    onDelete(message.id);
  };

  const handleSend = async (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsSending(true);
    try {
      await onSend(message.id);
    } finally {
      setIsSending(false);
    }
  };

  return (
    <Card
      className={cn(
        'hover:bg-elevated/50 transition-colors cursor-pointer',
        isReceived && 'bg-accent/5 border-accent/20'
      )}
      onClick={() => setIsExpanded(!isExpanded)}
    >
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          {/* Icon */}
          <div
            className={cn(
              'h-10 w-10 rounded-full flex items-center justify-center flex-shrink-0',
              isReceived ? 'bg-success/20' : 'bg-accent/20'
            )}
          >
            {isReceived ? (
              <Inbox className="h-5 w-5 text-success" />
            ) : (
              <Mail className="h-5 w-5 text-accent" />
            )}
          </div>

          {/* Content */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm text-secondary">{isReceived ? 'From:' : 'To:'}</span>
              <span className="font-medium text-primary truncate">
                {isReceived
                  ? message.from_name || message.from_email
                  : message.to_name || message.to_email}
              </span>
              {isReceived ? (
                message.from_name && (
                  <span className="text-xs text-muted truncate">({message.from_email})</span>
                )
              ) : (
                message.to_name && (
                  <span className="text-xs text-muted truncate">({message.to_email})</span>
                )
              )}
            </div>
            <p className="text-sm text-primary mt-1 truncate">{message.subject}</p>
            <div className="flex items-center gap-2 mt-2 flex-wrap">
              {!isReceived && message.message_type && (
                <Badge variant="secondary" className="text-xs">
                  {MESSAGE_TYPE_LABELS[message.message_type]}
                </Badge>
              )}
              <Badge
                variant={isDraft ? 'outline' : 'default'}
                className={cn(
                  'text-xs',
                  isDraft
                    ? 'border-warning text-warning'
                    : isReceived
                      ? 'bg-success/20 text-success border-success'
                      : 'bg-accent/20 text-accent border-accent'
                )}
              >
                {isDraft ? 'Draft' : isReceived ? 'Received' : 'Sent'}
              </Badge>
              <span className="text-xs text-muted">{formatRelativeTime(displayTime)}</span>
            </div>
          </div>

          {/* Actions */}
          <div className="flex items-center gap-1">
            {isDraft && !isReceived && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 w-8 p-0 hover:text-success"
                onClick={handleSend}
                disabled={isSending}
                title="Send message"
              >
                {isSending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
              </Button>
            )}
            {isDraft && !isReceived && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 w-8 p-0"
                onClick={handleEdit}
                disabled={isSending}
                title="Edit draft"
              >
                <Pencil className="h-4 w-4" />
              </Button>
            )}
            {isReceived && onReply && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 px-2 text-xs hover:text-accent"
                onClick={(e) => {
                  e.stopPropagation();
                  onReply(message);
                }}
                title="Reply to message"
              >
                <Reply className="h-3.5 w-3.5 mr-1" />
                Reply
              </Button>
            )}
            <Button
              variant="ghost"
              size="sm"
              className="h-8 w-8 p-0"
              onClick={handleCopy}
              title="Copy to clipboard"
            >
              {copied ? <Check className="h-4 w-4 text-success" /> : <Copy className="h-4 w-4" />}
            </Button>
            {isDraft && !isReceived && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 w-8 p-0 hover:text-error"
                onClick={handleDelete}
                disabled={isSending}
                title="Delete draft"
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            )}
            <button
              className="text-secondary hover:text-primary p-1"
              onClick={(e) => {
                e.stopPropagation();
                setIsExpanded(!isExpanded);
              }}
            >
              {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Expanded Body */}
        {isExpanded && (
          <div className="mt-4 pt-4 border-t border-border">
            <div className="bg-elevated/50 rounded-lg p-4">
              <pre className="text-sm text-primary whitespace-pre-wrap font-sans">
                {message.body_text}
              </pre>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
