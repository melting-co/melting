import { useState, useCallback, useMemo, useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Loader2,
  AlertCircle,
  Plus,
  Trash2,
  Sparkles,
  Mail,
  Clock,
  Send,
  Check,
  Pause,
} from 'lucide-react';
import { Button, Badge } from '@/components/ui';
import { cn } from '@/lib/utils';
import { ConversationView, GmailRequiredModal } from '@/components/messaging';
import { CreateSequenceModal } from './CreateSequenceModal';
import {
  useContactOutreach,
  useGmailStatus,
  useSequences,
  useSequenceManagement,
  useAuthenticatedFetch,
  type UseCompanyOutreachResult,
} from '@/hooks';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedContact } from '@/types';

// Message format for ConversationView
interface ConversationMessage {
  id: string;
  direction: 'sent' | 'received';
  subject: string;
  body: string;
  timestamp: string;
  sequenceStep?: number;
  handled?: boolean;
  external_thread_id?: string;
  status?: string;
  isDraft?: boolean;
}

interface OutreachTabProps {
  companyId: string;
  companyOutreach: UseCompanyOutreachResult;
}

// Step status types
type StepStatus = 'sent' | 'draft' | 'awaiting' | 'paused' | 'pending' | 'replied';

// Get step status for a contact at a given step
function getStepStatus(contact: TrackedContact, stepNumber: number): StepStatus {
  const progress = contact.sequence_progress;
  const status = contact.tracking.status;

  if (!progress) return 'pending';

  const currentStep = progress.current_step;

  // If contact has replied, mark current step as replied
  if (status === 'responded') {
    if (stepNumber < currentStep) return 'sent';
    if (stepNumber === currentStep) return 'replied';
    return 'pending';
  }

  // Draft pending - current step has a draft ready
  if (status === 'draft_pending') {
    if (stepNumber < currentStep) return 'sent';
    if (stepNumber === currentStep) return 'draft';
    return 'pending';
  }

  // Awaiting response - email was sent, waiting for reply
  if (status === 'awaiting_response') {
    if (stepNumber < currentStep) return 'sent';
    if (stepNumber === currentStep) return 'awaiting';
    return 'pending';
  }

  // Enrolled but not started
  if (status === 'enrolled') {
    if (stepNumber === 1) return 'draft';
    return 'pending';
  }

  // Paused
  if (status === 'paused') {
    if (stepNumber < currentStep) return 'sent';
    if (stepNumber === currentStep) return 'paused';
    return 'pending';
  }

  return 'pending';
}

// Step status configuration
const stepConfig: Record<StepStatus, { dot: string; label: string; labelClass: string }> = {
  sent: { dot: 'bg-primary', label: 'Sent', labelClass: 'text-primary' },
  draft: { dot: 'bg-warning', label: 'Draft ready', labelClass: 'text-warning' },
  awaiting: { dot: 'bg-primary animate-pulse', label: 'Awaiting reply', labelClass: 'text-primary' },
  paused: { dot: 'bg-muted-foreground', label: 'Paused', labelClass: 'text-muted-foreground' },
  pending: { dot: 'bg-border', label: 'Pending', labelClass: 'text-muted-foreground' },
  replied: { dot: 'bg-success', label: 'Replied!', labelClass: 'text-success' },
};

