import { useState, useMemo } from 'react';
import { Plus } from 'lucide-react';
import { Button, Input } from '@/components/ui';
import { cn } from '@/lib/utils';
import { mockTrackedContacts, mockPendingDrafts } from '@/mocks/contacts';
import { ContactDetailPanel } from './ContactDetailPanel';
import { DraftReviewPanel, ConversationView } from '@/components/messaging';
import type { TrackedContact, PendingDraft } from '@/types';

interface ContactsTabProps {
  companyId: string;
}

function EngagementDots({ status }: { status: TrackedContact['tracking']['status'] }) {
  // Map status to engagement level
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
}: {
  progress: TrackedContact['sequence_progress'];
}) {
  if (!progress) return null;

  return (
    <div className="flex items-center gap-1.5 text-xs">
      {Array.from({ length: progress.total_steps }).map((_, i) => {
        const stepNum = i + 1;
        const isComplete = stepNum < progress.current_step;
        const isCurrent = stepNum === progress.current_step;
        const isPending = stepNum > progress.current_step;

        return (
          <div key={i} className="flex items-center">
            <div
              className={cn(
                'w-4 h-4 rounded-full flex items-center justify-center text-[10px] font-medium',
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

export function ContactsTab({ companyId }: ContactsTabProps) {
  const [filter, setFilter] = useState('');
  const [selectedContact, setSelectedContact] = useState<TrackedContact | null>(null);
  const [selectedDraft, setSelectedDraft] = useState<PendingDraft | null>(null);
  const [conversationContact, setConversationContact] = useState<TrackedContact | null>(null);

  // Get contacts for this company
  const { enrolledContacts, suggestedContacts } = useMemo(() => {
    const companyContacts = mockTrackedContacts.filter(
      (c) => c.company_id === companyId
    );
    const enrolled = companyContacts.filter((c) => c.tracking.is_enrolled);
    const suggested = companyContacts.filter((c) => !c.tracking.is_enrolled);
    return { enrolledContacts: enrolled, suggestedContacts: suggested };
  }, [companyId]);

  const filteredEnrolled = useMemo(() => {
    if (!filter) return enrolledContacts;
    const lowerFilter = filter.toLowerCase();
    return enrolledContacts.filter(
      (c) =>
        c.first_name.toLowerCase().includes(lowerFilter) ||
        c.last_name.toLowerCase().includes(lowerFilter) ||
        c.title?.toLowerCase().includes(lowerFilter)
    );
  }, [enrolledContacts, filter]);

  const filteredSuggested = useMemo(() => {
    if (!filter) return suggestedContacts;
    const lowerFilter = filter.toLowerCase();
    return suggestedContacts.filter(
      (c) =>
        c.first_name.toLowerCase().includes(lowerFilter) ||
        c.last_name.toLowerCase().includes(lowerFilter) ||
        c.title?.toLowerCase().includes(lowerFilter)
    );
  }, [suggestedContacts, filter]);

  if (enrolledContacts.length === 0 && suggestedContacts.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <p className="text-primary font-medium mb-2">No contacts found yet</p>
        <p className="text-secondary text-sm mb-4">
          Click "Find Contacts" to discover people at this company.
        </p>
        <Button>Find Contacts</Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Filter and find more */}
      <div className="flex items-center gap-3">
        <Input
          placeholder="Filter contacts..."
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="flex-1"
        />
        <Button variant="secondary" size="sm">
          <Plus className="h-4 w-4 mr-2" />
          Find More
        </Button>
      </div>

      {/* Enrolled contacts */}
      {filteredEnrolled.length > 0 && (
        <section>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
            Enrolled
            <span className="ml-2 text-muted">{filteredEnrolled.length}</span>
          </h3>
          <div className="space-y-3">
            {filteredEnrolled.map((contact) => (
              <EnrolledContactCard
                key={contact.id}
                contact={contact}
                onClick={() => setSelectedContact(contact)}
                onReviewDraft={() => {
                  const draft = mockPendingDrafts.find(d => d.contact_id === contact.id);
                  if (draft) {
                    setSelectedDraft(draft);
                  }
                }}
                onViewConversation={() => setConversationContact(contact)}
              />
            ))}
          </div>
        </section>
      )}

      {/* Suggested contacts */}
      {filteredSuggested.length > 0 && (
        <section>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
            Suggested
          </h3>
          <div className="space-y-2">
            {filteredSuggested.map((contact) => (
              <SuggestedContactRow
                key={contact.id}
                contact={contact}
                onClick={() => setSelectedContact(contact)}
              />
            ))}
          </div>
          <button className="mt-4 text-sm text-accent hover:text-accent-hover">
            Show 151 more
          </button>
        </section>
      )}

      {/* Contact Detail Panel */}
      <ContactDetailPanel
        contact={selectedContact}
        open={selectedContact !== null}
        onClose={() => setSelectedContact(null)}
        onReviewDraft={() => {
          if (selectedContact) {
            const draft = mockPendingDrafts.find(d => d.contact_id === selectedContact.id);
            if (draft) {
              setSelectedContact(null); // Close detail panel
              setSelectedDraft(draft);  // Open draft review
            }
          }
        }}
        onViewConversation={() => {
          if (selectedContact) {
            setSelectedContact(null); // Close detail panel
            setConversationContact(selectedContact); // Open conversation
          }
        }}
      />

      {/* Draft Review Panel */}
      <DraftReviewPanel
        open={selectedDraft !== null}
        onClose={() => setSelectedDraft(null)}
        draft={selectedDraft}
        onSend={() => {
          // TODO: Send the draft via API
          setSelectedDraft(null);
        }}
        onSkip={() => {
          // TODO: Skip contact via API
          setSelectedDraft(null);
        }}
        onPause={() => {
          // TODO: Pause sequence via API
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

interface EnrolledContactCardProps {
  contact: TrackedContact;
  onClick: () => void;
  onReviewDraft?: () => void;
  onViewConversation?: () => void;
}

function EnrolledContactCard({ contact, onClick, onReviewDraft, onViewConversation }: EnrolledContactCardProps) {
  const getStatusText = () => {
    switch (contact.tracking.status) {
      case 'draft_pending':
        return 'Draft ready';
      case 'awaiting_response':
        return `Sent - Awaiting reply`;
      case 'responded':
        return 'Replied!';
      default:
        return 'In sequence';
    }
  };

  return (
    <div
      onClick={onClick}
      className="rounded-lg border border-border bg-surface p-4 hover:bg-elevated transition-colors cursor-pointer"
    >
      <div className="flex items-start justify-between mb-3">
        <div>
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-medium text-primary">
              {contact.first_name} {contact.last_name}
            </h4>
            <EngagementDots status={contact.tracking.status} />
          </div>
          <p className="text-xs text-secondary mt-0.5">
            {contact.title}
            {contact.department && `, ${contact.department}`}
          </p>
        </div>
      </div>

      {contact.sequence_progress && (
        <div className="mb-3">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-muted">
              {contact.sequence_progress.sequence_name}
            </span>
            <SequenceProgress progress={contact.sequence_progress} />
          </div>
          <p className="text-xs text-secondary">{getStatusText()}</p>
        </div>
      )}

      <div className="flex items-center gap-2">
        {contact.tracking.status === 'draft_pending' && (
          <Button size="sm" onClick={(e) => {
            e.stopPropagation();
            onReviewDraft?.();
          }}>
            Review Draft
          </Button>
        )}
        {contact.tracking.status === 'responded' && (
          <Button size="sm" variant="secondary" onClick={(e) => {
            e.stopPropagation();
            onViewConversation?.();
          }}>
            View Conversation
          </Button>
        )}
        {contact.tracking.status === 'awaiting_response' && (
          <>
            <Button size="sm" variant="ghost" onClick={(e) => e.stopPropagation()}>
              Skip
            </Button>
            <Button size="sm" variant="ghost" onClick={(e) => e.stopPropagation()}>
              Pause
            </Button>
          </>
        )}
      </div>
    </div>
  );
}

interface SuggestedContactRowProps {
  contact: TrackedContact;
  onClick: () => void;
}

function SuggestedContactRow({ contact, onClick }: SuggestedContactRowProps) {
  return (
    <div
      onClick={onClick}
      className="flex items-center justify-between p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors group cursor-pointer"
    >
      <div>
        <h4 className="text-sm font-medium text-primary">
          {contact.first_name} {contact.last_name}
        </h4>
        <p className="text-xs text-secondary mt-0.5">{contact.title}</p>
      </div>
      <Button
        size="sm"
        variant="secondary"
        onClick={(e) => e.stopPropagation()}
        className="opacity-0 group-hover:opacity-100 transition-opacity"
      >
        Enroll
      </Button>
    </div>
  );
}
