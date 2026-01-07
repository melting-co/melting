import { useState, useEffect } from 'react';
import {
  Mail,
  Linkedin,
  Clock,
  Pause,
  Play,
  UserMinus,
  ExternalLink,
  Sparkles,
  Loader2,
  Send,
  FileText,
  Star,
  ChevronRight,
} from 'lucide-react';
import { SlideOutPanel } from '@/components/common/SlideOutPanel';
import { Dialog, DialogHeader, DialogTitle, DialogContent, DialogFooter } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import type { SequenceEnrollment, EnrollmentStatus, SequenceStatus, ContactRelationship } from '@/types/pursuit';

interface ContactDetailPanelProps {
  open: boolean;
  enrollment: SequenceEnrollment | null;
  sequenceStatus?: SequenceStatus;
  onClose: () => void;
  onPause: (enrollmentId: string) => Promise<void>;
  onResume: (enrollmentId: string) => Promise<void>;
  onUnenroll: (enrollmentId: string) => Promise<void>;
  onEnrich?: (contactId: string) => Promise<void>;
  isEnriching?: boolean;
  onCompose?: (enrollment: SequenceEnrollment) => void;
  onReviewDraft?: (enrollment: SequenceEnrollment) => void;
  onRegenerateDraft?: (enrollmentId: string) => Promise<void>;
  onUpdateRelationship?: (contactId: string, data: Partial<ContactRelationship>) => Promise<void>;
}

const statusLabels: Record<EnrollmentStatus, { label: string; color: string }> = {
  active: { label: 'Active', color: 'text-blue-600' },
  draft_pending: { label: 'Draft Ready', color: 'text-amber-600' },
  paused: { label: 'Paused', color: 'text-gray-500' },
  completed: { label: 'Completed', color: 'text-green-600' },
  responded: { label: 'Responded', color: 'text-green-600' },
  bounced: { label: 'Bounced', color: 'text-red-600' },
  error: { label: 'Error', color: 'text-red-600' },
};

