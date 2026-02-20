/**
 * Full-page checklist view.
 *
 * Shows all actionable items for today (no limit), with:
 * - Progress indicator
 * - Local storage for checked state (daily reset)
 * - Same modal handlers as DashboardPage
 */

import { useState, useCallback, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Clock, CheckCircle2, Loader2 } from 'lucide-react';
<<<<<<< HEAD
import { useChecklist, useAuthenticatedFetch, useContactOutreach } from '@/hooks';
import type { ChecklistItem as ChecklistItemType } from '@/hooks';
import { ChecklistItem, ApplicationReviewModal } from '@/components/dashboard';
import { JobDetailModal } from '@/components/pipeline';
import { ConversationView } from '@/components/messaging';
=======
import { useChecklist, useAuthenticatedFetch, useContactOutreach, useTrackJob, useTrackContact } from '@/hooks';
import type { ChecklistItem as ChecklistItemType, ChecklistItemType as ItemType } from '@/hooks';
import { ChecklistItem, ApplicationReviewModal } from '@/components/dashboard';
import { JobDetailModal } from '@/components/pipeline';
import { ConversationView } from '@/components/messaging';
import { useToast } from '@/contexts/ToastContext';
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedJob, TrackedContact, PendingDraft } from '@/types';

// Message format for ConversationView
interface ConversationMessage {
  id: string;
  direction: 'sent' | 'received';
  subject: string;
  body: string;
  timestamp: string;
  sequenceStep?: number;
}

// =============================================================================
// Utils
// =============================================================================

function getTodayKey(): string {
  return `melting_checklist_${new Date().toISOString().split('T')[0]}`;
}

function getStoredChecked(): string[] {
  try {
    const stored = localStorage.getItem(getTodayKey());
    return stored ? JSON.parse(stored) : [];
  } catch {
    return [];
  }
}

function setStoredChecked(checked: string[]): void {
  localStorage.setItem(getTodayKey(), JSON.stringify(checked));
}

// =============================================================================
// Component
// =============================================================================

export function ChecklistPage() {
  const { items, isLoading, refetch } = useChecklist();
  const [checked, setChecked] = useState<string[]>(getStoredChecked);
  const authenticatedFetch = useAuthenticatedFetch();
<<<<<<< HEAD
=======
  const { untrackJob } = useTrackJob();
  const { untrackContact } = useTrackContact();
  const { toast } = useToast();
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f

  // Modal state
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);
  const [selectedContact, setSelectedContact] = useState<TrackedContact | null>(null);
  const [selectedReviewItem, setSelectedReviewItem] = useState<ChecklistItemType | null>(null);
  const [contactMessages, setContactMessages] = useState<ConversationMessage[]>([]);
  const [contactDraft, setContactDraft] = useState<PendingDraft | null>(null);
  const [isLoadingModal, setIsLoadingModal] = useState(false);

  // Contact outreach actions (for conversation modal)
  const contactOutreach = useContactOutreach(selectedContact?.id ?? '', () => {
    refetch();
  });

  // Sync checked state to localStorage
  useEffect(() => {
    setStoredChecked(checked);
  }, [checked]);

  // Expose refetch for other components
  useEffect(() => {
    (window as unknown as { refetchChecklist?: () => Promise<void> }).refetchChecklist = refetch;
    return () => {
      delete (window as unknown as { refetchChecklist?: () => Promise<void> }).refetchChecklist;
    };
  }, [refetch]);

  const handleToggle = (itemId: string) => {
    setChecked((prev) =>
      prev.includes(itemId)
        ? prev.filter((id) => id !== itemId)
        : [...prev, itemId]
    );
  };

<<<<<<< HEAD
=======
  const handleRemove = useCallback(async (item: ChecklistItemType) => {
    const type = item.type as ItemType;

    if (type === 'apply' || type === 'review' || type === 'interview') {
      const jobId = item.metadata.job_id as string;
      const success = await untrackJob(jobId);
      if (success) await refetch();
      else toast({ title: 'Failed to untrack job', variant: 'error' });
    } else if (type === 'respond' || type === 'email') {
      const contactId = item.metadata.contact_id as string;
      const success = await untrackContact(contactId);
      if (success) await refetch();
      else toast({ title: 'Failed to untrack contact', variant: 'error' });
    }
  }, [untrackJob, untrackContact, refetch, toast]);

