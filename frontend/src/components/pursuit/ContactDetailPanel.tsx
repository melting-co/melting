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
  MailOpen,
  AlertCircle,
} from 'lucide-react';
import { useConversation } from '@/hooks/useConversation';
import type { Message } from '@/types/message';
import { SlideOutPanel } from '@/components/common/SlideOutPanel';
import { Dialog, DialogHeader, DialogTitle, DialogContent, DialogFooter } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import type { SequenceEnrollment, EnrollmentStatus, SequenceStatus, ContactRelationship, DraftResponse } from '@/types/pursuit';
import type { TrackedCompany } from '@/types/company';

interface StudioContext {
  contact?: {
    first_name: string;
    last_name: string;
    email: string;
    title?: string;
  };
  company?: {
    name: string;
    domain?: string;
  };
}

interface ContactDetailPanelProps {
  open: boolean;
  enrollment: SequenceEnrollment | null;
  sequenceStatus?: SequenceStatus;
  companyId?: string;
  company?: TrackedCompany;
  onClose: () => void;
  onPause: (enrollmentId: string) => Promise<void>;
  onResume: (enrollmentId: string) => Promise<void>;
  onUnenroll: (enrollmentId: string) => Promise<void>;
  onEnrich?: (contactId: string) => Promise<void>;
  isEnriching?: boolean;
  onRegenerateDraft?: (enrollmentId: string) => Promise<void>;
  onUpdateRelationship?: (contactId: string, data: Partial<ContactRelationship>) => Promise<void>;
  // Draft functionality
  getDraft?: (enrollmentId: string) => Promise<DraftResponse>;
  updateDraft?: (enrollmentId: string, subject: string, body: string) => Promise<void>;
  sendDraft?: (enrollmentId: string) => Promise<void>;
  // Studio integration
  onOpenStudio?: (params: {
    contactId: string;
    companyId: string;
    jobId?: string;
    context?: StudioContext;
  }) => void;
}

const statusLabels: Record<EnrollmentStatus, { label: string; color: string }> = {
  active: { label: 'Ready for Draft', color: 'text-amber-600' },
  draft_pending: { label: 'Draft Ready', color: 'text-amber-600' },
  awaiting_response: { label: 'Awaiting Response', color: 'text-blue-600' },
  paused: { label: 'Paused', color: 'text-gray-500' },
  engaged: { label: 'Replied', color: 'text-green-600' },
  exhausted: { label: 'Exhausted', color: 'text-gray-500' },
  bounced: { label: 'Bounced', color: 'text-red-600' },
  error: { label: 'Error', color: 'text-red-600' },
};

