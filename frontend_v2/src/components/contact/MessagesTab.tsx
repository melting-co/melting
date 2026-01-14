import { Mail, MailOpen, ExternalLink, Plus, Edit, Clock } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button, Badge } from '@/components/ui';
import type { ContactMessage, PendingDraft } from '@/types';

interface MessagesTabProps {
  messages: ContactMessage[];
  drafts?: PendingDraft[];
  onNewEmail?: () => void;
  onReviewDraft?: (draft: PendingDraft) => void;
  onViewMessage?: (message: ContactMessage) => void;
}

function formatDate(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays === 0) {
    return 'Today';
  } else if (diffDays === 1) {
    return 'Yesterday';
  } else {
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
    });
  }
}

function getStatusBadge(status: ContactMessage['status']) {
  switch (status) {
    case 'draft':
      return <Badge variant="warning">Draft</Badge>;
    case 'sent':
      return <Badge variant="secondary">Sent</Badge>;
    case 'replied':
      return <Badge variant="success">Replied</Badge>;
    case 'received':
      return <Badge variant="success">Received</Badge>;
    case 'bounced':
      return <Badge variant="error">Bounced</Badge>;
  }
}

function getSourceLabel(source: ContactMessage['source']) {
  switch (source) {
    case 'manual':
      return 'Manual';
    case 'sequence':
      return 'Sequence';
    case 'gmail':
      return 'Gmail';
  }
}

export function MessagesTab({ messages, drafts = [], onNewEmail, onReviewDraft, onViewMessage }: MessagesTabProps) {
  const hasDrafts = drafts.length > 0;
  const hasMessages = messages.length > 0;

  if (!hasDrafts && !hasMessages) {
    return (
      <div className="text-center py-12">
        <Mail className="h-12 w-12 text-muted mx-auto mb-4" />
        <h3 className="text-lg font-medium text-primary mb-2">No messages yet</h3>
        <p className="text-secondary text-sm mb-4">
          Email conversations with this contact will appear here.
        </p>
        {onNewEmail && (
          <Button onClick={onNewEmail}>
            <Plus className="h-4 w-4 mr-1" />
            New Email
          </Button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Pending Drafts Section */}
      {hasDrafts && (
        <div className="space-y-3">
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide flex items-center gap-2">
            <Clock className="h-4 w-4" />
            Pending Drafts
            <Badge variant="warning">{drafts.length}</Badge>
          </h3>
          <div className="space-y-2">
            {drafts.map((draft) => (
              <div
                key={draft.id}
                className="bg-warning/5 rounded-lg border border-warning/20 p-4 hover:bg-warning/10 transition-colors cursor-pointer"
                onClick={() => onReviewDraft?.(draft)}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <Edit className="h-4 w-4 text-warning" />
                      <span className="text-sm font-medium text-primary truncate">
                        {draft.subject}
                      </span>
                    </div>
                    <p className="text-sm text-secondary line-clamp-2">
                      {draft.body.substring(0, 150)}...
                    </p>
                    <div className="flex items-center gap-2 mt-2">
                      <Badge variant="secondary">
                        {draft.sequence.name} · Step {draft.sequence.step}
                      </Badge>
                      <span className="text-xs text-muted">
                        Created {formatDate(draft.created_at)}
                      </span>
                    </div>
                  </div>
                  <Button size="sm" variant="secondary">
                    Review
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Messages Section */}
      {hasMessages && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-medium text-primary">Messages</h3>
            {onNewEmail && (
              <Button size="sm" variant="ghost" onClick={onNewEmail}>
                <Plus className="h-4 w-4 mr-1" />
                New Email
              </Button>
            )}
          </div>

          <div className="space-y-3">
            {messages.map((message) => (
              <div
                key={message.id}
                className="bg-surface rounded-lg border border-border p-4 hover:border-accent/50 transition-colors cursor-pointer"
                onClick={() => onViewMessage?.(message)}
              >
                <div className="flex items-start gap-3">
                  <div
                    className={cn(
                      'flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center',
                      message.direction === 'sent'
                        ? 'bg-accent/10'
                        : 'bg-green-100 dark:bg-green-900/30'
                    )}
                  >
                    {message.direction === 'sent' ? (
                      <Mail className="h-4 w-4 text-accent" />
                    ) : (
                      <MailOpen className="h-4 w-4 text-green-600" />
                    )}
                  </div>

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-muted">
                          {message.direction === 'sent' ? '📤' : '📥'}
                        </span>
                        <span className="text-sm font-medium text-primary truncate">
                          {message.subject}
                        </span>
                      </div>
                      <span className="text-xs text-muted flex-shrink-0">
                        {formatDate(message.sent_at)} · {getSourceLabel(message.source)}
                      </span>
                    </div>

                    <p className="text-sm text-secondary line-clamp-2 mb-2">
                      {message.body_preview}
                    </p>

                    <div className="flex items-center justify-between">
                      {getStatusBadge(message.status)}
                      <span className="text-xs text-accent flex items-center gap-1">
                        View
                        <ExternalLink className="h-3 w-3" />
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="text-center pt-4">
            <p className="text-sm text-muted">
              {messages.length} message{messages.length !== 1 ? 's' : ''}
            </p>
          </div>
        </div>
      )}

      {/* New Email button when no messages but has drafts */}
      {!hasMessages && hasDrafts && onNewEmail && (
        <div className="text-center pt-4">
          <Button variant="ghost" onClick={onNewEmail}>
            <Plus className="h-4 w-4 mr-1" />
            New Email
          </Button>
        </div>
      )}
    </div>
  );
}