>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
  // Fetch job data and open modal
  const openJobModal = useCallback(
    async (jobId: string) => {
      setIsLoadingModal(true);
      try {
        const response = await authenticatedFetch<{ status: string; data: TrackedJob }>(
          API_ENDPOINTS.TRACKING_JOBS.GET(jobId)
        );
        if (response.status === 'success' && response.data) {
          setSelectedJob(response.data);
        }
      } catch (err) {
        console.error('Failed to fetch job:', err);
      } finally {
        setIsLoadingModal(false);
      }
    },
    [authenticatedFetch]
  );

  // Fetch contact data and open conversation modal
  const openConversationModal = useCallback(
    async (contactId: string) => {
      setIsLoadingModal(true);
      try {
        const contactResponse = await authenticatedFetch<{ status: string; data: TrackedContact }>(
          API_ENDPOINTS.TRACKING_CONTACTS.GET(contactId)
        );

        if (contactResponse.status === 'success' && contactResponse.data) {
          setSelectedContact(contactResponse.data);

          try {
            const threadsResponse = await authenticatedFetch<{ status: string; data: { messages: ConversationMessage[]; draft: PendingDraft | null } }>(
              API_ENDPOINTS.TRACKING_CONTACTS.THREADS(contactId)
            );
            if (threadsResponse.status === 'success' && threadsResponse.data) {
              setContactMessages(threadsResponse.data.messages ?? []);
              setContactDraft(threadsResponse.data.draft ?? null);
            }
          } catch {
            setContactMessages([]);
            setContactDraft(null);
          }
        }
      } catch (err) {
        console.error('Failed to fetch contact:', err);
      } finally {
        setIsLoadingModal(false);
      }
    },
    [authenticatedFetch]
  );

  // Checklist item click handler
  const handleItemClick = useCallback(
    async (item: ChecklistItemType) => {
      const jobId = item.metadata?.job_id as string | undefined;
      const contactId = item.metadata?.contact_id as string | undefined;

      switch (item.type) {
        case 'respond':
        case 'email':
          if (contactId) {
            await openConversationModal(contactId);
          }
          break;

        case 'review':
          setSelectedReviewItem(item);
          break;

        case 'interview':
        case 'apply':
          if (jobId) {
            await openJobModal(jobId);
          }
          break;
      }
    },
    [openJobModal, openConversationModal]
  );

  // Handle conversation actions
  const handleSendDraft = useCallback(
    async (editedSubject?: string, editedBody?: string, attachResume?: boolean) => {
      await contactOutreach.approveDraft(editedSubject, editedBody, attachResume);
      setSelectedContact(null);
      setContactMessages([]);
      setContactDraft(null);
    },
    [contactOutreach]
  );

  const handleSkip = useCallback(async () => {
    await contactOutreach.skipContact();
    setSelectedContact(null);
  }, [contactOutreach]);

  const handlePause = useCallback(async () => {
    await contactOutreach.pauseSequence();
    setSelectedContact(null);
  }, [contactOutreach]);

  const handleSaveDraft = useCallback(
    async (subject: string, body: string) => {
      await contactOutreach.saveDraft({ subject, body });
      if (selectedContact) {
        try {
          const threadsResponse = await authenticatedFetch<{ status: string; data: { messages: ConversationMessage[]; draft: PendingDraft | null } }>(
            API_ENDPOINTS.TRACKING_CONTACTS.THREADS(selectedContact.id)
          );
          if (threadsResponse.status === 'success' && threadsResponse.data) {
            setContactDraft(threadsResponse.data.draft ?? null);
          }
        } catch {
          // Ignore error
        }
      }
    },
    [contactOutreach, selectedContact, authenticatedFetch]
  );

  const checkedCount = items.filter((item) => checked.includes(item.id)).length;
  const totalCount = items.length;

  // Loading state
  if (isLoading) {
    return (
      <div className="max-w-3xl mx-auto px-6 py-8">
        <div className="flex items-center gap-3 mb-6">
          <Clock className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">Today's Checklist</h1>
          <Loader2 className="w-5 h-5 animate-spin text-muted-foreground ml-auto" />
        </div>
        <div className="space-y-3">
          {[1, 2, 3, 4, 5].map((i) => (
            <div
              key={i}
              className="glass-card p-4 h-20 animate-pulse bg-elevated/50"
            />
          ))}
        </div>
      </div>
    );
  }

  // Empty state
  if (items.length === 0) {
    return (
      <div className="max-w-3xl mx-auto px-6 py-8">
        <div className="flex items-center gap-3 mb-6">
          <Clock className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">Today's Checklist</h1>
        </div>
        <div className="glass-card p-12 flex flex-col items-center justify-center text-center">
          <CheckCircle2 className="w-12 h-12 text-success mb-4" />
          <p className="text-lg font-medium text-foreground">You're all caught up!</p>
          <p className="text-sm text-muted-foreground mt-2">
            No pending actions for today. Check back later or add more companies to track.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto px-6 py-8">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center gap-3 mb-6"
      >
        <Clock className="w-5 h-5 text-muted-foreground" />
        <h1 className="text-xl font-semibold text-foreground">Today's Checklist</h1>
        <span className="text-sm text-muted-foreground ml-2">
          {checkedCount}/{totalCount} done
        </span>
      </motion.div>

      {/* All items - no limit */}
      <div className="space-y-3">
        {items.map((item, index) => (
          <ChecklistItem
            key={item.id}
            item={item}
            isChecked={checked.includes(item.id)}
            onToggle={() => handleToggle(item.id)}
            onClick={() => handleItemClick(item)}
<<<<<<< HEAD
=======
            onRemove={() => handleRemove(item)}
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
            index={index}
          />
        ))}
      </div>

      {/* Job Detail Modal */}
      <JobDetailModal
        job={selectedJob}
        open={!!selectedJob}
        onClose={() => setSelectedJob(null)}
      />

      {/* Application Review Modal */}
      <ApplicationReviewModal
        open={!!selectedReviewItem}
        onClose={() => setSelectedReviewItem(null)}
        item={selectedReviewItem}
      />

      {/* Conversation Modal */}
      <ConversationView
        open={!!selectedContact}
        onClose={() => {
          setSelectedContact(null);
          setContactMessages([]);
          setContactDraft(null);
        }}
        contact={selectedContact}
        messages={contactMessages}
        pendingDraft={contactDraft}
        onSendDraft={handleSendDraft}
        onSaveDraft={handleSaveDraft}
        onSkip={handleSkip}
        onPause={handlePause}
        isSending={contactOutreach.isSending}
        isSaving={contactOutreach.isSavingDraft}
        isSkipping={contactOutreach.isUpdatingSequence}
        isPausing={contactOutreach.isUpdatingSequence}
        error={contactOutreach.error}
      />

      {/* Loading overlay for modal fetches */}
      {isLoadingModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <Loader2 className="h-8 w-8 animate-spin text-white" />
        </div>
      )}
    </div>
  );
}
