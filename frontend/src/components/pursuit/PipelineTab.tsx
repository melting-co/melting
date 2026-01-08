import { useState, useEffect, useCallback } from 'react';
import { JobsKanban } from './JobsKanban';
import { JobDetailPanel } from './JobDetailPanel';
import { OutreachList } from './OutreachList';
import { EngagedContactsList } from './EngagedContactsList';
import { ContactDetailPanel } from './ContactDetailPanel';
import { DraftReviewPanel } from './DraftReviewPanel';
import { SequenceSetupWizard } from './SequenceSetupWizard';
import { ConversationModal } from './ConversationModal';
import type { SequenceConfig } from './SequenceSetupWizard';
import { useJobPipeline } from '@/hooks/useJobPipeline';
import { useSequence } from '@/hooks/useSequence';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedJob, SequenceEnrollment, JobStatus, ContactRelationship, EngagedContact } from '@/types/pursuit';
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

interface PipelineTabProps {
  companyId: string;
  onJobClick?: (job: TrackedJob) => void;
  onAddJob?: () => void;
  onOpenStudio?: (params: {
    contactId: string;
    companyId: string;
    jobId?: string;
    context?: StudioContext;
  }) => void;
  company?: TrackedCompany;
}

export function PipelineTab({
  companyId,
  onJobClick,
  onAddJob,
  onOpenStudio,
  company,
}: PipelineTabProps) {
  const [selectedEnrollment, setSelectedEnrollment] = useState<SequenceEnrollment | null>(null);
  const [draftPanelOpen, setDraftPanelOpen] = useState(false);
  const [contactDetailPanelOpen, setContactDetailPanelOpen] = useState(false);
  const [conversationModalOpen, setConversationModalOpen] = useState(false);
  const [engagedContact, setEngagedContact] = useState<EngagedContact | null>(null);
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);
  const [jobDetailPanelOpen, setJobDetailPanelOpen] = useState(false);
  const [sequenceWizardOpen, setSequenceWizardOpen] = useState(false);
  const [enrichingContactId, setEnrichingContactId] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();

  // Jobs pipeline data
  const {
    jobs,
    isLoading: jobsLoading,
    updateJobStatus,
    updateJobPriority,
    addActivity,
    getTimeline,
    removeJob,
    refetch: refetchJobs,
  } = useJobPipeline(companyId);

  // Sequence/outreach data
  const {
    sequence,
    enrollments,
    isLoading: sequenceLoading,
    createSequence,
    activateSequence,
    getDraft,
    updateDraft,
    sendDraft,
    regenerateDraft,
    pauseEnrollment,
    resumeEnrollment,
    unenrollContact,
    refetch: refetchSequence,
  } = useSequence(companyId);

  // Keep selectedJob in sync with jobs array (e.g., after priority/status updates)
  useEffect(() => {
    if (selectedJob) {
      const updatedJob = jobs.find((j) => j.job_id === selectedJob.job_id);
      if (updatedJob && updatedJob !== selectedJob) {
        setSelectedJob(updatedJob);
      }
    }
  }, [jobs, selectedJob]);

  // Keep selectedEnrollment in sync with enrollments array (e.g., after enrichment)
  useEffect(() => {
    if (selectedEnrollment) {
      const updatedEnrollment = enrollments.find((e) => e.id === selectedEnrollment.id);
      if (updatedEnrollment && updatedEnrollment !== selectedEnrollment) {
        setSelectedEnrollment(updatedEnrollment);
      }
    }
  }, [enrollments, selectedEnrollment]);

  const handleJobClick = (job: TrackedJob) => {
    setSelectedJob(job);
    setJobDetailPanelOpen(true);
    // Also notify parent if handler provided
    onJobClick?.(job);
  };

  const handleCloseJobDetailPanel = () => {
    setJobDetailPanelOpen(false);
    setSelectedJob(null);
  };

  const handleStatusChange = async (jobId: string, newStatus: JobStatus) => {
    try {
      await updateJobStatus(jobId, newStatus);
    } catch (err) {
      console.error('Failed to update job status:', err);
    }
  };

  const handleReviewDraft = (enrollment: SequenceEnrollment) => {
    setSelectedEnrollment(enrollment);
    setDraftPanelOpen(true);
  };

  const handleViewDetails = (enrollment: SequenceEnrollment) => {
    setSelectedEnrollment(enrollment);
    setContactDetailPanelOpen(true);
  };

  // Handler for viewing conversation from engaged contacts list
  const handleViewEngagedConversation = (contact: EngagedContact) => {
    setEngagedContact(contact);
    setConversationModalOpen(true);
  };

  const handleCloseConversationModal = () => {
    setConversationModalOpen(false);
    setEngagedContact(null);
    // Keep selectedEnrollment for potential follow-up actions
  };

  const handleCloseContactDetailPanel = () => {
    setContactDetailPanelOpen(false);
    setSelectedEnrollment(null);
  };

  const handleOpenSequenceWizard = () => {
    setSequenceWizardOpen(true);
  };

  const handleCloseSequenceWizard = () => {
    setSequenceWizardOpen(false);
  };

  const handleCreateSequence = async (config: SequenceConfig) => {
    await createSequence(config.templateType, config.personalizationLevel, config.name);
  };

  const handleCloseDraftPanel = () => {
    setDraftPanelOpen(false);
    setSelectedEnrollment(null);
  };

  // Enrich contact to get email (uses Apollo credits)
  const handleEnrichContact = useCallback(async (contactId: string) => {
    setEnrichingContactId(contactId);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.CONTACTS.ENRICH(contactId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reveal_personal_emails: true,
          reveal_phone_number: false,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to enrich contact');
      }

      // Refresh sequence data to get updated contact info
      // The useEffect will automatically sync selectedEnrollment
      await refetchSequence();
    } catch (err) {
      console.error('Failed to enrich contact:', err);
    } finally {
      setEnrichingContactId(null);
    }
  }, [authenticatedFetch, refetchSequence]);

  // Update contact relationship (notes, tags, etc.)
  const handleUpdateRelationship = useCallback(async (contactId: string, data: Partial<ContactRelationship>) => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.CONTACTS.RELATIONSHIP(contactId), {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });

      if (!response.ok) {
        throw new Error('Failed to update relationship');
      }

      // Refresh sequence data to get updated relationship info
      await refetchSequence();
      toast({
        title: 'Notes saved',
        variant: 'success',
      });
    } catch (err) {
      console.error('Failed to update relationship:', err);
      toast({
        title: 'Failed to save notes',
        variant: 'error',
      });
      throw err;
    }
  }, [authenticatedFetch, refetchSequence, toast]);

  // Open draft panel for composing message
  const handleComposeFromPanel = useCallback((enrollment: SequenceEnrollment) => {
    setSelectedEnrollment(enrollment);
    setContactDetailPanelOpen(false);
    setDraftPanelOpen(true);
  }, []);

  // Start sequence with toast feedback
  const handleStartSequence = useCallback(async () => {
    try {
      await activateSequence();
      toast({
        title: 'Sequence started',
        description: 'Drafts are ready for review in Needs Action',
        variant: 'success',
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to start sequence';
      toast({
        title: 'Failed to start sequence',
        description: message,
        variant: 'error',
      });
    }
  }, [activateSequence, toast]);

  return (
    <div className="h-full flex flex-col overflow-y-auto">
      {/* Jobs Pipeline section */}
      <div className="flex-shrink-0">
        <h2 className="text-base font-semibold text-foreground mb-3">
          Jobs Pipeline
        </h2>
        <div className="overflow-x-auto pb-2">
          <JobsKanban
            jobs={jobs}
            isLoading={jobsLoading}
            onJobClick={handleJobClick}
            onStatusChange={handleStatusChange}
            onAddJob={onAddJob}
          />
        </div>
      </div>

      {/* Outreach section - below kanban */}
      <div className="flex-shrink-0 border-t border-border pt-4 mt-4">
        <h2 className="text-base font-semibold text-foreground mb-3">
          Outreach
        </h2>
        <OutreachList
          sequence={sequence}
          enrollments={enrollments}
          isLoading={sequenceLoading}
          onReviewDraft={handleReviewDraft}
          onViewDetails={handleViewDetails}
          onCreateSequence={handleOpenSequenceWizard}
          onActivateSequence={handleStartSequence}
        />

        {/* Engaged contacts - contacts who replied */}
        <EngagedContactsList
          companyId={companyId}
          onViewConversation={handleViewEngagedConversation}
        />
      </div>

      {/* Draft review panel */}
      <DraftReviewPanel
        open={draftPanelOpen}
        enrollment={selectedEnrollment}
        onClose={handleCloseDraftPanel}
        getDraft={getDraft}
        updateDraft={updateDraft}
        sendDraft={sendDraft}
        regenerateDraft={regenerateDraft}
        onEnrich={handleEnrichContact}
        isEnriching={enrichingContactId === selectedEnrollment?.contact_id}
        onOpenStudio={onOpenStudio}
        companyId={companyId}
        company={company}
      />

      {/* Job detail panel */}
      <JobDetailPanel
        open={jobDetailPanelOpen}
        job={selectedJob}
        onClose={handleCloseJobDetailPanel}
        getTimeline={getTimeline}
        updateStatus={updateJobStatus}
        updatePriority={updateJobPriority}
        addActivity={addActivity}
        onJobUpdated={refetchJobs}
        onRemove={removeJob}
      />

      {/* Contact detail panel */}
      <ContactDetailPanel
        open={contactDetailPanelOpen}
        enrollment={selectedEnrollment}
        sequenceStatus={sequence?.status}
        onClose={handleCloseContactDetailPanel}
        onPause={pauseEnrollment}
        onResume={resumeEnrollment}
        onUnenroll={unenrollContact}
        onEnrich={handleEnrichContact}
        isEnriching={enrichingContactId === selectedEnrollment?.contact_id}
        onCompose={handleComposeFromPanel}
        onReviewDraft={(enrollment) => {
          setContactDetailPanelOpen(false);
          handleReviewDraft(enrollment);
        }}
        onRegenerateDraft={regenerateDraft}
        onUpdateRelationship={handleUpdateRelationship}
      />

      {/* Sequence setup wizard */}
      <SequenceSetupWizard
        open={sequenceWizardOpen}
        onClose={handleCloseSequenceWizard}
        onComplete={handleCreateSequence}
      />

      {/* Conversation modal */}
      <ConversationModal
        open={conversationModalOpen}
        contactId={selectedEnrollment?.contact_id || engagedContact?.contact_id || null}
        contact={selectedEnrollment?.contact || (engagedContact ? {
          id: engagedContact.contact_id,
          first_name: engagedContact.first_name,
          last_name: engagedContact.last_name,
          email: engagedContact.email ?? undefined,
          title: engagedContact.title ?? undefined,
          linkedin_url: engagedContact.linkedin_url ?? undefined,
          enriched_at: engagedContact.enriched_at ?? undefined,
        } : null)}
        enrollment={selectedEnrollment}
        relationship={engagedContact && !selectedEnrollment ? {
          id: engagedContact.id,
          user_id: '', // Not needed for display
          contact_id: engagedContact.contact_id,
          notes: engagedContact.notes,
          tags: engagedContact.tags,
          how_we_met: engagedContact.how_we_met,
          can_refer_me: engagedContact.can_refer_me,
          is_starred: engagedContact.is_starred,
          is_engaged: engagedContact.is_engaged,
          engaged_at: engagedContact.engaged_at,
          created_at: '', // Not needed for display
          updated_at: '', // Not needed for display
        } : undefined}
        sequenceStatus={sequence?.status}
        companyId={companyId}
        onClose={handleCloseConversationModal}
        onEnrich={handleEnrichContact}
        isEnriching={enrichingContactId === (selectedEnrollment?.contact_id || engagedContact?.contact_id)}
        onPause={pauseEnrollment}
        onResume={resumeEnrollment}
        onUnenroll={unenrollContact}
        onUpdateRelationship={handleUpdateRelationship}
      />
    </div>
  );
}
