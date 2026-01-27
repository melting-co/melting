import { useState, useCallback, useMemo, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, AlertCircle, Plus, Users, Trash2 } from 'lucide-react';
import { Button, Badge } from '@/components/ui';
import { cn } from '@/lib/utils';
import { DraftReviewPanel, ConversationView, GmailRequiredModal } from '@/components/messaging';
import { CreateSequenceModal } from './CreateSequenceModal';
import { useContactOutreach, useGmailStatus, useSequences, useSequenceManagement, useAuthenticatedFetch, type UseCompanyOutreachResult } from '@/hooks';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedContact, PendingDraft } from '@/types';

// Message format for ConversationView
interface ConversationMessage {
  id: string;
  direction: 'sent' | 'received';
  subject: string;
  body: string;
  timestamp: string;
  sequenceStep?: number;
  handled?: boolean;
  gmail_thread_id?: string;
}

interface OutreachTabProps {
  companyId: string;
  companyOutreach: UseCompanyOutreachResult;
}

function EngagementDots({ status }: { status: TrackedContact['tracking']['status'] }) {
  const filled =
    status === 'responded' || status === 'exhausted'
      ? 3
      : status === 'awaiting_response' || status === 'draft_pending'
        ? 2
        : status === 'enrolled'
          ? 1
          : 0;

  return (
    <span className="text-secondary font-mono text-xs tracking-tight">
      {Array.from({ length: 3 }).map((_, i) => (
        <span key={i} className={i < filled ? 'text-accent' : 'text-muted'}>
          {i < filled ? '*' : '.'}
        </span>
      ))}
    </span>
  );
}

