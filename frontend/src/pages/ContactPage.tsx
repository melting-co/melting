import { useParams, Link, useSearchParams } from 'react-router-dom';
import { useState } from 'react';
import {
  ArrowLeft,
  Building2,
  Loader2,
  AlertCircle,
  MoreHorizontal,
  Mail,
  Zap,
  Clock,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent, Button } from '@/components/ui';
import {
  WarmthStepper,
  TimelineTab,
  DetailsTab,
  MessagesTab,
  SequencesTab,
  NotesTab,
  LogActivityModal,
  UpdateWarmthModal,
  AddNoteModal,
  EnrollSequenceModal,
  ComposeEmailModal,
} from '@/components/contact';
import { DraftReviewPanel, GmailRequiredModal } from '@/components/messaging';
import {
  useContactTrackingData,
  useContactWarmth,
  useContactNotes,
  useContactTimeline,
  useContactActivity,
  useContactMessages,
  useContactEnrollment,
  useEnrichContact,
  useContactOutreach,
  useGmailStatus,
  useAuthenticatedFetch,
} from '@/hooks';
import { API_ENDPOINTS } from '@/lib/constants';
import type { PendingDraft, ContactMessage } from '@/types';
import type {
  ContactWarmth,
  ContactNote,
} from '@/types';
import { Dialog, DialogHeader, DialogTitle, DialogContent } from '@/components/ui';

// =============================================================================
// Contact Page
// =============================================================================

