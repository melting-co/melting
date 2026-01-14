import { Mail, MailOpen } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Message } from '@/types/message';

interface ConversationMessageProps {
  message: Message;
  showSubject?: boolean;
}

export function ConversationMessage({
  message,
  showSubject = true,
}: ConversationMessageProps) {
  const isSent = message.direction === 'sent';
  const timestamp = message.sent_at || message.received_at || message.created_at;

  const formattedTime = timestamp
    ? new Date(timestamp).toLocaleString('en-US', {
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
        hour12: true,
      })
    : '';

  return (
    <div
      className={cn(
        'flex flex-col gap-1',
        isSent ? 'items-end' : 'items-start'
      )}
    >
      <div
        className={cn(
          'max-w-[85%] rounded-lg border p-4',
          isSent
            ? 'bg-blue-950/30 border-blue-800 border-l-4 border-l-blue-500'
            : 'bg-green-950/30 border-green-800 border-l-4 border-l-green-500'
        )}
      >
        {/* Header */}
        <div className="flex items-center gap-2 mb-2">
          {isSent ? (
            <Mail className="h-4 w-4 text-blue-400" />
          ) : (
            <MailOpen className="h-4 w-4 text-green-400" />
          )}
          <span
            className={cn(
              'text-xs font-medium uppercase tracking-wide',
              isSent ? 'text-blue-300' : 'text-green-300'
            )}
          >
            {isSent ? 'You' : message.from_name || message.from_email || 'Contact'}
          </span>
          <span className="text-xs text-muted-foreground">{formattedTime}</span>
        </div>

        {/* Subject */}
        {showSubject && message.subject && (
          <div className="mb-2">
            <span className="text-sm font-medium text-foreground">
              {message.subject}
            </span>
          </div>
        )}

        {/* Body */}
        <div className="text-sm text-foreground whitespace-pre-wrap break-words">
          {message.body_text}
        </div>
      </div>
    </div>
  );
}
