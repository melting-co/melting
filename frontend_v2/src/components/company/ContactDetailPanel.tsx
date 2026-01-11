import { useState } from 'react';
import {
  Mail,
  Linkedin,
  Phone,
  MapPin,
  Copy,
  Check,
  Edit3,
  Send,
  Pause,
  MessageSquare,
} from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Badge,
  Textarea,
} from '@/components/ui';
import { cn } from '@/lib/utils';
import type { TrackedContact, ContactTrackingStatus } from '@/types';

interface ContactDetailPanelProps {
  contact: TrackedContact | null;
  open: boolean;
  onClose: () => void;
  companyName?: string;
  onReviewDraft?: () => void;
  onViewConversation?: () => void;
}

function SequenceProgressStepper({
  progress,
}: {
  progress: TrackedContact['sequence_progress'];
}) {
  if (!progress) return null;

  return (
    <div className="flex items-center gap-1.5">
      {Array.from({ length: progress.total_steps }).map((_, i) => {
        const stepNum = i + 1;
        const isComplete = stepNum < progress.current_step;
        const isCurrent = stepNum === progress.current_step;
        const isPending = stepNum > progress.current_step;

        return (
          <div key={i} className="flex items-center">
            <div
              className={cn(
                'w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-medium',
                isComplete && 'bg-accent text-white',
                isCurrent && 'border-2 border-accent text-accent',
                isPending && 'border border-border text-muted'
              )}
            >
              {isComplete ? '✓' : stepNum}
            </div>
            {i < progress.total_steps - 1 && (
              <div
                className={cn(
                  'w-4 h-0.5 mx-0.5',
                  isComplete ? 'bg-accent' : 'bg-border'
                )}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

export function ContactDetailPanel({
  contact,
  open,
  onClose,
  companyName,
  onReviewDraft,
  onViewConversation,
}: ContactDetailPanelProps) {
  const [isEditingNotes, setIsEditingNotes] = useState(false);
  const [notes, setNotes] = useState(contact?.tracking?.notes || '');
  const [copiedEmail, setCopiedEmail] = useState(false);

  if (!contact) return null;

  const handleCopyEmail = async () => {
    if (contact.email) {
      await navigator.clipboard.writeText(contact.email);
      setCopiedEmail(true);
      setTimeout(() => setCopiedEmail(false), 2000);
    }
  };

  const getStatusBadgeVariant = (
    status: ContactTrackingStatus
  ): 'default' | 'secondary' | 'success' | 'warning' | 'error' | 'outline' => {
    switch (status) {
      case 'responded':
      case 'converted':
        return 'success';
      case 'draft_pending':
        return 'warning';
      case 'awaiting_response':
        return 'default';
      case 'bounced':
      case 'unsubscribed':
        return 'error';
      default:
        return 'secondary';
    }
  };

  const getStatusLabel = (status: ContactTrackingStatus) => {
    switch (status) {
      case 'identified':
        return 'Identified';
      case 'enrolled':
        return 'Enrolled';
      case 'draft_pending':
        return 'Draft Ready';
      case 'awaiting_response':
        return 'Awaiting Reply';
      case 'responded':
        return 'Replied';
      case 'converted':
        return 'Converted';
      case 'unsubscribed':
        return 'Unsubscribed';
      case 'bounced':
        return 'Bounced';
      default:
        return status;
    }
  };

  const fullName = `${contact.first_name} ${contact.last_name}`;

  return (
    <Dialog open={open} onClose={onClose} position="right">
      <DialogHeader onClose={onClose}>
        <DialogTitle>{fullName}</DialogTitle>
        <p className="text-sm text-secondary mt-1">
          {contact.title}
          {companyName && ` · ${companyName}`}
        </p>
      </DialogHeader>

      <DialogContent>
        <div className="space-y-6">
          {/* Contact Info */}
          <div className="space-y-3">
            {contact.email && (
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm">
                  <Mail className="h-4 w-4 text-muted" />
                  <span className="text-primary">{contact.email}</span>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    onClick={handleCopyEmail}
                    className="p-1.5 rounded hover:bg-elevated text-muted hover:text-secondary transition-colors"
                    title="Copy email"
                  >
                    {copiedEmail ? (
                      <Check className="h-4 w-4 text-success" />
                    ) : (
                      <Copy className="h-4 w-4" />
                    )}
                  </button>
                  <a
                    href={`mailto:${contact.email}`}
                    className="p-1.5 rounded hover:bg-elevated text-muted hover:text-secondary transition-colors"
                    title="Send email"
                  >
                    <Send className="h-4 w-4" />
                  </a>
                </div>
              </div>
            )}

            {contact.linkedin_url && (
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm">
                  <Linkedin className="h-4 w-4 text-muted" />
                  <span className="text-primary truncate max-w-[200px]">
                    {contact.linkedin_url.replace('https://linkedin.com/in/', '')}
                  </span>
                </div>
                <a
                  href={contact.linkedin_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-accent hover:text-accent-hover"
                >
                  Open
                </a>
              </div>
            )}

            {contact.phone && (
              <div className="flex items-center gap-2 text-sm">
                <Phone className="h-4 w-4 text-muted" />
                <span className="text-primary">{contact.phone}</span>
              </div>
            )}

            {contact.location && (
              <div className="flex items-center gap-2 text-sm">
                <MapPin className="h-4 w-4 text-muted" />
                <span className="text-secondary">{contact.location}</span>
              </div>
            )}

            {contact.seniority && (
              <div className="flex items-center gap-2 text-sm">
                <span className="text-muted">Seniority:</span>
                <span className="text-secondary">{contact.seniority}</span>
              </div>
            )}

            {contact.department && (
              <div className="flex items-center gap-2 text-sm">
                <span className="text-muted">Department:</span>
                <span className="text-secondary">{contact.department}</span>
              </div>
            )}
          </div>

          {/* Outreach Status */}
          <div className="bg-surface rounded-lg border border-border p-4">
            <div className="flex items-center justify-between mb-3">
              <span className="text-sm font-medium text-primary">
                Outreach Status
              </span>
              <Badge variant={getStatusBadgeVariant(contact.tracking.status)}>
                {getStatusLabel(contact.tracking.status)}
              </Badge>
            </div>

            {contact.sequence_progress && (
              <>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs text-muted">
                    {contact.sequence_progress.sequence_name}
                  </span>
                  <SequenceProgressStepper
                    progress={contact.sequence_progress}
                  />
                </div>
                {contact.sequence_progress.last_action && (
                  <p className="text-xs text-secondary">
                    Last: {contact.sequence_progress.last_action}
                  </p>
                )}
                {contact.sequence_progress.next_action_date && (
                  <p className="text-xs text-muted mt-1">
                    Next step:{' '}
                    {new Date(
                      contact.sequence_progress.next_action_date
                    ).toLocaleDateString('en-US', {
                      month: 'short',
                      day: 'numeric',
                    })}
                  </p>
                )}
              </>
            )}

            {!contact.tracking.is_enrolled &&
              contact.tracking.status === 'identified' && (
                <p className="text-xs text-muted">Not enrolled in any sequence</p>
              )}
          </div>

          {/* Notes */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <h4 className="text-sm font-medium text-primary">Your Notes</h4>
              {!isEditingNotes && (
                <button
                  onClick={() => setIsEditingNotes(true)}
                  className="text-muted hover:text-secondary"
                >
                  <Edit3 className="h-4 w-4" />
                </button>
              )}
            </div>
            {isEditingNotes ? (
              <div className="space-y-2">
                <Textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Add notes about this contact..."
                  rows={3}
                />
                <div className="flex justify-end gap-2">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      setNotes(contact.tracking?.notes || '');
                      setIsEditingNotes(false);
                    }}
                  >
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => {
                      // TODO: Save notes via API
                      setIsEditingNotes(false);
                    }}
                  >
                    Save
                  </Button>
                </div>
              </div>
            ) : (
              <p className="text-sm text-secondary">
                {notes || (
                  <span className="text-muted italic">No notes yet</span>
                )}
              </p>
            )}
          </div>

          {/* Conversation History Placeholder */}
          {contact.tracking.is_enrolled && (
            <div>
              <h4 className="text-sm font-medium text-primary mb-2">
                Conversation History
              </h4>
              <div className="bg-surface rounded-lg border border-border p-4">
                <div className="flex items-center gap-2 text-sm text-muted">
                  <MessageSquare className="h-4 w-4" />
                  <span>View full conversation thread</span>
                </div>
              </div>
            </div>
          )}
        </div>
      </DialogContent>

      {/* Footer actions */}
      <div className="flex items-center justify-between p-6 border-t border-border">
        <div className="flex items-center gap-2">
          {contact.tracking.status === 'draft_pending' && (
            <Button onClick={onReviewDraft}>Review Draft</Button>
          )}
          {contact.tracking.status === 'responded' && (
            <Button variant="secondary" onClick={onViewConversation}>
              <MessageSquare className="h-4 w-4 mr-2" />
              View Conversation
            </Button>
          )}
          {!contact.tracking.is_enrolled &&
            contact.tracking.status === 'identified' && (
              <Button>Enroll in Sequence</Button>
            )}
        </div>
        <div className="flex items-center gap-2">
          {contact.tracking.is_enrolled &&
            contact.tracking.status !== 'responded' && (
              <Button variant="ghost" size="sm">
                <Pause className="h-4 w-4 mr-1" />
                Pause
              </Button>
            )}
        </div>
      </div>
    </Dialog>
  );
}