function SequenceProgress({
  progress,
  status,
}: {
  progress: TrackedContact['sequence_progress'];
  status: TrackedContact['tracking']['status'];
}) {
  if (!progress) return null;

  return (
    <div className="flex items-center gap-1.5">
      {Array.from({ length: progress.total_steps }).map((_, i) => {
        const stepNum = i + 1;
        const isComplete = stepNum < progress.current_step;
        const isCurrent = stepNum === progress.current_step;
        const isPending = stepNum > progress.current_step;
        const isReplied = status === 'responded' && isCurrent;

        return (
          <div key={i} className="flex items-center">
            <div
              className={cn(
                'w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-medium',
                isComplete && 'bg-accent text-white',
                isCurrent && !isReplied && 'border-2 border-accent text-accent',
                isReplied && 'bg-success text-white',
                isPending && 'border border-border text-muted'
              )}
            >
              {isComplete ? '✓' : isReplied ? 'R' : stepNum}
            </div>
            {i < progress.total_steps - 1 && (
              <div
                className={cn(
                  'w-6 h-0.5 mx-0.5',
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

export function OutreachTab({ companyId, companyOutreach }: OutreachTabProps) {
  const [selectedDraft, setSelectedDraft] = useState<PendingDraft | null>(null);
  const [selectedContactId, setSelectedContactId] = useState<string | null>(null);
  const [conversationContact, setConversationContact] = useState<TrackedContact | null>(null);
  const [showGmailRequired, setShowGmailRequired] = useState(false);
  const [showCreateSequence, setShowCreateSequence] = useState(false);
  const [isSavingDraft, setIsSavingDraft] = useState(false);

  // Fetch sequence for this company
  const {
    sequence,
    isLoading: isSequenceLoading,
    refetch: refetchSequence,
  } = useSequences(companyId);

  // Sequence management (for delete)
  const { deleteSequence, isDeleting } = useSequenceManagement(companyId, refetchSequence);

  // Outreach data from parent (hoisted to avoid duplicate API calls)
  const {
    activeContacts,
    completedContacts,
    pendingDrafts,
    isLoading,
    error,
    refetch,
  } = companyOutreach;

  // Gmail status check
  const { isConnected: isGmailConnected } = useGmailStatus();

  // Contact outreach actions (for the selected contact - used in modals)
  const contactOutreach = useContactOutreach(selectedContactId ?? '', refetch);

  // Handle draft review
  const handleReviewDraft = useCallback((contact: TrackedContact) => {
    const draft = pendingDrafts.find(d => d.contact_id === contact.id);
    if (draft) {
      setSelectedDraft(draft);
      setSelectedContactId(contact.id);
    }
  }, [pendingDrafts]);

  // Handle send with Gmail check (used from modal, selectedContactId is already set)
  const handleSend = useCallback(async (editedSubject?: string, editedBody?: string, attachResume?: boolean) => {
    if (!isGmailConnected) {
      setShowGmailRequired(true);
      return;
    }
    const success = await contactOutreach.approveDraft(editedSubject, editedBody, attachResume);
    if (success) {
      setSelectedDraft(null);
      setSelectedContactId(null);
    }
  }, [isGmailConnected, contactOutreach]);

  // Handle skip (used from modal)
  const handleSkip = useCallback(async () => {
    const success = await contactOutreach.skipContact();
    if (success) {
      setSelectedDraft(null);
      setSelectedContactId(null);
    }
  }, [contactOutreach]);

  // Handle pause (used from modal)
  const handlePause = useCallback(async () => {
    const success = await contactOutreach.pauseSequence();
    if (success) {
      setSelectedDraft(null);
      setSelectedContactId(null);
      refetch();
    }
  }, [contactOutreach, refetch]);

  // Get authenticated fetch for direct API calls
  const authenticatedFetch = useAuthenticatedFetch();

  // Handle save draft (used from modal)
  const handleSaveDraft = useCallback(async (editedSubject: string, editedBody: string) => {
    if (!selectedDraft) return;
    setIsSavingDraft(true);
    try {
      await authenticatedFetch(API_ENDPOINTS.OUTREACH.UPDATE_DRAFT(selectedDraft.id), {
        method: 'PATCH',
        body: { subject: editedSubject, body: editedBody },
      });
      // Update the local draft state with saved values
      setSelectedDraft({ ...selectedDraft, subject: editedSubject, body: editedBody });
      refetch();
    } catch (err) {
      console.error('Failed to save draft:', err);
    } finally {
      setIsSavingDraft(false);
    }
  }, [selectedDraft, authenticatedFetch, refetch]);

  // Direct action handlers for cards (contactId passed directly, bypasses hook state issue)
  const handleCardSkip = useCallback(async (contactId: string) => {
    try {
      await authenticatedFetch(API_ENDPOINTS.TRACKING_CONTACTS.UNENROLL(contactId), {
        method: 'POST',
      });
      refetch();
    } catch (err) {
      console.error('Failed to skip contact:', err);
    }
  }, [authenticatedFetch, refetch]);

  const handleCardPause = useCallback(async (contactId: string) => {
    try {
      await authenticatedFetch(API_ENDPOINTS.TRACKING_CONTACTS.PAUSE(contactId), {
        method: 'POST',
      });
      refetch();
    } catch (err) {
      console.error('Failed to pause sequence:', err);
    }
  }, [authenticatedFetch, refetch]);

  const handleCardResume = useCallback(async (contactId: string) => {
    try {
      await authenticatedFetch(API_ENDPOINTS.TRACKING_CONTACTS.RESUME(contactId), {
        method: 'POST',
      });
      refetch();
    } catch (err) {
      console.error('Failed to resume sequence:', err);
    }
  }, [authenticatedFetch, refetch]);

  // Fetch messages on-demand for the selected contact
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
        const response = await authenticatedFetch<{ status: string; data?: any[] }>(
          `${API_ENDPOINTS.OUTREACH.CONVERSATIONS}?contact_id=${conversationContact.id}`
        );

        if (response.status === 'success' && response.data) {
          const messages = response.data.map((m: any): ConversationMessage => ({
            id: m.id,
            direction: m.direction === 'inbound' ? 'received' : 'sent',
            subject: m.subject ?? '',
            body: m.body ?? '',
            timestamp: m.sent_at ?? m.created_at,
            sequenceStep: m.sequence_step,
            handled: !!m.replied_at,
            gmail_thread_id: m.gmail_thread_id,
          }));
          // Sort chronologically (oldest first) for conversation view
          messages.sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());
          setConversationMessages(messages);
        }
      } catch (err) {
        console.error('Failed to fetch messages:', err);
      } finally {
        setIsLoadingMessages(false);
      }
    };

    fetchMessages();
  }, [conversationContact, authenticatedFetch]);

  // Get the thread ID from the most recent message (for replies)
  const conversationThreadId = useMemo(() => {
    const lastMessageWithThread = [...conversationMessages].reverse().find(m => m.gmail_thread_id);
    return lastMessageWithThread?.gmail_thread_id;
  }, [conversationMessages]);

  // Handle send reply (uses thread ID for threading)
  const handleSendReply = useCallback(async (body: string) => {
    if (!isGmailConnected) {
      setShowGmailRequired(true);
      return;
    }
    if (!conversationContact) return;

    // Get subject from last message or default
    const lastMessage = conversationMessages[conversationMessages.length - 1];
    const subject = lastMessage?.subject
      ? (lastMessage.subject.startsWith('Re:') ? lastMessage.subject : `Re: ${lastMessage.subject}`)
      : `Re: Conversation with ${conversationContact.first_name}`;

    const success = await contactOutreach.sendEmail({
      subject,
      body,
      gmail_thread_id: conversationThreadId,
    });
    if (success) {
      refetch();
    }
  }, [isGmailConnected, conversationContact, contactOutreach, refetch, conversationMessages, conversationThreadId]);

  // Loading state
  if (isLoading) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <Loader2 className="h-6 w-6 animate-spin mx-auto text-muted mb-2" />
        <p className="text-secondary text-sm">Loading outreach data...</p>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="rounded-lg border border-error/20 bg-error/5 p-12 text-center">
        <AlertCircle className="h-6 w-6 mx-auto text-error mb-2" />
        <p className="text-error font-medium mb-2">Failed to load outreach</p>
        <p className="text-secondary text-sm mb-4">{error}</p>
        <Button size="sm" variant="secondary" onClick={refetch}>
          Try Again
        </Button>
      </div>
    );
  }

  // Handle delete sequence
  const handleDeleteSequence = async () => {
    if (!sequence) return;
    if (!confirm('Are you sure you want to delete this sequence? Enrolled contacts will be unenrolled.')) {
      return;
    }
    await deleteSequence(sequence.id);
  };

  // Empty state - no sequence exists
  if (!sequence && !isSequenceLoading) {
    return (
      <>
        <div className="rounded-lg border border-border bg-surface p-12 text-center">
          <p className="text-primary font-medium mb-2">No sequence created</p>
          <p className="text-secondary text-sm mb-4">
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

  // Empty state - sequence exists but no contacts enrolled
  if (activeContacts.length === 0 && completedContacts.length === 0) {
    return (
      <>
        {/* Sequence Card */}
        {sequence && (
          <SequenceCard
            sequence={sequence}
            onDelete={handleDeleteSequence}
            isDeleting={isDeleting}
          />
        )}

        <div className="rounded-lg border border-border bg-surface p-12 text-center mt-6">
          <p className="text-primary font-medium mb-2">No contacts enrolled</p>
          <p className="text-secondary text-sm mb-4">
            Go to the Contacts tab to enroll someone in this sequence.
          </p>
          <p className="text-muted text-xs">Enrolled contacts will appear here.</p>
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

  return (
    <div className="space-y-8">
      {/* Sequence Card */}
      {sequence && (
        <SequenceCard
          sequence={sequence}
          onDelete={handleDeleteSequence}
          isDeleting={isDeleting}
        />
      )}

      {/* Active sequences */}
      {activeContacts.length > 0 && (
        <section>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
            Active Sequences
            <span className="ml-2 text-muted">{activeContacts.length}</span>
          </h3>
          <div className="space-y-4">
            {activeContacts.map((contact) => (
              <ActiveSequenceCard
                key={contact.id}
                contact={contact}
                onReviewDraft={() => handleReviewDraft(contact)}
                onSkip={() => handleCardSkip(contact.id)}
                onPause={() => handleCardPause(contact.id)}
                onResume={() => handleCardResume(contact.id)}
                onViewConversation={() => {
                  setConversationContact(contact);
                  setSelectedContactId(contact.id);
                }}
              />
            ))}
          </div>
        </section>
      )}

      {/* Completed */}
      {completedContacts.length > 0 && (
        <section>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
            Completed
            <span className="ml-2 text-muted">{completedContacts.length}</span>
          </h3>
          <div className="space-y-4">
            {completedContacts.map((contact) => (
              <CompletedSequenceCard
                key={contact.id}
                contact={contact}
                onViewConversation={() => {
                  setConversationContact(contact);
                  setSelectedContactId(contact.id);
                }}
              />
            ))}
          </div>
        </section>
      )}


      {/* Draft Review Panel */}
      <DraftReviewPanel
        open={selectedDraft !== null}
        onClose={() => {
          setSelectedDraft(null);
          setSelectedContactId(null);
        }}
        draft={selectedDraft}
        onSend={handleSend}
        onSave={handleSaveDraft}
        onSkip={handleSkip}
        onPause={handlePause}
        isSending={contactOutreach.isSending}
        isSaving={isSavingDraft}
        isSkipping={contactOutreach.isUpdatingSequence}
        isPausing={contactOutreach.isUpdatingSequence}
        error={contactOutreach.error}
      />

      {/* Conversation View */}
      <ConversationView
        open={conversationContact !== null}
        onClose={() => setConversationContact(null)}
        contact={conversationContact}
        messages={conversationMessages}
        onSendReply={handleSendReply}
        isSending={contactOutreach.isSending}
      />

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

interface ActiveSequenceCardProps {
  contact: TrackedContact;
  onReviewDraft?: () => void;
  onSkip?: () => void;
  onPause?: () => void;
  onResume?: () => void;
  onViewConversation?: () => void;
}

function ActiveSequenceCard({ contact, onReviewDraft, onSkip, onPause, onResume, onViewConversation }: ActiveSequenceCardProps) {
  const getStatusText = () => {
    switch (contact.tracking.status) {
      case 'draft_pending':
        return `Step ${contact.sequence_progress?.current_step ?? 1} draft ready`;
      case 'awaiting_response':
        return `Step ${contact.sequence_progress?.current_step} sent - No reply`;
      case 'paused':
        return 'Sequence paused';
      default:
        return 'In progress';
    }
  };

  const isPaused = contact.tracking.status === 'paused';

  return (
    <div className={cn(
      "rounded-lg border bg-surface p-4",
      isPaused ? "border-warning/30 bg-warning/5" : "border-border"
    )}>
      <div className="flex items-start justify-between mb-4">
        <div>
          <div className="flex items-center gap-2">
            <Link
              to={`/contacts/${contact.id}`}
              className="text-sm font-medium text-primary hover:text-accent transition-colors"
            >
              {contact.first_name} {contact.last_name}
            </Link>
            <EngagementDots status={contact.tracking.status} />
            {isPaused && (
              <Badge variant="warning">Paused</Badge>
            )}
          </div>
          <p className="text-xs text-secondary mt-0.5">{contact.title}</p>
        </div>
      </div>

      {contact.sequence_progress && (
        <div className="mb-4">
          <div className="flex items-center gap-3 mb-2">
            <SequenceProgress
              progress={contact.sequence_progress}
              status={contact.tracking.status}
            />
            <span className="text-xs text-muted">
              {contact.sequence_progress.sequence_name}
            </span>
          </div>
          <p className="text-sm text-secondary">{getStatusText()}</p>
          {contact.tracking.status === 'awaiting_response' && (
            <p className="text-xs text-muted mt-1">
              Step {(contact.sequence_progress?.current_step || 0) + 1} scheduled Jan 6
            </p>
          )}
        </div>
      )}

      <div className="flex items-center gap-2">
        {contact.tracking.status === 'draft_pending' && (
          <>
            <Button size="sm" onClick={onReviewDraft}>Review Draft</Button>
            <Button size="sm" variant="ghost" onClick={onPause}>
              Pause
            </Button>
          </>
        )}
        {contact.tracking.status === 'awaiting_response' && (
          <>
            <Button size="sm" variant="secondary" onClick={onViewConversation}>
              View Thread
            </Button>
            <Button size="sm" variant="ghost" onClick={onSkip}>
              Skip
            </Button>
            <Button size="sm" variant="ghost" onClick={onPause}>
              Pause
            </Button>
          </>
        )}
        {isPaused && (
          <>
            <Button size="sm" onClick={onResume}>
              Resume
            </Button>
            <Button size="sm" variant="secondary" onClick={onViewConversation}>
              View Thread
            </Button>
            <Button size="sm" variant="ghost" onClick={onSkip}>
              Remove
            </Button>
          </>
        )}
      </div>
    </div>
  );
}

interface CompletedSequenceCardProps {
  contact: TrackedContact;
  onViewConversation?: () => void;
}

function CompletedSequenceCard({ contact, onViewConversation }: CompletedSequenceCardProps) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start justify-between mb-4">
        <div>
          <div className="flex items-center gap-2">
            <Link
              to={`/contacts/${contact.id}`}
              className="text-sm font-medium text-primary hover:text-accent transition-colors"
            >
              {contact.first_name} {contact.last_name}
            </Link>
            <EngagementDots status={contact.tracking.status} />
          </div>
          <p className="text-xs text-secondary mt-0.5">{contact.title}</p>
        </div>
      </div>

      {contact.sequence_progress && (
        <div className="mb-4">
          <div className="flex items-center gap-3 mb-2">
            <SequenceProgress
              progress={contact.sequence_progress}
              status={contact.tracking.status}
            />
            <span className="text-xs text-success font-medium">
              Replied after Step {contact.sequence_progress.current_step}!
            </span>
          </div>
          <p className="text-sm text-secondary italic">
            "Thanks for reaching out, I'd be happy to chat..."
          </p>
        </div>
      )}

      <Button size="sm" variant="secondary" onClick={onViewConversation}>
        View Conversation
      </Button>
    </div>
  );
}

// Sequence Card Component
interface SequenceCardProps {
  sequence: {
    id: string;
    name: string;
    status: string;
    steps: { step_number: number; delay_days: number; description: string }[];
    enrolled_count: number;
    completed_count: number;
    responded_count: number;
  };
  onDelete: () => void;
  isDeleting: boolean;
}

function SequenceCard({ sequence, onDelete, isDeleting }: SequenceCardProps) {
  const totalDays = sequence.steps.reduce((sum, step) => sum + step.delay_days, 0);

  const getStatusVariant = (status: string): 'default' | 'success' | 'warning' | 'secondary' => {
    switch (status) {
      case 'active':
        return 'success';
      case 'paused':
        return 'warning';
      case 'draft':
        return 'secondary';
      default:
        return 'default';
    }
  };

  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start justify-between mb-3">
        <div>
          <div className="flex items-center gap-2">
            <h4 className="font-medium text-primary">{sequence.name}</h4>
            <Badge variant={getStatusVariant(sequence.status)}>
              {sequence.status}
            </Badge>
          </div>
          <p className="text-sm text-secondary mt-1">
            {sequence.steps.length} steps &middot; {totalDays} days total
          </p>
        </div>
        <button
          onClick={onDelete}
          disabled={isDeleting}
          className="p-1.5 rounded hover:bg-elevated text-muted hover:text-error transition-colors disabled:opacity-50"
          title="Delete sequence"
        >
          {isDeleting ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Trash2 className="h-4 w-4" />
          )}
        </button>
      </div>

      {/* Stats */}
      <div className="flex items-center gap-6 text-sm">
        <div className="flex items-center gap-1.5">
          <Users className="h-4 w-4 text-muted" />
          <span className="text-secondary">
            <span className="font-medium text-primary">{sequence.enrolled_count}</span> enrolled
          </span>
        </div>
        <div>
          <span className="text-secondary">
            <span className="font-medium text-primary">{sequence.responded_count}</span> replied
          </span>
        </div>
        <div>
          <span className="text-secondary">
            <span className="font-medium text-primary">{sequence.completed_count}</span> completed
          </span>
        </div>
      </div>

      {/* Steps Preview */}
      <div className="mt-4 flex items-center gap-1">
        {sequence.steps.map((step, i) => (
          <div key={step.step_number} className="flex items-center">
            <div
              className="w-6 h-6 rounded-full bg-accent/10 flex items-center justify-center text-xs font-medium text-accent"
              title={step.description}
            >
              {step.step_number}
            </div>
            {i < sequence.steps.length - 1 && (
              <div className="w-4 h-0.5 bg-border mx-0.5" />
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