export function ContactDetailPanel({
  open,
  enrollment,
  sequenceStatus,
  onClose,
  onPause,
  onResume,
  onUnenroll,
  onEnrich,
  isEnriching,
  onCompose,
  onReviewDraft,
  onRegenerateDraft,
  onUpdateRelationship,
}: ContactDetailPanelProps) {
  const [isUpdating, setIsUpdating] = useState(false);
  const [notes, setNotes] = useState('');
  const [isSavingNotes, setIsSavingNotes] = useState(false);
  const [notesModalOpen, setNotesModalOpen] = useState(false);

  // Sync notes state when enrollment changes
  useEffect(() => {
    setNotes(enrollment?.relationship?.notes || '');
  }, [enrollment?.relationship?.notes, enrollment?.id]);

  if (!enrollment) return null;

  const { contact, status, current_step, next_step_at, step_info } = enrollment;
  const totalSteps = step_info?.total_steps || 4;
  const statusConfig = statusLabels[status];

  const handlePause = async () => {
    setIsUpdating(true);
    try {
      await onPause(enrollment.id);
    } catch (err) {
      console.error('Failed to pause enrollment:', err);
    } finally {
      setIsUpdating(false);
    }
  };

  const handleResume = async () => {
    setIsUpdating(true);
    try {
      await onResume(enrollment.id);
    } catch (err) {
      console.error('Failed to resume enrollment:', err);
    } finally {
      setIsUpdating(false);
    }
  };

  const handleUnenroll = async () => {
    if (!confirm('Are you sure you want to remove this contact from the sequence?')) {
      return;
    }
    setIsUpdating(true);
    try {
      await onUnenroll(enrollment.id);
      onClose();
    } catch (err) {
      console.error('Failed to unenroll contact:', err);
    } finally {
      setIsUpdating(false);
    }
  };

  const handleCompose = () => {
    onCompose?.(enrollment);
  };

  const handleEnrich = async () => {
    if (onEnrich && contact.id) {
      await onEnrich(contact.id);
    }
  };

  const handleGenerateDraft = async () => {
    if (!onRegenerateDraft) return;
    setIsUpdating(true);
    try {
      await onRegenerateDraft(enrollment.id);
    } catch (err) {
      console.error('Failed to generate draft:', err);
    } finally {
      setIsUpdating(false);
    }
  };

  const handleSaveNotes = async () => {
    if (!onUpdateRelationship || !contact.id) return;
    setIsSavingNotes(true);
    try {
      await onUpdateRelationship(contact.id, { notes: notes || null });
    } catch (err) {
      console.error('Failed to save notes:', err);
    } finally {
      setIsSavingNotes(false);
    }
  };

  const notesChanged = notes !== (enrollment?.relationship?.notes || '');

  const isPaused = status === 'paused';
  const isInProgress = status === 'active';
  const isActive = status === 'active' || status === 'draft_pending';
  const isCompleted = status === 'completed' || status === 'responded';
  const isSequenceDraft = sequenceStatus === 'draft';

  return (
    <SlideOutPanel open={open} onClose={onClose} title="Contact Details" width="md">
      <div className="p-4 space-y-6">
        {/* Contact header */}
        <div>
          <h3 className="text-lg font-semibold text-foreground">
            {contact.first_name} {contact.last_name}
          </h3>
          {contact.title && (
            <p className="text-sm text-muted-foreground">{contact.title}</p>
          )}
        </div>

        {/* Contact info */}
        <div className="space-y-2">
          {contact.email ? (
            <div className="flex items-center gap-2 text-sm">
              <Mail className="h-4 w-4 text-muted-foreground" />
              <a
                href={`mailto:${contact.email}`}
                className="text-primary hover:underline"
              >
                {contact.email}
              </a>
            </div>
          ) : contact.enriched_at ? (
            /* Contact was enriched but Apollo didn't find an email */
            <div className="flex items-center gap-2 text-sm text-amber-600 dark:text-amber-500">
              <Mail className="h-4 w-4" />
              <span>No email found - reach out on LinkedIn</span>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              {isEnriching ? (
                <span className="inline-flex items-center text-sm text-muted-foreground">
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Getting email...
                </span>
              ) : onEnrich ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleEnrich}
                  className="h-7 text-xs"
                >
                  <Sparkles className="h-3 w-3 mr-1" />
                  Get Email
                </Button>
              ) : (
                <span className="text-sm text-muted-foreground">No email</span>
              )}
            </div>
          )}
          {contact.linkedin_url && (
            <div className="flex items-center gap-2 text-sm">
              <Linkedin className="h-4 w-4 text-muted-foreground" />
              <a
                href={contact.linkedin_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-primary hover:underline"
              >
                LinkedIn profile
              </a>
              <ExternalLink className="h-3 w-3 text-muted-foreground" />
            </div>
          )}
        </div>

        {/* Notes & Relationship - Clickable row opens modal */}
        <button
          type="button"
          onClick={() => setNotesModalOpen(true)}
          className="w-full p-4 bg-muted/30 rounded-lg hover:bg-muted/50 transition-colors text-left"
        >
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-2 text-sm font-medium text-foreground">
              <FileText className="h-4 w-4" />
              Notes
              {enrollment?.relationship?.is_starred && (
                <Star className="h-3 w-3 text-amber-500 fill-current" />
              )}
            </span>
            <ChevronRight className="h-4 w-4 text-muted-foreground" />
          </div>
          {enrollment?.relationship?.notes && (
            <p className="mt-1 text-xs text-muted-foreground line-clamp-2 pl-6">
              {enrollment.relationship.notes}
            </p>
          )}
        </button>

        {/* Notes Modal - positioned left to not overlap contact panel */}
        <Dialog open={notesModalOpen} onClose={() => setNotesModalOpen(false)} position="left">
          <DialogHeader onClose={() => setNotesModalOpen(false)}>
            <DialogTitle>Notes for {contact.first_name} {contact.last_name}</DialogTitle>
          </DialogHeader>
          <DialogContent>
            <div className="flex flex-col h-[calc(100vh-200px)]">
              <Textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Add notes about this contact..."
                className="flex-1 min-h-0 resize-none"
              />
              {/* Relationship badges */}
              {(enrollment?.relationship?.is_starred || enrollment?.relationship?.can_refer_me) && (
                <div className="flex items-center gap-2 mt-3 flex-shrink-0">
                  {enrollment?.relationship?.is_starred && (
                    <span className="text-xs text-amber-500 flex items-center gap-1">
                      <Star className="h-3 w-3 fill-current" /> Starred
                    </span>
                  )}
                  {enrollment?.relationship?.can_refer_me && (
                    <span className="text-xs text-green-500">Can refer</span>
                  )}
                </div>
              )}
              {/* Tags display */}
              {enrollment?.relationship?.tags && enrollment.relationship.tags.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-2 flex-shrink-0">
                  {enrollment.relationship.tags.map(tag => (
                    <span key={tag} className="text-xs bg-accent/20 text-accent-foreground px-2 py-0.5 rounded">
                      {tag}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </DialogContent>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setNotesModalOpen(false)}
            >
              Cancel
            </Button>
            {onUpdateRelationship && (
              <Button
                onClick={async () => {
                  await handleSaveNotes();
                  setNotesModalOpen(false);
                }}
                disabled={isSavingNotes || !notesChanged}
              >
                {isSavingNotes ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : null}
                Save
              </Button>
            )}
          </DialogFooter>
        </Dialog>

        {/* Sequence status */}
        <div className="p-4 bg-muted/30 rounded-lg space-y-3">
          <h4 className="text-sm font-medium text-foreground">Sequence Status</h4>

          <div className="flex items-center justify-between">
            <span className="text-sm text-muted-foreground">Status</span>
            <span className={cn('text-sm font-medium', statusConfig.color)}>
              {statusConfig.label}
            </span>
          </div>

          <div className="flex items-center justify-between">
            <span className="text-sm text-muted-foreground">Progress</span>
            <span className="text-sm text-foreground">
              Step {current_step} of {totalSteps}
            </span>
          </div>

          {/* Progress bar */}
          <div className="w-full bg-muted rounded-full h-1.5">
            <div
              className="bg-primary rounded-full h-1.5 transition-all"
              style={{ width: `${(current_step / totalSteps) * 100}%` }}
            />
          </div>

          {next_step_at && !isCompleted && (
            <div className="flex items-center gap-2 text-sm">
              <Clock className="h-4 w-4 text-muted-foreground" />
              <span className="text-muted-foreground">
                Next email: {formatDate(next_step_at)}
              </span>
            </div>
          )}

          {step_info?.email_type && (
            <div className="text-xs text-muted-foreground">
              Current: {step_info.email_type.replace(/_/g, ' ')}
            </div>
          )}

          {/* Actions */}
          <div className="flex flex-wrap gap-2 pt-2">
            {isSequenceDraft && isInProgress && (
              <p className="w-full text-xs text-muted-foreground mb-1">
                Start the sequence to generate drafts
              </p>
            )}
            {isInProgress && onRegenerateDraft && (
              <Button
                variant="default"
                size="sm"
                onClick={handleGenerateDraft}
                disabled={isUpdating || isSequenceDraft}
                title={isSequenceDraft ? 'Start the sequence first' : undefined}
              >
                {isUpdating ? (
                  <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                ) : (
                  <Sparkles className="h-4 w-4 mr-1.5" />
                )}
                Move to Needs Action
              </Button>
            )}
            {isPaused && (
              <Button
                variant="outline"
                size="sm"
                onClick={handleResume}
                disabled={isUpdating}
              >
                <Play className="h-4 w-4 mr-1" />
                Resume
              </Button>
            )}
            {isActive && (
              <Button
                variant="outline"
                size="sm"
                onClick={handlePause}
                disabled={isUpdating}
              >
                <Pause className="h-4 w-4 mr-1" />
                Pause
              </Button>
            )}
            <Button
              variant="ghost"
              size="sm"
              onClick={handleUnenroll}
              disabled={isUpdating}
              className="text-red-600 hover:text-red-700 hover:bg-red-50"
            >
              <UserMinus className="h-4 w-4 mr-1" />
              Remove
            </Button>
          </div>
        </div>

        {/* Draft preview if pending - clickable to open draft panel */}
        {status === 'draft_pending' && enrollment.draft_subject && (
          <button
            onClick={() => onReviewDraft?.(enrollment)}
            className={cn(
              'w-full text-left p-4 bg-muted rounded-lg border-l-2 border-l-amber-500 border border-border',
              'hover:bg-muted/80 hover:border-amber-500/50 transition-colors cursor-pointer'
            )}
          >
            <h4 className="text-sm font-medium text-foreground mb-1">
              Draft Ready for Review
            </h4>
            <p className="text-sm text-muted-foreground line-clamp-2">
              Subject: {enrollment.draft_subject}
            </p>
            <p className="text-xs text-amber-500 mt-2">Click to review and send →</p>
          </button>
        )}

        {/* Compose message button - show when enriched (with or without email) AND no draft pending */}
        {onCompose && contact.enriched_at && status !== 'draft_pending' && (
          <div className="pt-4 border-t border-border">
            <Button
              variant="default"
              size="sm"
              className="w-full"
              onClick={handleCompose}
            >
              <Send className="h-4 w-4 mr-2" />
              {contact.email ? 'Compose Message' : 'Compose for LinkedIn'}
            </Button>
          </div>
        )}

        {/* Email history placeholder */}
        <div>
          <h4 className="text-sm font-medium text-foreground mb-3">Email History</h4>
          <div className="space-y-2">
            {current_step > 1 ? (
              Array.from({ length: current_step - 1 }).map((_, i) => (
                <div
                  key={i}
                  className="flex items-center gap-3 text-sm text-muted-foreground"
                >
                  <div className="w-2 h-2 rounded-full bg-green-500" />
                  <span>Step {i + 1} sent</span>
                </div>
              ))
            ) : (
              <p className="text-sm text-muted-foreground">No emails sent yet</p>
            )}
          </div>
        </div>
      </div>
    </SlideOutPanel>
  );
}

function formatDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = date.getTime() - now.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Tomorrow';
  if (diffDays > 0 && diffDays < 7) return `In ${diffDays} days`;

  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}