export function ContactDetailPanel({
  open,
  enrollment,
  sequenceStatus,
  companyId,
  company,
  onClose,
  onPause,
  onResume,
  onUnenroll,
  onEnrich,
  isEnriching,
  onRegenerateDraft,
  onUpdateRelationship,
  getDraft,
  updateDraft,
  sendDraft,
  onOpenStudio,
}: ContactDetailPanelProps) {
  const [isUpdating, setIsUpdating] = useState(false);
  const [notes, setNotes] = useState('');
  const [isSavingNotes, setIsSavingNotes] = useState(false);
  const [notesModalOpen, setNotesModalOpen] = useState(false);
  const [messagesModalOpen, setMessagesModalOpen] = useState(false);

  // Draft state
  const [draftSubject, setDraftSubject] = useState('');
  const [draftBody, setDraftBody] = useState('');
  const [isDraftLoading, setIsDraftLoading] = useState(false);
  const [isDraftSending, setIsDraftSending] = useState(false);
  const [isDraftDirty, setIsDraftDirty] = useState(false);
  const [draftError, setDraftError] = useState<string | null>(null);

  // Fetch message history for this contact
  const contactId = open && enrollment ? enrollment.contact_id : null;
  const { messages, isLoading: isLoadingMessages, refetch: refetchMessages } = useConversation(contactId);

  // Sync notes state when enrollment changes
  useEffect(() => {
    setNotes(enrollment?.relationship?.notes || '');
  }, [enrollment?.relationship?.notes, enrollment?.id]);

  // Load draft when enrollment changes and status is draft_pending
  useEffect(() => {
    if (open && enrollment?.status === 'draft_pending' && getDraft) {
      loadDraft();
    } else {
      // Reset draft state when not draft_pending
      setDraftSubject('');
      setDraftBody('');
      setDraftError(null);
    }
  }, [enrollment?.id, enrollment?.status, open]);

  const loadDraft = async () => {
    if (!enrollment || !getDraft) return;

    setIsDraftLoading(true);
    setDraftError(null);

    try {
      const data = await getDraft(enrollment.id);
      setDraftSubject(data.draft.subject);
      setDraftBody(data.draft.body);
      setIsDraftDirty(false);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to load draft';
      setDraftError(message);
    } finally {
      setIsDraftLoading(false);
    }
  };

  const handleSaveDraft = async () => {
    if (!enrollment || !updateDraft || !isDraftDirty) return;

    try {
      await updateDraft(enrollment.id, draftSubject, draftBody);
      setIsDraftDirty(false);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to save draft';
      setDraftError(message);
    }
  };

  const handleSendDraft = async () => {
    if (!enrollment || !sendDraft) return;

    setIsDraftSending(true);
    setDraftError(null);

    try {
      // Save any pending changes first
      if (isDraftDirty && updateDraft) {
        await updateDraft(enrollment.id, draftSubject, draftBody);
      }
      await sendDraft(enrollment.id);
      // Refetch messages to show the sent message
      await refetchMessages();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to send email';
      setDraftError(message);
    } finally {
      setIsDraftSending(false);
    }
  };

  if (!enrollment) return null;

  const { contact, status, current_step, next_step_at, step_info } = enrollment;
  const totalSteps = step_info?.total_steps || 4;
  const isAwaitingFinalResponse = current_step > totalSteps;
  const displayStep = isAwaitingFinalResponse ? totalSteps : current_step;
  const statusConfig = statusLabels[status];
  const hasEmail = !!contact?.email;
  const isEnriched = !!contact?.enriched_at;
  const wordCount = draftBody.split(/\s+/).filter(Boolean).length;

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

  const handleOpenStudio = () => {
    if (!enrollment || !contact || !companyId || !onOpenStudio) return;

    onOpenStudio({
      contactId: contact.id,
      companyId,
      context: {
        contact: {
          first_name: contact.first_name,
          last_name: contact.last_name,
          email: contact.email || '',
          title: contact.title,
        },
        company: company ? {
          name: company.name,
          domain: company.domain,
        } : undefined,
      },
    });
  };

  const notesChanged = notes !== (enrollment?.relationship?.notes || '');

  const isPaused = status === 'paused';
  const needsDraftGeneration = status === 'active' || status === 'awaiting_response';
  const isActive = status === 'active' || status === 'draft_pending' || status === 'awaiting_response';
  const isExited = status === 'exhausted' || status === 'engaged';
  const isDraftPending = status === 'draft_pending';
  const isSequenceDraft = sequenceStatus === 'draft';

  return (
    <SlideOutPanel open={open} onClose={onClose} title="Contact Details" width="lg">
      <div className="flex flex-col h-full">
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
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

          {/* Notes row */}
          <button
            type="button"
            onClick={() => setNotesModalOpen(true)}
            className="w-full p-3 bg-muted/30 rounded-lg hover:bg-muted/50 transition-colors text-left"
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
              <p className="mt-1 text-xs text-muted-foreground line-clamp-1 pl-6">
                {enrollment.relationship.notes}
              </p>
            )}
          </button>

          {/* Message History row */}
          <button
            type="button"
            onClick={() => setMessagesModalOpen(true)}
            className="w-full p-3 bg-muted/30 rounded-lg hover:bg-muted/50 transition-colors text-left"
          >
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-sm font-medium text-foreground">
                <Mail className="h-4 w-4" />
                Message History
                {messages.length > 0 && (
                  <span className="text-xs text-muted-foreground">
                    ({messages.length})
                  </span>
                )}
              </span>
              <ChevronRight className="h-4 w-4 text-muted-foreground" />
            </div>
            {isLoadingMessages ? (
              <p className="mt-1 text-xs text-muted-foreground pl-6">Loading...</p>
            ) : messages.length > 0 ? (
              <p className="mt-1 text-xs text-muted-foreground line-clamp-1 pl-6">
                Last: {messages[messages.length - 1]?.subject || 'No subject'}
              </p>
            ) : (
              <p className="mt-1 text-xs text-muted-foreground pl-6">No messages yet</p>
            )}
          </button>

          {/* Sequence status */}
          <div className="p-3 bg-muted/30 rounded-lg space-y-2">
            <h4 className="text-sm font-medium text-foreground">Sequence Status</h4>

            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">Status</span>
              <span className={cn('font-medium', statusConfig.color)}>
                {statusConfig.label}
              </span>
            </div>

            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">Progress</span>
              <span className="text-foreground">
                {isAwaitingFinalResponse
                  ? `All ${totalSteps} steps sent`
                  : `Step ${displayStep} of ${totalSteps}`}
              </span>
            </div>

            {/* Progress bar */}
            <div className="w-full bg-muted rounded-full h-1.5">
              <div
                className={cn(
                  "rounded-full h-1.5 transition-all",
                  isAwaitingFinalResponse ? "bg-green-500" : "bg-primary"
                )}
                style={{ width: `${Math.min((displayStep / totalSteps) * 100, 100)}%` }}
              />
            </div>

            {next_step_at && !isExited && (
              <div className="flex items-center gap-2 text-sm">
                <Clock className="h-4 w-4 text-muted-foreground" />
                <span className="text-muted-foreground">
                  {isAwaitingFinalResponse
                    ? `Awaiting response until ${formatDate(next_step_at)}`
                    : `Next email: ${formatDate(next_step_at)}`}
                </span>
              </div>
            )}

            {/* Actions */}
            <div className="flex flex-wrap gap-2 pt-1">
              {isAwaitingFinalResponse && (
                <p className="w-full text-xs text-muted-foreground">
                  All steps sent. Waiting for response or expiration.
                </p>
              )}
              {isSequenceDraft && needsDraftGeneration && !isAwaitingFinalResponse && (
                <p className="w-full text-xs text-muted-foreground">
                  Start the sequence to generate drafts
                </p>
              )}
              {needsDraftGeneration && onRegenerateDraft && !isAwaitingFinalResponse && (
                <Button
                  variant="secondary"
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
                  Generate Draft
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

          {/* Draft Editor - shown when status is draft_pending */}
          {isDraftPending && (
            <div className="border-t border-border pt-4 space-y-3">
              <div className="flex items-center justify-between">
                <h4 className="text-sm font-medium text-foreground">Draft Email</h4>
                {step_info && (
                  <span className="text-xs text-muted-foreground">
                    Step {step_info.step_number} of {step_info.total_steps}
                  </span>
                )}
              </div>

              {/* Email status warning if no email */}
              {!hasEmail && (
                <div className="flex items-center gap-2 p-2 bg-amber-950/20 rounded-lg border border-amber-800/50">
                  <AlertCircle className="h-4 w-4 text-amber-500" />
                  <span className="text-xs text-amber-500">
                    {isEnriched
                      ? 'No email found - use LinkedIn to reach out'
                      : 'Enrich contact to get email address'}
                  </span>
                  {!isEnriched && onEnrich && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={handleEnrich}
                      disabled={isEnriching}
                      className="h-6 text-xs px-2 ml-auto"
                    >
                      {isEnriching ? (
                        <Loader2 className="h-3 w-3 animate-spin" />
                      ) : (
                        <Sparkles className="h-3 w-3" />
                      )}
                    </Button>
                  )}
                </div>
              )}

              {isDraftLoading ? (
                <div className="flex items-center justify-center py-8">
                  <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
                </div>
              ) : draftError ? (
                <div className="text-center py-4">
                  <p className="text-sm text-red-500 mb-2">{draftError}</p>
                  {onRegenerateDraft ? (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={async () => {
                        setDraftError(null);
                        setIsDraftLoading(true);
                        try {
                          await onRegenerateDraft(enrollment.id);
                          // After regenerating, try loading again
                          await loadDraft();
                        } catch (err) {
                          const message = err instanceof Error ? err.message : 'Failed to generate draft';
                          setDraftError(message);
                          setIsDraftLoading(false);
                        }
                      }}
                    >
                      <Sparkles className="h-4 w-4 mr-1.5" />
                      Generate Draft
                    </Button>
                  ) : (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={loadDraft}
                    >
                      Retry
                    </Button>
                  )}
                </div>
              ) : (
                <>
                  {/* Studio tip banner */}
                  {onOpenStudio && isEnriched && (
                    <div className="flex items-center gap-2 p-2 rounded-md bg-accent/10 border border-accent/20 text-xs">
                      <Sparkles className="h-3.5 w-3.5 text-accent flex-shrink-0" />
                      <span className="text-secondary">
                        Want to refine this draft? <button onClick={handleOpenStudio} className="text-accent hover:underline font-medium cursor-pointer">Open Studio</button> for AI-powered editing.
                      </span>
                    </div>
                  )}

                  {/* Subject */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="block text-xs font-medium text-muted-foreground">
                        Subject
                      </label>
                      {onOpenStudio && isEnriched && (
                        <button
                          onClick={handleOpenStudio}
                          className="text-muted-foreground hover:text-accent transition-colors"
                          title="Edit in Studio"
                        >
                          <Sparkles className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                    <input
                      type="text"
                      value={draftSubject}
                      onChange={(e) => {
                        setDraftSubject(e.target.value);
                        setIsDraftDirty(true);
                      }}
                      className={cn(
                        'w-full px-3 py-2 text-sm rounded-md',
                        'bg-background border border-border',
                        'focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary'
                      )}
                    />
                  </div>

                  {/* Body */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="block text-xs font-medium text-muted-foreground">
                        Body
                      </label>
                      {onOpenStudio && isEnriched && (
                        <button
                          onClick={handleOpenStudio}
                          className="text-muted-foreground hover:text-accent transition-colors"
                          title="Edit in Studio"
                        >
                          <Sparkles className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                    <textarea
                      value={draftBody}
                      onChange={(e) => {
                        setDraftBody(e.target.value);
                        setIsDraftDirty(true);
                      }}
                      rows={8}
                      className={cn(
                        'w-full px-3 py-2 text-sm rounded-md resize-none',
                        'bg-background border border-border',
                        'focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary',
                        'font-mono'
                      )}
                    />
                    <div className="flex items-center justify-between mt-1">
                      <span className="text-xs text-muted-foreground">{wordCount} words</span>
                      {isDraftDirty && (
                        <button
                          onClick={handleSaveDraft}
                          className="text-xs text-primary hover:underline"
                        >
                          Save changes
                        </button>
                      )}
                    </div>
                  </div>
                </>
              )}
            </div>
          )}
        </div>

        {/* Footer with send button - only show when draft_pending */}
        {isDraftPending && !isDraftLoading && !draftError && (
          <div className="px-4 py-3 border-t border-border bg-muted/30 flex items-center justify-between">
            {/* LinkedIn fallback */}
            {isEnriched && !hasEmail && contact?.linkedin_url && (
              <button
                onClick={() => {
                  navigator.clipboard.writeText(draftBody);
                  window.open(contact.linkedin_url, '_blank');
                }}
                className="inline-flex items-center gap-1.5 text-xs text-primary hover:underline"
              >
                <Linkedin className="h-4 w-4" />
                Copy & send on LinkedIn
              </button>
            )}
            {(!isEnriched || hasEmail || !contact?.linkedin_url) && <div />}

            <Button
              variant="default"
              size="sm"
              onClick={handleSendDraft}
              disabled={isDraftSending || !draftSubject || !draftBody || !hasEmail}
            >
              {isDraftSending ? (
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
              ) : (
                <Send className="h-4 w-4 mr-1.5" />
              )}
              Send Email
            </Button>
          </div>
        )}

        {/* Notes Modal */}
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
            <Button variant="outline" onClick={() => setNotesModalOpen(false)}>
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

        {/* Messages Modal */}
        <Dialog open={messagesModalOpen} onClose={() => setMessagesModalOpen(false)} position="left">
          <DialogHeader onClose={() => setMessagesModalOpen(false)}>
            <DialogTitle>Messages with {contact.first_name} {contact.last_name}</DialogTitle>
          </DialogHeader>
          <DialogContent>
            <div className="flex flex-col h-[calc(100vh-200px)] overflow-y-auto">
              {isLoadingMessages ? (
                <div className="flex items-center justify-center py-8">
                  <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
                </div>
              ) : messages.length === 0 ? (
                <p className="text-sm text-muted-foreground py-4 text-center">No messages yet</p>
              ) : (
                <div className="space-y-4">
                  {messages.map((message) => (
                    <MessageCard key={message.id} message={message} />
                  ))}
                </div>
              )}
            </div>
          </DialogContent>
        </Dialog>
      </div>
    </SlideOutPanel>
  );
}

// Message card component for the modal
function MessageCard({ message }: { message: Message }) {
  const isSent = message.direction === 'sent';
  const isDraft = message.status === 'draft';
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
        'rounded-lg border p-4',
        isDraft
          ? 'bg-amber-950/20 border-amber-800/50 border-l-4 border-l-amber-500'
          : isSent
            ? 'bg-blue-950/20 border-blue-800/50 border-l-4 border-l-blue-500'
            : 'bg-green-950/20 border-green-800/50 border-l-4 border-l-green-500'
      )}
    >
      <div className="flex items-center gap-2 mb-2">
        {isDraft ? (
          <FileText className="h-4 w-4 text-amber-400" />
        ) : isSent ? (
          <Mail className="h-4 w-4 text-blue-400" />
        ) : (
          <MailOpen className="h-4 w-4 text-green-400" />
        )}
        <span
          className={cn(
            'text-xs font-medium uppercase tracking-wide',
            isDraft ? 'text-amber-300' : isSent ? 'text-blue-300' : 'text-green-300'
          )}
        >
          {isDraft ? 'Draft' : isSent ? 'You' : message.from_name || 'Contact'}
        </span>
        <span className="text-xs text-muted-foreground">{formattedTime}</span>
      </div>

      {message.subject && (
        <div className="mb-2">
          <span className="text-sm font-medium text-foreground">
            {message.subject}
          </span>
        </div>
      )}

      <div className="text-sm text-foreground whitespace-pre-wrap break-words">
        {message.body_text}
      </div>
    </div>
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
