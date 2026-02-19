import { useState, useCallback, useMemo } from 'react';
import {
  SignalsSection,
  CompaniesSection,
  DashboardGreeting,
  QuickStats,
  SignalCompanyModal,
  TodaysChecklist,
  ApplicationReviewModal,
} from '@/components/dashboard';
import { ProfileNudge } from '@/components/onboarding/ProfileNudge';
import { JobDetailModal } from '@/components/pipeline';
import { ConversationView } from '@/components/messaging';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import {
  useTrackedCompanies,
  useAuthenticatedFetch,
  useSignals,
  useTrackCompany,
  useProfile,
  useContactOutreach,
} from '@/hooks';
import type { ChecklistItem } from '@/hooks';
import { API_ENDPOINTS } from '@/lib/constants';
import { Loader2, AlertCircle } from 'lucide-react';
import type { Signal, TrackedJob, TrackedContact, PendingDraft } from '@/types';

// Message format for ConversationView
interface ConversationMessage {
  id: string;
  direction: 'sent' | 'received';
  subject: string;
  body: string;
  timestamp: string;
  sequenceStep?: number;
}

export function DashboardPage() {
  const { open: openCommandPalette } = useCommandPalette();
  const { companies, isLoading, error, refetch } = useTrackedCompanies();
  const { signals, isLoading: signalsLoading, refetch: refetchSignals } = useSignals({ days: 14, limit: 50 });
  const { trackCompany } = useTrackCompany();
  const { userContext } = useProfile();
  const authenticatedFetch = useAuthenticatedFetch();

  // Modal state
  const [selectedSignal, setSelectedSignal] = useState<Signal | null>(null);
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);
  const [selectedContact, setSelectedContact] = useState<TrackedContact | null>(null);
  const [selectedReviewItem, setSelectedReviewItem] = useState<ChecklistItem | null>(null);
  const [contactMessages, setContactMessages] = useState<ConversationMessage[]>([]);
  const [contactDraft, setContactDraft] = useState<PendingDraft | null>(null);
  const [isLoadingModal, setIsLoadingModal] = useState(false);

  // Contact outreach actions (for conversation modal)
  const contactOutreach = useContactOutreach(selectedContact?.id ?? '', () => {
    // Refetch checklist after actions
    const refetchFn = (window as unknown as { refetchChecklist?: () => Promise<void> }).refetchChecklist;
    if (refetchFn) refetchFn();
  });

  // Compute stats from companies and signals
  const stats = useMemo(() => ({
    activeJobs: companies.reduce((sum, c) => sum + c.stats.jobs_saved, 0),
    contacts: companies.reduce((sum, c) => sum + c.stats.contacts_enrolled, 0),
    draftsReady: companies.reduce((sum, c) => sum + c.stats.drafts_pending, 0),
    signalsToday: signals.length,
  }), [companies, signals]);

  const handleTrackCompany = useCallback(
    async (companyId: string) => {
      try {
        await trackCompany({ companyId });
        await Promise.all([refetch(), refetchSignals()]);
      } catch (err) {
        console.error('Failed to track company:', err);
      }
    },
    [trackCompany, refetch, refetchSignals]
  );

  const handleUntrackCompany = useCallback(
    async (companyId: string) => {
      try {
        await authenticatedFetch(API_ENDPOINTS.TRACKING_COMPANIES.UNTRACK(companyId), {
          method: 'DELETE',
        });
        await refetch();
      } catch (err) {
        console.error('Failed to untrack company:', err);
      }
    },
    [authenticatedFetch, refetch]
  );

  const handleFindCompany = useCallback(
    (companyName: string) => {
      openCommandPalette(companyName);
    },
    [openCommandPalette]
  );

  const handleSignalClick = useCallback((signal: Signal) => {
    setSelectedSignal(signal);
  }, []);

  const handleCloseModal = useCallback(() => {
    setSelectedSignal(null);
  }, []);

  const handleTrackFromModal = useCallback(
    async (companyId: string) => {
      await handleTrackCompany(companyId);
      setSelectedSignal(null);
    },
    [handleTrackCompany]
  );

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
        // Fetch contact details
        const contactResponse = await authenticatedFetch<{ status: string; data: TrackedContact }>(
          API_ENDPOINTS.TRACKING_CONTACTS.GET(contactId)
        );

        if (contactResponse.status === 'success' && contactResponse.data) {
          setSelectedContact(contactResponse.data);

          // Fetch conversation threads
          try {
            const threadsResponse = await authenticatedFetch<{ status: string; data: { messages: ConversationMessage[]; draft: PendingDraft | null } }>(
              API_ENDPOINTS.TRACKING_CONTACTS.THREADS(contactId)
            );
            if (threadsResponse.status === 'success' && threadsResponse.data) {
              setContactMessages(threadsResponse.data.messages ?? []);
              setContactDraft(threadsResponse.data.draft ?? null);
            }
          } catch {
            // Threads endpoint may not exist or return empty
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
  const handleChecklistItemClick = useCallback(
    async (item: ChecklistItem) => {
      const jobId = item.metadata?.job_id as string | undefined;
      const contactId = item.metadata?.contact_id as string | undefined;

      switch (item.type) {
        case 'respond':
        case 'email':
          // Open conversation modal for contact
          if (contactId) {
            await openConversationModal(contactId);
          }
          break;

        case 'review':
          // Open application review modal for draft applications
          setSelectedReviewItem(item);
          break;

        case 'interview':
        case 'apply':
          // Open job detail modal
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
      // Refresh the draft data after saving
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

  return (
    <div className="max-w-7xl mx-auto px-6 py-8">
      {/* Greeting */}
      <DashboardGreeting firstName={userContext?.first_name} />

      {/* Quick Stats */}
      <QuickStats {...stats} />

      {/* Profile completion nudge */}
      <ProfileNudge />

      {/* Today's Checklist */}
      <TodaysChecklist onItemClick={handleChecklistItemClick} />

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
        {/* Left column: Hiring & Funding News */}
        <div className="lg:col-span-2 space-y-4">
          {signalsLoading ? (
            <div className="h-64 flex items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : (
            <SignalsSection
              signals={signals}
              onTrackCompany={handleTrackCompany}
              onFindCompany={handleFindCompany}
              onSignalClick={handleSignalClick}
            />
          )}
        </div>

        {/* Right column: Your Companies */}
        <div className="lg:col-span-3">
          {isLoading ? (
            <div className="h-64 flex items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : error ? (
            <div className="flex flex-col items-center justify-center text-center p-6">
              <AlertCircle className="h-8 w-8 text-hot mb-2" />
              <p className="text-sm text-muted-foreground">{error}</p>
            </div>
          ) : (
            <CompaniesSection
              companies={companies}
              onAddCompany={openCommandPalette}
              onUntrackCompany={handleUntrackCompany}
            />
          )}
        </div>
      </div>

      {/* Signal Company Modal */}
      <SignalCompanyModal
        signal={selectedSignal}
        open={!!selectedSignal}
        onClose={handleCloseModal}
        onTrack={handleTrackFromModal}
        onFindCompany={handleFindCompany}
      />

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