export function OutreachTab({ companyId, companyOutreach }: OutreachTabProps) {
  const [selectedContactId, setSelectedContactId] = useState<string | null>(null);
  const [conversationContact, setConversationContact] = useState<TrackedContact | null>(null);
  const [showGmailRequired, setShowGmailRequired] = useState(false);
  const [showCreateSequence, setShowCreateSequence] = useState(false);

  // Fetch sequence for this company
  const {
    sequence,
    isLoading: isSequenceLoading,
    refetch: refetchSequence,
  } = useSequences(companyId);

  // Sequence management (for delete)
  const { deleteSequence, isDeleting } = useSequenceManagement(companyId, refetchSequence);

  // Outreach data from parent
  const { activeContacts, completedContacts, notEnrolledContacts, pendingDrafts, isLoading, error, refetch } =
    companyOutreach;

  // Gmail status check
  const { isConnected: isGmailConnected } = useGmailStatus();

  // Contact outreach actions
  const contactOutreach = useContactOutreach(selectedContactId ?? '', refetch);

  // Get authenticated fetch for direct API calls
  const authenticatedFetch = useAuthenticatedFetch();
  // Use ref to prevent useEffect re-runs when authenticatedFetch reference changes
  const authenticatedFetchRef = useRef(authenticatedFetch);
  authenticatedFetchRef.current = authenticatedFetch;

  // All enrolled contacts (active + completed)
  const enrolledContacts = useMemo(
    () => [...activeContacts, ...completedContacts],
    [activeContacts, completedContacts]
  );

  // Auto-open conversation modal when navigated from ContactsTab via ?contactId=
  const [searchParams, setSearchParams] = useSearchParams();
  const allContacts = useMemo(
    () => [...enrolledContacts, ...notEnrolledContacts],
    [enrolledContacts, notEnrolledContacts]
  );

  useEffect(() => {
    const contactId = searchParams.get('contactId');
    if (!contactId || allContacts.length === 0) return;

    const contact = allContacts.find(c => c.id === contactId);
    if (contact) {
      setConversationContact(contact);
      setSelectedContactId(contact.id);
      // Clear contactId from URL so it doesn't re-trigger
      setSearchParams({ tab: 'outreach' }, { replace: true });
    }
  }, [searchParams, allContacts, setSearchParams]);

  // Handle send with Gmail check
  const handleSend = useCallback(
    async (editedSubject?: string, editedBody?: string, attachResume?: boolean) => {
      if (!isGmailConnected) {
        setShowGmailRequired(true);
        return;
      }
      const success = await contactOutreach.sendDraft(editedSubject, editedBody, attachResume);
      if (success) {
        setConversationContact(null);
        setSelectedContactId(null);
      }
    },
    [isGmailConnected, contactOutreach]
  );

  // Handle skip
  const handleSkip = useCallback(async () => {
    const success = await contactOutreach.skipContact();
    if (success) {
      setConversationContact(null);
      setSelectedContactId(null);
      refetch();
    }
  }, [contactOutreach, refetch]);

  // Handle pause
  const handlePause = useCallback(async () => {
    const success = await contactOutreach.pauseSequence();
    if (success) {
      setConversationContact(null);
      setSelectedContactId(null);
      refetch();
    }
  }, [contactOutreach, refetch]);

  // Handle resume
  const handleResume = useCallback(async () => {
    const success = await contactOutreach.resumeSequence();
    if (success) {
      setConversationContact(null);
      setSelectedContactId(null);
      refetch();
    }
  }, [contactOutreach, refetch]);

  // Handle save draft
  const handleSaveDraft = useCallback(
    async (subject: string, body: string) => {
      await contactOutreach.saveDraft({ subject, body });
    },
    [contactOutreach]
  );

  // Handle delete draft
  const [deletingDraftId, setDeletingDraftId] = useState<string | null>(null);
  const handleDeleteDraft = useCallback(
    async (draftId: string) => {
      setDeletingDraftId(draftId);
      try {
        await authenticatedFetch(API_ENDPOINTS.OUTREACH.DELETE_DRAFT(draftId), {
          method: 'DELETE',
        });
        // Remove from local state and refetch to update pendingDrafts
        setConversationMessages((prev) => prev.filter((m) => m.id !== draftId));
        refetch();
      } catch (err) {
        console.error('Failed to delete draft:', err);
      } finally {
        setDeletingDraftId(null);
      }
    },
    [authenticatedFetch, refetch]
  );

  // Fetch messages for conversation view
  const [conversationMessages, setConversationMessages] = useState<ConversationMessage[]>([]);
  const [_isLoadingMessages, setIsLoadingMessages] = useState(false);

  useEffect(() => {
    if (!conversationContact) {
      setConversationMessages([]);
      return;
    }

    const fetchMessages = async () => {
      setIsLoadingMessages(true);
      try {
        const response = await authenticatedFetchRef.current<{ status: string; data?: any[] }>(
          `${API_ENDPOINTS.OUTREACH.CONVERSATIONS}?contact_id=${conversationContact.id}`
        );

        if (response.status === 'success' && response.data) {
          const messages = response.data.map(
            (m: any): ConversationMessage => ({
              id: m.id,
              direction: m.direction === 'inbound' ? 'received' : 'sent',
              subject: m.subject ?? '',
              body: m.body ?? '',
              timestamp: m.sent_at ?? m.created_at,
              sequenceStep: m.sequence_step,
              handled: !!m.replied_at,
              external_thread_id: m.external_thread_id,
              status: m.status,
              isDraft: m.status === 'draft',
            })
          );
          messages.sort(
            (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
          );
          setConversationMessages(messages);
        }
      } catch (err) {
        console.error('Failed to fetch messages:', err);
      } finally {
        setIsLoadingMessages(false);
      }
    };

    fetchMessages();
  }, [conversationContact]);

  // Loading state
  if (isLoading) {
    return (
      <div className="glass-card p-12 text-center">
        <Loader2 className="h-6 w-6 animate-spin mx-auto text-muted-foreground mb-2" />
        <p className="text-secondary-foreground text-sm">Loading outreach data...</p>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="glass-card border-error/30 bg-error/10 p-12 text-center">
        <AlertCircle className="h-6 w-6 mx-auto text-error mb-2" />
        <p className="text-error font-medium mb-2">Failed to load outreach</p>
        <p className="text-secondary-foreground text-sm mb-4">{error}</p>
        <Button size="sm" variant="secondary" onClick={refetch}>
          Try Again
        </Button>
      </div>
    );
  }

  // Handle delete sequence
  const handleDeleteSequence = async () => {
    if (!sequence) return;
    if (
      !confirm(
        'Are you sure you want to delete this sequence? Enrolled contacts will be unenrolled.'
      )
    ) {
      return;
    }
    await deleteSequence(sequence.id);
  };

  // Empty state - no sequence exists
  if (!sequence && !isSequenceLoading) {
    return (
      <>
        <div className="glass-card p-12 text-center">
          <Mail className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
          <p className="text-foreground font-medium mb-2">No sequence created</p>
          <p className="text-secondary-foreground text-sm mb-4">
            Create a sequence to start automated outreach to contacts at this company.
          </p>
          <Button onClick={() => setShowCreateSequence(true)}>
            <Plus className="h-4 w-4 mr-2" />
            Create Sequence
          </Button>
        </div>

        <CreateSequenceModal
          open={showCreateSequence}
          onClose={() => setShowCreateSequence(false)}
          companyId={companyId}
          onSuccess={refetchSequence}
        />
      </>
    );
  }

  // Get step labels and timings from sequence
  const steps = sequence?.steps || [];
  const stepLabels = steps.map((s) => s.description || `Step ${s.step_number}`);
  const stepTimings = steps.map((_, i) => {
    const totalDays = steps.slice(0, i + 1).reduce((sum, step) => sum + step.delay_days, 0);
    return `Day ${totalDays || 1}`;
  });
  const totalSteps = steps.length || 3;

  return (
    <div className="space-y-5">
      {/* Sequence header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-primary/20 flex items-center justify-center">
            <Mail className="w-5 h-5 text-primary" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-base font-semibold text-foreground">
                {sequence?.name || `${totalSteps}-Step Sequence`}
              </h3>
              <Badge
                variant={sequence?.status === 'active' ? 'success' : 'secondary'}
                className="text-xs"
              >
                {sequence?.status || 'active'}
              </Badge>
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">
              {enrolledContacts.length} enrolled
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleDeleteSequence}
            disabled={isDeleting}
            className="p-2 rounded-lg hover:bg-elevated text-muted-foreground hover:text-error transition-colors disabled:opacity-50"
            title="Delete sequence"
          >
            {isDeleting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Trash2 className="h-4 w-4" />
            )}
          </button>
        </div>
      </div>

      {/* Sequence Timeline Grid */}
      <div className="glass-card overflow-hidden">
        {/* Column headers */}
        <div
          className="grid border-b border-border"
          style={{ gridTemplateColumns: `200px repeat(${totalSteps}, 1fr)` }}
        >
          <div className="p-3 border-r border-border">
            <p className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase">
              Contact
            </p>
          </div>
          {stepLabels.map((label, i) => (
            <div
              key={i}
              className="p-3 text-center border-r border-border last:border-0"
            >
              <p className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase">
                {label}
              </p>
              <p className="text-[10px] text-muted-foreground">{stepTimings[i]}</p>
            </div>
          ))}
        </div>

        {/* Contact rows */}
        {enrolledContacts.length > 0 ? (
          enrolledContacts.map((contact, i) => (
            <motion.div
              key={contact.id}
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.04 }}
              className="grid border-b border-border/50 last:border-0 hover:bg-secondary/20 transition-colors cursor-pointer"
              style={{ gridTemplateColumns: `200px repeat(${totalSteps}, 1fr)` }}
              onClick={() => {
                setConversationContact(contact);
                setSelectedContactId(contact.id);
              }}
            >
              {/* Contact info */}
              <div className="p-3 border-r border-border flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-full bg-primary/15 flex items-center justify-center text-xs font-medium text-primary shrink-0">
                  {contact.first_name?.[0]}
                  {contact.last_name?.[0]}
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium text-foreground truncate">
                    {contact.first_name} {contact.last_name}
                  </p>
                  <p className="text-[11px] text-muted-foreground truncate">{contact.title}</p>
                </div>
              </div>

              {/* Step cells */}
              {Array.from({ length: totalSteps }).map((_, stepIdx) => {
                const stepNumber = stepIdx + 1;
                const status = getStepStatus(contact, stepNumber);
                const config = stepConfig[status];
                const isLastStep = stepIdx === totalSteps - 1;

                return (
                  <div
                    key={stepNumber}
                    className="p-3 flex flex-col items-center justify-center gap-1.5 border-r border-border/50 last:border-0 relative"
                  >
                    {/* Connector line */}
                    {!isLastStep && (
                      <div
                        className={cn(
                          'absolute right-0 top-1/2 w-full h-px',
                          status === 'sent' || status === 'draft' || status === 'awaiting'
                            ? 'bg-primary/30'
                            : 'bg-border'
                        )}
                        style={{ zIndex: 0 }}
                      />
                    )}

                    {/* Status dot */}
                    <div
                      className={cn(
                        'w-3.5 h-3.5 rounded-full relative z-10',
                        config.dot,
                        status === 'sent' && 'ring-2 ring-primary/20',
                        status === 'replied' && 'ring-2 ring-success/20'
                      )}
                    >
                      {(status === 'sent' || status === 'replied') && (
                        <Check className="w-2.5 h-2.5 text-white absolute inset-0 m-auto" />
                      )}
                    </div>

                    {/* Status label */}
                    <span className={cn('text-[10px] font-medium relative z-10', config.labelClass)}>
                      {config.label}
                    </span>

                    {/* Action buttons */}
                    {status === 'draft' && (
                      <Button
                        size="sm"
                        className="h-6 text-[10px] px-2 relative z-10"
                        onClick={(e) => {
                          e.stopPropagation();
                          setConversationContact(contact);
                          setSelectedContactId(contact.id);
                        }}
                      >
                        Review
                      </Button>
                    )}
                    {status === 'paused' && (
                      <span className="text-[10px] text-muted-foreground relative z-10 flex items-center gap-0.5">
                        <Pause className="w-2.5 h-2.5" /> paused
                      </span>
                    )}
                    {status === 'awaiting' && (
                      <span className="text-[10px] text-muted-foreground relative z-10 flex items-center gap-0.5">
                        <Clock className="w-2.5 h-2.5" /> waiting
                      </span>
                    )}
                  </div>
                );
              })}
            </motion.div>
          ))
        ) : (
          <div className="p-8 text-center">
            <Send className="w-8 h-8 text-muted-foreground mx-auto mb-3" />
            <p className="text-sm text-muted-foreground">No contacts enrolled in this sequence</p>
            <p className="text-xs text-muted-foreground mt-1 mb-4">
              Add contacts from the Contacts tab to get started.
            </p>
            <Button size="sm" variant="secondary">
              <Plus className="w-3.5 h-3.5 mr-1.5" /> Enroll Contacts
            </Button>
          </div>
        )}
      </div>

      {/* Not Enrolled Contacts */}
      {notEnrolledContacts.length > 0 && (
        <div className="glass-card p-4">
          <div className="flex items-center justify-between mb-3">
            <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase">
              Not Enrolled <span className="text-foreground">{notEnrolledContacts.length}</span>
            </h4>
            <Button size="sm" variant="ghost" className="text-xs text-muted-foreground h-7">
              <Plus className="w-3 h-3 mr-1" /> Enroll All
            </Button>
          </div>
          <div className="space-y-1.5">
            {notEnrolledContacts.map((contact, i) => (
              <motion.div
                key={contact.id}
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.03 }}
                className="flex items-center justify-between py-2 px-1 rounded hover:bg-secondary/30 transition-colors cursor-pointer"
                onClick={() => {
                  setConversationContact(contact);
                  setSelectedContactId(contact.id);
                }}
              >
                <div className="flex items-center gap-2.5">
                  <div className="w-7 h-7 rounded-full bg-secondary flex items-center justify-center text-[10px] font-medium text-muted-foreground">
                    {contact.first_name?.[0]}{contact.last_name?.[0]}
                  </div>
                  <div>
                    <p className="text-sm text-foreground flex items-center gap-1.5">
                      {contact.first_name} {contact.last_name}
                      {contact.tracking.warmth !== 'cold' && (
                        <Badge
                          variant={contact.tracking.warmth === 'hot' ? 'error' : 'success'}
                          className="text-[9px] px-1 py-0 h-3.5"
                        >
                          {contact.tracking.warmth}
                        </Badge>
                      )}
                    </p>
                    <p className="text-[10px] text-muted-foreground">{contact.title}</p>
                  </div>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  className="h-6 text-[10px] px-2"
                  onClick={(e) => e.stopPropagation()}
                >
                  <Plus className="w-3 h-3 mr-0.5" /> Enroll
                </Button>
              </motion.div>
            ))}
          </div>
        </div>
      )}

      {/* AI tip */}
      <div className="rounded-lg border border-primary/20 bg-primary/10 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Let Melting handle outreach</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            Tell your AI assistant:{' '}
            <span className="text-primary">
              "Review and send all pending drafts for this company"
            </span>{' '}
            — Melting will review each draft, personalize them, and send on your behalf via Gmail.
          </p>
        </div>
      </div>

      {/* Conversation View */}
      {(() => {
        const currentPendingDraft = conversationContact
          ? pendingDrafts.find(d => d.contact_id === conversationContact.id)
          : null;
        // Filter out the pendingDraft from messages to avoid showing it twice
        const filteredMessages = currentPendingDraft
          ? conversationMessages.filter(m => m.id !== currentPendingDraft.id)
          : conversationMessages;
        return (
          <ConversationView
            open={conversationContact !== null}
            onClose={() => {
              setConversationContact(null);
              setSelectedContactId(null);
            }}
            contact={conversationContact}
            messages={filteredMessages}
            pendingDraft={currentPendingDraft}
            onSendDraft={handleSend}
            onSaveDraft={handleSaveDraft}
            onDeleteDraft={handleDeleteDraft}
            onSkip={handleSkip}
            onPause={handlePause}
            onResume={handleResume}
            isSending={contactOutreach.isSending}
            isSaving={contactOutreach.isSavingDraft}
            isSkipping={contactOutreach.isUpdatingSequence}
            isPausing={contactOutreach.isUpdatingSequence}
            isResuming={contactOutreach.isUpdatingSequence}
            deletingDraftId={deletingDraftId}
            error={contactOutreach.error}
          />
        );
      })()}

      {/* Gmail Required Modal */}
      <GmailRequiredModal
        open={showGmailRequired}
        onClose={() => setShowGmailRequired(false)}
      />

      {/* Create Sequence Modal */}
      <CreateSequenceModal
        open={showCreateSequence}
        onClose={() => setShowCreateSequence(false)}
        companyId={companyId}
        onSuccess={refetchSequence}
      />
    </div>
  );
}