export function ContactPage() {
  const { contactId } = useParams();
  const [searchParams] = useSearchParams();
  const initialTab = searchParams.get('tab') || 'timeline';

  // Tab state (controlled)
  const [activeTab, setActiveTab] = useState(initialTab);

  // Modal states
  const [showLogActivity, setShowLogActivity] = useState(false);
  const [showUpdateWarmth, setShowUpdateWarmth] = useState(false);
  const [showAddNote, setShowAddNote] = useState(false);
  const [showEnrollSequence, setShowEnrollSequence] = useState(false);
  const [showActionsMenu, setShowActionsMenu] = useState(false);
  const [showComposeEmail, setShowComposeEmail] = useState(false);
  const [showDraftReview, setShowDraftReview] = useState(false);
  const [selectedDraft, setSelectedDraft] = useState<PendingDraft | null>(null);
  const [showGmailRequired, setShowGmailRequired] = useState(false);
  const [showMessageDetail, setShowMessageDetail] = useState(false);
  const [selectedMessage, setSelectedMessage] = useState<ContactMessage | null>(null);
  const [isSavingDraft, setIsSavingDraft] = useState(false);

  // Data fetching
  const { contact, tracking, isLoading, error, refetch } = useContactTrackingData(contactId);
  const { isConnected: isGmailConnected } = useGmailStatus();
  const { updateWarmth, isUpdating } = useContactWarmth(contactId ?? '', refetch);
  const { enrichContact, isEnriching } = useEnrichContact();

  // Timeline, messages, notes
  const { activities, refetch: refetchTimeline } = useContactTimeline(contactId);
  const { logActivity, isLogging } = useContactActivity(contactId ?? '', refetchTimeline);
  const { messages, refetch: refetchMessages } = useContactMessages(contactId);
  const { updateNotes, isUpdating: isUpdatingNotes } = useContactNotes(contactId ?? '', refetch);
  const { enrollContact, isEnrolling } = useContactEnrollment(contactId ?? '', refetch);

  // Outreach actions
  const contactOutreach = useContactOutreach(contactId ?? '', () => {
    refetch();
    refetchMessages();
  });

  // Authenticated fetch for direct API calls
  const authenticatedFetch = useAuthenticatedFetch();

  // Notes from tracking record (stored as a single notes field)
  // We'll display them as an array for the UI
  const notes: ContactNote[] = tracking?.notes
    ? [
        {
          id: tracking.id,
          contact_id: contactId ?? '',
          content: tracking.notes,
          created_at: tracking.updated_at || new Date().toISOString(),
          updated_at: tracking.updated_at || new Date().toISOString(),
        },
      ]
    : [];

  // No need to build enrollments array - pass tracking directly to SequencesTab

  // Handlers
  const handleWarmthChange = async (warmth: ContactWarmth) => {
    if (!contactId) return;
    await updateWarmth(warmth);
  };

  const handleEnrich = async () => {
    if (!contactId) return;
    await enrichContact(contactId);
    refetch();
  };

  // Compose email handler
  const handleComposeEmail = () => {
    if (!isGmailConnected) {
      setShowGmailRequired(true);
      return;
    }
    setShowComposeEmail(true);
  };

  // Send email handler
  const handleSendEmail = async (subject: string, body: string, attachResume: boolean, gmailThreadId?: string) => {
    const success = await contactOutreach.sendEmail({
      subject,
      body,
      attach_resume: attachResume,
      gmail_thread_id: gmailThreadId,
    });
    return success;
  };

  // Draft review handler
  const handleReviewDraft = (draft: PendingDraft) => {
    setSelectedDraft(draft);
    setShowDraftReview(true);
  };

  // View message handler
  const handleViewMessage = (message: ContactMessage) => {
    setSelectedMessage(message);
    setShowMessageDetail(true);
  };

  // Approve draft handler
  const handleApproveDraft = async (editedSubject?: string, editedBody?: string) => {
    if (!isGmailConnected) {
      setShowGmailRequired(true);
      return;
    }
    const success = await contactOutreach.approveDraft(editedSubject, editedBody);
    if (success) {
      setShowDraftReview(false);
      setSelectedDraft(null);
    }
  };

  // Skip contact handler
  const handleSkipContact = async () => {
    const success = await contactOutreach.skipContact();
    if (success) {
      setShowDraftReview(false);
      setSelectedDraft(null);
    }
  };

  // Pause sequence handler
  const handlePauseSequence = async () => {
    const success = await contactOutreach.pauseSequence();
    if (success) {
      setShowDraftReview(false);
      setSelectedDraft(null);
    }
  };

  // Save draft handler
  const handleSaveDraft = async (editedSubject: string, editedBody: string) => {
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
  };

  // Mock pending drafts for now - would come from useContactMessages or similar
  const pendingDrafts: PendingDraft[] = [];

  // Loading state
  if (isLoading) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8 flex items-center justify-center min-h-[400px]">
        <Loader2 className="h-6 w-6 animate-spin text-muted" />
      </div>
    );
  }

  // Error state
  if (error || !contact) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-center gap-2 text-error mb-4">
          <AlertCircle className="h-5 w-5" />
          <p className="text-secondary">{error || 'Contact not found'}</p>
        </div>
        <Link to="/" className="text-accent hover:text-accent-hover text-sm">
          Back to Dashboard
        </Link>
      </div>
    );
  }

  const fullName = `${contact.first_name} ${contact.last_name}`;
  const warmth: ContactWarmth = tracking?.warmth || 'cold';
  const lastContactAt = tracking?.last_contact_at;

  const formatRelativeDate = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  };

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      {/* Breadcrumb */}
      <Link
        to={contact.company ? `/companies/${contact.company.id}?tab=contacts` : '/'}
        className="inline-flex items-center gap-1 text-sm text-secondary hover:text-primary transition-colors mb-6"
      >
        <ArrowLeft className="h-4 w-4" />
        {contact.company?.name || 'Back'}
      </Link>

      {/* Contact Header */}
      <div className="mb-6">
        <div className="flex items-start justify-between">
          <div className="flex items-start gap-4">
            {/* Avatar */}
            <div className="flex-shrink-0 w-14 h-14 rounded-full bg-elevated flex items-center justify-center text-xl font-medium text-secondary">
              {contact.first_name?.[0] ?? ''}{contact.last_name?.[0] ?? ''}
            </div>

            {/* Contact info */}
            <div className="flex-1 min-w-0">
              <h1 className="text-2xl font-semibold text-primary">{fullName}</h1>
              <div className="flex items-center gap-2 mt-1 text-sm text-secondary">
                {contact.title && <span>{contact.title}</span>}
                {contact.title && contact.company && <span>at</span>}
                {contact.company && (
                  <Link
                    to={`/companies/${contact.company.id}`}
                    className="text-accent hover:text-accent-hover"
                  >
                    {contact.company.name}
                  </Link>
                )}
              </div>
              {contact.email ? (
                <p className="text-sm text-muted mt-1">{contact.email}</p>
              ) : (
                <button
                  onClick={handleEnrich}
                  disabled={isEnriching}
                  className="text-sm text-accent hover:text-accent-hover mt-1 flex items-center gap-1"
                >
                  {isEnriching ? (
                    <>
                      <Loader2 className="h-3 w-3 animate-spin" />
                      Finding email...
                    </>
                  ) : (
                    <>
                      <Mail className="h-3 w-3" />
                      Get Email
                    </>
                  )}
                </button>
              )}
            </div>
          </div>

          {/* Actions Menu */}
          <div className="relative">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowActionsMenu(!showActionsMenu)}
            >
              <MoreHorizontal className="h-5 w-5" />
            </Button>
            {showActionsMenu && (
              <>
                <div
                  className="fixed inset-0 z-10"
                  onClick={() => setShowActionsMenu(false)}
                />
                <div className="absolute right-0 top-full mt-1 w-48 bg-surface border border-border rounded-lg shadow-lg z-20 py-1">
                  <button
                    onClick={() => {
                      setShowActionsMenu(false);
                      handleComposeEmail();
                    }}
                    className="w-full px-3 py-2 text-left text-sm text-primary hover:bg-elevated flex items-center gap-2"
                  >
                    <Mail className="h-4 w-4" /> Send Email
                  </button>
                  {tracking?.is_enrolled ? (
                    <span className="w-full px-3 py-2 text-left text-sm text-muted flex items-center gap-2">
                      <Zap className="h-4 w-4" /> Already in Sequence
                    </span>
                  ) : (
                    <button
                      onClick={() => {
                        setShowActionsMenu(false);
                        setShowEnrollSequence(true);
                      }}
                      className="w-full px-3 py-2 text-left text-sm text-primary hover:bg-elevated flex items-center gap-2"
                    >
                      <Zap className="h-4 w-4" /> Add to Sequence
                    </button>
                  )}
                </div>
              </>
            )}
          </div>
        </div>

        {/* Warmth Stepper */}
        <div className="mt-6 p-4 bg-surface rounded-lg border border-border">
          <WarmthStepper
            warmth={warmth}
            onWarmthChange={handleWarmthChange}
            isUpdating={isUpdating}
          />
        </div>

        {/* Quick Info Cards */}
        <div className="grid grid-cols-3 gap-4 mt-4">
          {/* Last Contact */}
          <div className="p-4 bg-surface rounded-lg border border-border">
            <div className="flex items-center gap-2 mb-2">
              <Clock className="h-4 w-4 text-muted" />
              <span className="text-sm font-medium text-secondary">Last Contact</span>
            </div>
            <p className="text-sm text-primary">
              {lastContactAt ? formatRelativeDate(lastContactAt) : 'Never'}
            </p>
          </div>

          {/* Sequence Status */}
          <div className="p-4 bg-surface rounded-lg border border-border">
            <div className="flex items-center gap-2 mb-2">
              <Zap className="h-4 w-4 text-muted" />
              <span className="text-sm font-medium text-secondary">Sequence</span>
            </div>
            {tracking?.is_enrolled ? (
              <p className="text-sm text-primary">
                Step {tracking.sequence_step} active
              </p>
            ) : (
              <p className="text-sm text-muted">Not enrolled</p>
            )}
          </div>

          {/* Company */}
          {contact.company && (
            <div className="p-4 bg-surface rounded-lg border border-border">
              <div className="flex items-center gap-2 mb-2">
                <Building2 className="h-4 w-4 text-muted" />
                <span className="text-sm font-medium text-secondary">Company</span>
              </div>
              <Link
                to={`/companies/${contact.company.id}`}
                className="text-sm text-accent hover:text-accent-hover"
              >
                {contact.company.name}
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <div className="flex items-center justify-between mb-4">
          <TabsList>
            <TabsTrigger value="timeline">Timeline</TabsTrigger>
            <TabsTrigger value="details">Details</TabsTrigger>
            <TabsTrigger value="messages">
              Messages
              {messages.length > 0 && (
                <span className="ml-1.5 px-1.5 py-0.5 text-xs bg-accent/20 text-accent rounded-full">
                  {messages.length}
                </span>
              )}
            </TabsTrigger>
            <TabsTrigger value="sequences">
              Sequences
              {tracking?.is_enrolled && (
                <span className="ml-1.5 w-2 h-2 bg-success rounded-full" />
              )}
            </TabsTrigger>
            <TabsTrigger value="notes">Notes</TabsTrigger>
          </TabsList>

          {/* Quick Actions */}
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowLogActivity(true)}
            >
              Log Interaction
            </Button>
          </div>
        </div>

        <TabsContent value="timeline">
          <TimelineTab
            activities={activities}
            onAddActivity={() => setShowLogActivity(true)}
          />
        </TabsContent>

        <TabsContent value="details">
          <DetailsTab
            contact={{ ...contact, tracking: { ...tracking!, warmth } } as any}
            onEnrich={handleEnrich}
            isEnriching={isEnriching}
          />
        </TabsContent>

        <TabsContent value="messages">
          <MessagesTab
            messages={messages}
            drafts={pendingDrafts}
            onNewEmail={handleComposeEmail}
            onReviewDraft={handleReviewDraft}
            onViewMessage={handleViewMessage}
          />
        </TabsContent>

        <TabsContent value="sequences">
          <SequencesTab
            tracking={tracking}
            companyId={contact.company?.id}
            onEnroll={() => setShowEnrollSequence(true)}
          />
        </TabsContent>

        <TabsContent value="notes">
          <NotesTab
            notes={notes}
            onAddNote={async (content) => {
              // Notes are stored as a single field, so we append to existing
              const existingNotes = tracking?.notes ?? '';
              const timestamp = new Date().toLocaleDateString('en-US', {
                month: 'short',
                day: 'numeric',
                year: 'numeric',
              });
              const newContent = existingNotes
                ? `${existingNotes}\n\n[${timestamp}]\n${content}`
                : `[${timestamp}]\n${content}`;
              const success = await updateNotes(newContent);
              return success;
            }}
            isSaving={isUpdatingNotes}
          />
        </TabsContent>
      </Tabs>

      {/* Modals */}
      <LogActivityModal
        open={showLogActivity}
        onClose={() => setShowLogActivity(false)}
        onSubmit={async (data) => {
          const success = await logActivity({
            activity_type: data.type,
            title: data.title,
            notes: data.notes,
          });
          return success;
        }}
        isLoading={isLogging}
      />

      <UpdateWarmthModal
        open={showUpdateWarmth}
        onClose={() => setShowUpdateWarmth(false)}
        currentWarmth={warmth}
        onSubmit={async (newWarmth, changeNotes) => {
          const success = await updateWarmth(newWarmth, changeNotes);
          return success;
        }}
        isLoading={isUpdating}
      />

      <AddNoteModal
        open={showAddNote}
        onClose={() => setShowAddNote(false)}
        onSubmit={async (content) => {
          // Notes are stored as a single field, so we append to existing
          const existingNotes = tracking?.notes ?? '';
          const timestamp = new Date().toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            year: 'numeric',
          });
          const newContent = existingNotes
            ? `${existingNotes}\n\n[${timestamp}]\n${content}`
            : `[${timestamp}]\n${content}`;
          const success = await updateNotes(newContent);
          return success;
        }}
        isLoading={isUpdatingNotes}
      />

      {contact && (
        <EnrollSequenceModal
          open={showEnrollSequence}
          onClose={() => setShowEnrollSequence(false)}
          companyId={contact.company?.id ?? ''}
          contactEmail={contact.email}
          onSubmit={async (sequenceId: string) => {
            const success = await enrollContact({
              sequence_id: sequenceId,
            });
            return success;
          }}
          isLoading={isEnrolling}
        />
      )}

      {/* Compose Email Modal */}
      {contact && (
        <ComposeEmailModal
          open={showComposeEmail}
          onClose={() => setShowComposeEmail(false)}
          contact={contact}
          companyName={contact.company?.name}
          onSend={handleSendEmail}
          isSending={contactOutreach.isSending}
          error={contactOutreach.error}
          threads={contactOutreach.threads}
          fetchThreads={contactOutreach.fetchThreads}
          isLoadingThreads={contactOutreach.isLoadingThreads}
        />
      )}

      {/* Draft Review Panel */}
      <DraftReviewPanel
        open={showDraftReview}
        onClose={() => {
          setShowDraftReview(false);
          setSelectedDraft(null);
        }}
        draft={selectedDraft}
        onSend={handleApproveDraft}
        onSave={handleSaveDraft}
        onSkip={handleSkipContact}
        onPause={handlePauseSequence}
        isSending={contactOutreach.isSending}
        isSaving={isSavingDraft}
        isSkipping={contactOutreach.isUpdatingSequence}
        isPausing={contactOutreach.isUpdatingSequence}
        error={contactOutreach.error}
      />

      {/* Gmail Required Modal */}
      <GmailRequiredModal
        open={showGmailRequired}
        onClose={() => setShowGmailRequired(false)}
      />

      {/* Message Detail Dialog */}
      <Dialog
        open={showMessageDetail}
        onClose={() => {
          setShowMessageDetail(false);
          setSelectedMessage(null);
        }}
      >
        <DialogHeader
          onClose={() => {
            setShowMessageDetail(false);
            setSelectedMessage(null);
          }}
        >
          <DialogTitle>{selectedMessage?.subject || 'Message'}</DialogTitle>
        </DialogHeader>
        <DialogContent>
          {selectedMessage && (
            <div className="space-y-4">
              <div className="flex items-center justify-between text-sm">
                <span className="text-secondary">
                  {selectedMessage.direction === 'sent' ? 'Sent' : 'Received'}
                </span>
                <span className="text-muted">
                  {new Date(selectedMessage.sent_at).toLocaleDateString('en-US', {
                    month: 'short',
                    day: 'numeric',
                    year: 'numeric',
                    hour: 'numeric',
                    minute: '2-digit',
                  })}
                </span>
              </div>
              <div className="bg-elevated rounded-lg p-4">
                <p className="text-sm text-primary whitespace-pre-wrap">
                  {selectedMessage.body_preview}
                </p>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
