import { useState, useMemo } from 'react';
import { ArrowDownLeft, ArrowUpRight } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import { mockTrackedContacts, mockMessageHistory, mockPendingDrafts } from '@/mocks/contacts';
import { DraftReviewPanel, ConversationView } from '@/components/messaging';
import type { TrackedContact, PendingDraft } from '@/types';
import type { MessageHistoryItem } from '@/mocks/contacts';

interface OutreachTabProps {
  companyId: string;
}

function EngagementDots({ status }: { status: TrackedContact['tracking']['status'] }) {
  const filled =
    status === 'responded' || status === 'converted'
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

export function OutreachTab({ companyId }: OutreachTabProps) {
  const [selectedDraft, setSelectedDraft] = useState<PendingDraft | null>(null);
  const [conversationContact, setConversationContact] = useState<TrackedContact | null>(null);

  // Get contacts for this company
  const { activeContacts, completedContacts } = useMemo(() => {
    const companyContacts = mockTrackedContacts.filter(
      (c) => c.company_id === companyId
    );
    const active = companyContacts.filter(
      (c) =>
        c.tracking.is_enrolled &&
        c.tracking.status !== 'responded' &&
        c.tracking.status !== 'converted'
    );
    const completed = companyContacts.filter(
      (c) =>
        c.tracking.status === 'responded' || c.tracking.status === 'converted'
    );
    return { activeContacts: active, completedContacts: completed };
  }, [companyId]);

  // Get message history for this company's contacts
  const messageHistory = useMemo(() => {
    const contactIds = mockTrackedContacts
      .filter((c) => c.company_id === companyId)
      .map((c) => c.id);
    return mockMessageHistory.filter((m) => contactIds.includes(m.contact_id));
  }, [companyId]);

  if (activeContacts.length === 0 && completedContacts.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <p className="text-primary font-medium mb-2">No active outreach</p>
        <p className="text-secondary text-sm mb-4">
          Enroll contacts in a sequence to start outreach.
        </p>
        <p className="text-muted text-xs">Go to Contacts tab to enroll someone.</p>
      </div>
    );
  }

  return (
    <div className="space-y-8">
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
                onReviewDraft={() => {
                  const draft = mockPendingDrafts.find(d => d.contact_id === contact.id);
                  if (draft) {
                    setSelectedDraft(draft);
                  }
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
                onViewConversation={() => setConversationContact(contact)}
              />
            ))}
          </div>
        </section>
      )}

      {/* Message history */}
      {messageHistory.length > 0 && (
        <section>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
            Message History
            <span className="ml-2 text-muted">{messageHistory.length}</span>
          </h3>
          <div className="space-y-2">
            {messageHistory.map((message) => (
              <MessageRow key={message.id} message={message} />
            ))}
          </div>
        </section>
      )}

      {/* Draft Review Panel */}
      <DraftReviewPanel
        open={selectedDraft !== null}
        onClose={() => setSelectedDraft(null)}
        draft={selectedDraft}
        onSend={() => {
          setSelectedDraft(null);
        }}
        onSkip={() => {
          setSelectedDraft(null);
        }}
        onPause={() => {
          setSelectedDraft(null);
        }}
        onRegenerate={() => {
          // TODO: Regenerate draft via API
        }}
      />

      {/* Conversation View */}
      <ConversationView
        open={conversationContact !== null}
        onClose={() => setConversationContact(null)}
        contact={conversationContact}
        onSendReply={(body) => {
          // TODO: Send reply via API
          console.log('Sending reply:', body);
        }}
      />
    </div>
  );
}

interface ActiveSequenceCardProps {
  contact: TrackedContact;
  onReviewDraft?: () => void;
}

function ActiveSequenceCard({ contact, onReviewDraft }: ActiveSequenceCardProps) {
  const getStatusText = () => {
    switch (contact.tracking.status) {
      case 'draft_pending':
        return 'Step 1 draft ready';
      case 'awaiting_response':
        return `Step ${contact.sequence_progress?.current_step} sent - No reply`;
      default:
        return 'In progress';
    }
  };

  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start justify-between mb-4">
        <div>
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-medium text-primary">
              {contact.first_name} {contact.last_name}
            </h4>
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
          <Button size="sm" onClick={onReviewDraft}>Review Draft</Button>
        )}
        {contact.tracking.status === 'awaiting_response' && (
          <>
            <Button size="sm" variant="ghost">
              Skip
            </Button>
            <Button size="sm" variant="ghost">
              Pause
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
            <h4 className="text-sm font-medium text-primary">
              {contact.first_name} {contact.last_name}
            </h4>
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

function MessageRow({ message }: { message: MessageHistoryItem }) {
  const date = new Date(message.date);
  const formattedDate = date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  });

  return (
    <div className="flex items-center gap-4 p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors cursor-pointer">
      <span className="text-xs text-muted w-14">{formattedDate}</span>
      <span className="text-sm text-primary w-32 truncate">
        {message.contact_name}
      </span>
      <span
        className={cn(
          'flex items-center gap-1 text-xs w-20',
          message.direction === 'inbound' ? 'text-success' : 'text-secondary'
        )}
      >
        {message.direction === 'inbound' ? (
          <>
            <ArrowDownLeft className="h-3 w-3" />
            Inbound
          </>
        ) : (
          <>
            <ArrowUpRight className="h-3 w-3" />
            Outbound
          </>
        )}
      </span>
      <span className="flex-1 text-sm text-secondary truncate">{message.preview}</span>
    </div>
  );
}
