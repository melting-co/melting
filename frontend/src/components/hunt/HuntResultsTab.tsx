import { useState, useEffect, useCallback, useRef } from 'react';
import { Sparkles, Loader2, Clock, Plus, Check, ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { HuntJobCard } from './HuntJobCard';
import { HuntContactCard } from './HuntContactCard';
import { HuntProgress } from './HuntProgress';
import { HuntDetailModal } from './HuntDetailModal';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useJobPipeline } from '@/hooks/useJobPipeline';
import { useSequence } from '@/hooks/useSequence';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Job } from '@/types/company';
import type { JobMatch, ContactMatch } from '@/types/hunt';
import type { UseHuntReturn } from '@/hooks/useHunt';
import type { JobStatus } from '@/types/pursuit';

interface Contact {
  id: string;
  name: string;
  title?: string;
  email?: string;
  linkedin_url?: string;
}

interface HuntResultsTabProps {
  companyId: string;
  companyName: string;
  onRefetch?: () => void;
  huntState: UseHuntReturn;
  onNavigateToPipeline?: () => void;
}

type ModalState =
  | { type: 'job'; match: JobMatch; job?: Job }
  | { type: 'contact'; match: ContactMatch; contact?: Contact }
  | null;

export function HuntResultsTab({ companyId, companyName, onRefetch, huntState, onNavigateToPipeline }: HuntResultsTabProps) {
  const [jobs, setJobs] = useState<Map<string, Job>>(new Map());
  const [contacts, setContacts] = useState<Map<string, Contact>>(new Map());
  const [modalState, setModalState] = useState<ModalState>(null);
  const [enrichingJobs, setEnrichingJobs] = useState<Set<string>>(new Set());
  const [enrichingContacts, setEnrichingContacts] = useState<Set<string>>(new Set());
  const [addingJobsToPipeline, setAddingJobsToPipeline] = useState<Set<string>>(new Set());
  const [enrollingContacts, setEnrollingContacts] = useState<Set<string>>(new Set());
  const [isAddingAllJobs, setIsAddingAllJobs] = useState(false);
  const [isEnrollingAllContacts, setIsEnrollingAllContacts] = useState(false);

  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();

  // Pipeline hook for job tracking
  const {
    jobs: pipelineJobs,
    addJobs: addJobsToPipeline,
    updateJobStatus: updatePipelineJobStatus,
    refetch: refetchPipeline,
  } = useJobPipeline(companyId);

  // Sequence hook for contact enrollment
  const {
    sequence,
    enrollments,
    enrollContacts: enrollContactsInSequence,
    refetch: refetchSequence,
  } = useSequence(companyId);

  // Use hunt state from parent (shared with HuntChat)
  const {
    status,
    currentStep,
    jobMatches: rawJobMatches,
    contactMatches: rawContactMatches,
    error,
    lastHuntedAt,
    startHunt,
    reset,
  } = huntState;

  // Ensure arrays even if hook returns undefined during transitions
  const jobMatches = Array.isArray(rawJobMatches) ? rawJobMatches : [];
  const contactMatches = Array.isArray(rawContactMatches) ? rawContactMatches : [];

  const isHunting = status === 'hunting';
  const hasResults = jobMatches.length > 0 || contactMatches.length > 0;

  // Track previous status to detect actual transitions (not initial load)
  const prevStatusRef = useRef(status);

  // Fetch job details for matched jobs
  useEffect(() => {
    const fetchJobs = async () => {
      if (jobMatches.length === 0) return;

      try {
        const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.JOBS(companyId));
        if (response.ok) {
          const data = await response.json();
          if (data.status === 'success' && data.data?.jobs) {
            const jobMap = new Map<string, Job>();
            data.data.jobs.forEach((job: Job) => {
              jobMap.set(job.id, job);
            });
            setJobs(jobMap);
          }
        }
      } catch (err) {
        console.warn('Failed to fetch jobs:', err);
      }
    };

    fetchJobs();
  }, [jobMatches.length, companyId, authenticatedFetch]);

  // Fetch contact details for matched contacts
  useEffect(() => {
    const fetchContacts = async () => {
      if (contactMatches.length === 0) return;

      try {
        const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.CONTACTS(companyId));
        if (response.ok) {
          const data = await response.json();
          if (data.status === 'success' && data.data?.contacts) {
            const contactMap = new Map<string, Contact>();
            data.data.contacts.forEach((contact: Contact) => {
              contactMap.set(contact.id, contact);
            });
            setContacts(contactMap);
          }
        }
      } catch (err) {
        console.warn('Failed to fetch contacts:', err);
      }
    };

    fetchContacts();
  }, [contactMatches.length, companyId, authenticatedFetch]);

  // Trigger refetch when hunt completes (only on actual transition, not initial load)
  useEffect(() => {
    if (status === 'complete' && prevStatusRef.current === 'hunting' && onRefetch) {
      onRefetch();
    }
    prevStatusRef.current = status;
  }, [status, onRefetch]);

  const handleHunt = async () => {
    reset();
    await startHunt(companyId);
  };

  // Enrich job handler - uses SSE to get completion event
  const handleEnrichJob = useCallback(async (jobId: string) => {
    setEnrichingJobs(prev => new Set(prev).add(jobId));

    try {
      // Start listening for SSE completion before triggering enrichment
      const eventSource = new EventSource(API_ENDPOINTS.JOBS.ENRICH_EVENTS(jobId), {
        withCredentials: true,
      });

      const ssePromise = new Promise<Job | null>((resolve) => {
        const timeout = setTimeout(() => {
          eventSource.close();
          resolve(null);
        }, 60000); // 60 second timeout

        // SSE events have custom type "job_enrich", not generic "message"
        eventSource.addEventListener('job_enrich', (event: MessageEvent) => {
          try {
            const data = JSON.parse(event.data);
            if (data.status === 'success' && data.job) {
              clearTimeout(timeout);
              eventSource.close();
              resolve(data.job);
            } else if (data.status === 'failed') {
              clearTimeout(timeout);
              eventSource.close();
              resolve(null);
            }
          } catch {
            // Ignore parse errors
          }
        });

        eventSource.onerror = () => {
          clearTimeout(timeout);
          eventSource.close();
          resolve(null);
        };
      });

      // Trigger the enrichment
      const response = await authenticatedFetch(API_ENDPOINTS.JOBS.ENRICH(jobId), {
        method: 'POST',
      });

      if (response.ok) {
        const data = await response.json();
        // If already enriched, use the response directly
        if (data.status === 'success' && data.data?.job?.enrichment_status === 'completed') {
          setJobs(prev => {
            const updated = new Map(prev);
            updated.set(jobId, data.data.job);
            return updated;
          });
        } else {
          // Wait for SSE completion
          const enrichedJob = await ssePromise;
          if (enrichedJob) {
            setJobs(prev => {
              const updated = new Map(prev);
              updated.set(jobId, enrichedJob);
              return updated;
            });
          }
        }
      }
    } catch (err) {
      console.warn('Failed to enrich job:', err);
    } finally {
      setEnrichingJobs(prev => {
        const updated = new Set(prev);
        updated.delete(jobId);
        return updated;
      });
    }
  }, [authenticatedFetch]);

  // Enrich contact handler
  const handleEnrichContact = useCallback(async (contactId: string) => {
    setEnrichingContacts(prev => new Set(prev).add(contactId));
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.CONTACTS.ENRICH(contactId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reveal_personal_emails: true,
          reveal_phone_number: false,
        }),
      });
      if (response.ok) {
        const data = await response.json();
        if (data.status === 'success' && data.data) {
          // Update the contact in our local state
          setContacts(prev => {
            const updated = new Map(prev);
            updated.set(contactId, data.data);
            return updated;
          });
        }
      }
    } catch (err) {
      console.warn('Failed to enrich contact:', err);
    } finally {
      setEnrichingContacts(prev => {
        const updated = new Set(prev);
        updated.delete(contactId);
        return updated;
      });
    }
  }, [authenticatedFetch]);

  // Helper: Check if a job is in the pipeline
  const isJobInPipeline = useCallback((jobId: string): boolean => {
    return pipelineJobs.some(pj => pj.job_id === jobId || pj.id === jobId);
  }, [pipelineJobs]);

  // Helper: Get job's pipeline status
  const getJobPipelineStatus = useCallback((jobId: string): JobStatus | undefined => {
    const pipelineJob = pipelineJobs.find(pj => pj.job_id === jobId || pj.id === jobId);
    return pipelineJob?.status;
  }, [pipelineJobs]);

  // Helper: Get enrollment for a contact
  const getContactEnrollment = useCallback((contactId: string) => {
    return enrollments.find(e => e.contact_id === contactId);
  }, [enrollments]);

  // Handler: Add single job to pipeline
  const handleAddJobToPipeline = useCallback(async (jobId: string) => {
    setAddingJobsToPipeline(prev => new Set(prev).add(jobId));
    try {
      await addJobsToPipeline([jobId], 'hunt');
      await refetchPipeline();
      toast({ title: 'Job added to pipeline', variant: 'success' });
    } catch (err) {
      console.warn('Failed to add job to pipeline:', err);
      toast({ title: 'Failed to add job to pipeline', variant: 'error' });
    } finally {
      setAddingJobsToPipeline(prev => {
        const updated = new Set(prev);
        updated.delete(jobId);
        return updated;
      });
    }
  }, [addJobsToPipeline, refetchPipeline, toast]);

  // Handler: Update job status in pipeline
  const handleUpdateJobStatus = useCallback(async (jobId: string, status: JobStatus) => {
    try {
      await updatePipelineJobStatus(jobId, status);
      toast({ title: `Status updated to ${status}`, variant: 'success' });
    } catch (err) {
      console.warn('Failed to update job status:', err);
      toast({ title: 'Failed to update status', variant: 'error' });
    }
  }, [updatePipelineJobStatus, toast]);

  // Handler: Add all jobs to pipeline
  const handleAddAllJobsToPipeline = useCallback(async () => {
    const jobsNotInPipeline = jobMatches.filter(m => !isJobInPipeline(m.job_id));
    if (jobsNotInPipeline.length === 0) return;

    setIsAddingAllJobs(true);
    try {
      const jobIds = jobsNotInPipeline.map(m => m.job_id);
      await addJobsToPipeline(jobIds, 'hunt');
      await refetchPipeline();
      toast({
        title: `${jobIds.length} job${jobIds.length === 1 ? '' : 's'} added to pipeline`,
        variant: 'success',
      });
    } catch (err) {
      console.warn('Failed to add all jobs to pipeline:', err);
      toast({ title: 'Failed to add jobs to pipeline', variant: 'error' });
    } finally {
      setIsAddingAllJobs(false);
    }
  }, [jobMatches, isJobInPipeline, addJobsToPipeline, refetchPipeline, toast]);

  // Handler: Enroll single contact (auto-creates sequence if needed)
  const handleEnrollContact = useCallback(async (contactId: string) => {
    setEnrollingContacts(prev => new Set(prev).add(contactId));
    try {
      const result = await enrollContactsInSequence([contactId]);
      await refetchSequence();
      if (result.contacts_no_email.length > 0) {
        toast({
          title: 'Contact has no email',
          description: 'Cannot add to sequence without an email address.',
          variant: 'error',
        });
      } else {
        toast({ title: 'Contact enrolled in sequence', variant: 'success' });
      }
    } catch (err) {
      console.warn('Failed to enroll contact:', err);
      toast({ title: 'Failed to enroll contact', variant: 'error' });
    } finally {
      setEnrollingContacts(prev => {
        const updated = new Set(prev);
        updated.delete(contactId);
        return updated;
      });
    }
  }, [enrollContactsInSequence, refetchSequence, toast]);

  // Handler: Enroll all contacts (auto-creates sequence if needed)
  const handleEnrollAllContacts = useCallback(async () => {
    const contactsNotEnrolled = contactMatches.filter(m => !getContactEnrollment(m.contact_id));
    if (contactsNotEnrolled.length === 0) return;

    const contactIds = contactsNotEnrolled.map(m => m.contact_id);

    setIsEnrollingAllContacts(true);
    try {
      const result = await enrollContactsInSequence(contactIds);
      await refetchSequence();
      const enrolledCount = result.enrolled_count;
      const noEmailCount = result.contacts_no_email.length;
      if (noEmailCount > 0 && enrolledCount === 0) {
        toast({
          title: 'No contacts enrolled',
          description: `${noEmailCount} contact${noEmailCount === 1 ? ' has' : 's have'} no email address.`,
          variant: 'error',
        });
      } else if (noEmailCount > 0) {
        toast({
          title: `${enrolledCount} contact${enrolledCount === 1 ? '' : 's'} enrolled`,
          description: `${noEmailCount} contact${noEmailCount === 1 ? '' : 's'} skipped (no email).`,
          variant: 'success',
        });
      } else {
        toast({
          title: `${enrolledCount} contact${enrolledCount === 1 ? '' : 's'} enrolled in sequence`,
          variant: 'success',
        });
      }
    } catch (err) {
      console.warn('Failed to enroll all contacts:', err);
      toast({ title: 'Failed to enroll contacts', variant: 'error' });
    } finally {
      setIsEnrollingAllContacts(false);
    }
  }, [contactMatches, getContactEnrollment, enrollContactsInSequence, refetchSequence, toast]);

  // Computed: Count jobs not in pipeline
  const jobsNotInPipelineCount = jobMatches.filter(m => !isJobInPipeline(m.job_id)).length;
  const allJobsInPipeline = jobsNotInPipelineCount === 0 && jobMatches.length > 0;
  const jobsInPipelineCount = jobMatches.length - jobsNotInPipelineCount;
  const hasJobsInPipeline = jobsInPipelineCount > 0;

  // Computed: Count contacts not enrolled
  const contactsNotEnrolledCount = contactMatches.filter(m => !getContactEnrollment(m.contact_id)).length;
  const allContactsEnrolled = contactsNotEnrolledCount === 0 && contactMatches.length > 0;
  const contactsEnrolledCount = contactMatches.length - contactsNotEnrolledCount;
  const hasContactsEnrolled = contactsEnrolledCount > 0;

  // Show pipeline CTA when user has added at least one job or contact
  const showPipelineCTA = hasJobsInPipeline || hasContactsEnrolled;

  // Job click handler - open modal
  const handleJobClick = (jobId: string) => {
    const match = jobMatches.find(m => m.job_id === jobId);
    if (match) {
      setModalState({ type: 'job', match, job: jobs.get(jobId) });
    }
  };

  // Contact click handler - open modal
  const handleContactClick = (contactId: string) => {
    const match = contactMatches.find(m => m.contact_id === contactId);
    if (match) {
      setModalState({ type: 'contact', match, contact: contacts.get(contactId) });
    }
  };

  const closeModal = () => setModalState(null);

  return (
    <div className="space-y-6">
      {/* Header with Discovery Button */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-medium text-primary">Discovery Results</h3>
          <p className="text-sm text-secondary mt-1">
            Recommended jobs and contacts at {companyName} for you
          </p>
          {lastHuntedAt && !isHunting && (
            <p className="text-xs text-muted mt-1 flex items-center gap-1">
              <Clock className="h-3 w-3" />
              Last discovered: {formatRelativeTime(lastHuntedAt)}
            </p>
          )}
        </div>
        <Button
          onClick={handleHunt}
          disabled={isHunting}
        >
          {isHunting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Discovering...
            </>
          ) : (
            <>
              <Sparkles className="h-4 w-4" />
              {hasResults ? 'Discover Again' : 'Start Discovery'}
            </>
          )}
        </Button>
      </div>

      {/* Progress indicator */}
      {isHunting && (
        <HuntProgress
          currentStep={currentStep}
          jobMatchCount={jobMatches.length}
          contactMatchCount={contactMatches.length}
        />
      )}

      {/* Error state */}
      {error && (
        <div className="text-sm text-error bg-error/10 rounded-lg p-3">
          {error}
        </div>
      )}

      {/* Empty state - no hunt run yet */}
      {status === 'idle' && !hasResults && (
        <div className="py-8 max-w-lg mx-auto">
          <h4 className="text-lg font-medium text-primary mb-6 text-center">How to use this page</h4>

          <div className="space-y-4">
            {/* Step 1 */}
            <div className="flex items-start gap-4 p-4 rounded-lg bg-elevated/50 border border-accent/30">
              <div className="h-8 w-8 rounded-full bg-accent/20 flex items-center justify-center flex-shrink-0">
                <span className="text-sm font-semibold text-accent">1</span>
              </div>
              <div>
                <h5 className="font-medium text-primary mb-1">Discover</h5>
                <p className="text-sm text-secondary">
                  Click "Start Discovery" to find jobs that match your profile and contacts who can help you get in.
                </p>
              </div>
            </div>

            {/* Arrow */}
            <div className="flex justify-center text-muted">↓</div>

            {/* Step 2 */}
            <div className="flex items-start gap-4 p-4 rounded-lg bg-elevated/30">
              <div className="h-8 w-8 rounded-full bg-muted/20 flex items-center justify-center flex-shrink-0">
                <span className="text-sm font-semibold text-muted">2</span>
              </div>
              <div>
                <h5 className="font-medium text-primary mb-1">Pipeline</h5>
                <p className="text-sm text-secondary">
                  Track jobs in a kanban board and add contacts to outreach sequences for automated follow-ups.
                </p>
              </div>
            </div>

            {/* Arrow */}
            <div className="flex justify-center text-muted">↓</div>

            {/* Step 3 */}
            <div className="flex items-start gap-4 p-4 rounded-lg bg-elevated/30">
              <div className="h-8 w-8 rounded-full bg-muted/20 flex items-center justify-center flex-shrink-0">
                <span className="text-sm font-semibold text-muted">3</span>
              </div>
              <div>
                <h5 className="font-medium text-primary mb-1">Research</h5>
                <p className="text-sm text-secondary">
                  Use the AI assistant to learn about the company, their products, culture, and recent news.
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Pipeline CTA - shown when user has added jobs/contacts */}
      {showPipelineCTA && (
        <button
          onClick={onNavigateToPipeline}
          className="w-full p-3 rounded-lg bg-accent/10 border border-accent/20 hover:bg-accent/20 transition-colors cursor-pointer flex items-center justify-between group"
        >
          <div className="flex items-center gap-3">
            <div className="h-8 w-8 rounded-full bg-accent/20 flex items-center justify-center">
              <Check className="h-4 w-4 text-accent" />
            </div>
            <div className="text-left">
              <p className="text-sm font-medium text-primary">
                {jobsInPipelineCount > 0 && contactsEnrolledCount > 0
                  ? `${jobsInPipelineCount} job${jobsInPipelineCount === 1 ? '' : 's'} in pipeline, ${contactsEnrolledCount} contact${contactsEnrolledCount === 1 ? '' : 's'} enrolled`
                  : jobsInPipelineCount > 0
                    ? `${jobsInPipelineCount} job${jobsInPipelineCount === 1 ? '' : 's'} added to pipeline`
                    : `${contactsEnrolledCount} contact${contactsEnrolledCount === 1 ? '' : 's'} enrolled in sequence`}
              </p>
              <p className="text-xs text-secondary">
                Go to Pipeline to track applications and manage outreach
              </p>
            </div>
          </div>
          <ArrowRight className="h-5 w-5 text-accent group-hover:translate-x-1 transition-transform" />
        </button>
      )}

      {/* Results */}
      {hasResults && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Matched Jobs */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <h4 className="text-sm font-medium text-secondary">
                Matched Jobs ({jobMatches.length})
              </h4>
              {jobMatches.length > 0 && (
                allJobsInPipeline ? (
                  <Button size="sm" variant="secondary" disabled className="gap-1 h-7 text-xs">
                    <Check className="h-3 w-3" />
                    All in Pipeline
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleAddAllJobsToPipeline}
                    disabled={isAddingAllJobs}
                    className="gap-1 h-7 text-xs"
                  >
                    {isAddingAllJobs ? (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    ) : (
                      <Plus className="h-3 w-3" />
                    )}
                    Add All to Pipeline
                  </Button>
                )
              )}
            </div>
            {jobMatches.length > 0 ? (
              <div className="space-y-2">
                {jobMatches.map((match) => (
                  <HuntJobCard
                    key={match.job_id}
                    match={match}
                    job={jobs.get(match.job_id)}
                    isInPipeline={isJobInPipeline(match.job_id)}
                    pipelineStatus={getJobPipelineStatus(match.job_id)}
                    isEnriching={enrichingJobs.has(match.job_id)}
                    isAddingToPipeline={addingJobsToPipeline.has(match.job_id)}
                    onAddToPipeline={handleAddJobToPipeline}
                    onUpdateStatus={handleUpdateJobStatus}
                    onEnrich={handleEnrichJob}
                    onClick={handleJobClick}
                  />
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted py-4">No matching jobs found</p>
            )}
          </div>

          {/* Recommended Contacts */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <h4 className="text-sm font-medium text-secondary">
                Recommended Contacts ({contactMatches.length})
              </h4>
              {contactMatches.length > 0 && (
                allContactsEnrolled ? (
                  <Button size="sm" variant="secondary" disabled className="gap-1 h-7 text-xs">
                    <Check className="h-3 w-3" />
                    All Enrolled
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={handleEnrollAllContacts}
                    disabled={isEnrollingAllContacts}
                    className="gap-1 h-7 text-xs"
                  >
                    {isEnrollingAllContacts ? (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    ) : (
                      <Plus className="h-3 w-3" />
                    )}
                    Enroll All in Sequence
                  </Button>
                )
              )}
            </div>
            {contactMatches.length > 0 ? (
              <div className="space-y-2">
                {contactMatches.map((match) => (
                  <HuntContactCard
                    key={match.contact_id}
                    match={match}
                    contact={contacts.get(match.contact_id)}
                    sequenceExists={!!sequence}
                    enrollment={getContactEnrollment(match.contact_id)}
                    isEnriching={enrichingContacts.has(match.contact_id)}
                    isEnrolling={enrollingContacts.has(match.contact_id)}
                    onEnrollInSequence={handleEnrollContact}
                    onEnrich={handleEnrichContact}
                    onClick={handleContactClick}
                  />
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted py-4">No recommended contacts found</p>
            )}
          </div>
        </div>
      )}

      {/* Detail Modal */}
      {modalState?.type === 'job' && (
        <HuntDetailModal
          type="job"
          matchReason={modalState.match.reason}
          job={modalState.job}
          onClose={closeModal}
        />
      )}
      {modalState?.type === 'contact' && (
        <HuntDetailModal
          type="contact"
          matchReason={modalState.match.reason}
          contact={modalState.contact}
          onClose={closeModal}
        />
      )}
    </div>
  );
}

function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / (1000 * 60));
  const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffMins < 1) return 'just now';
  if (diffMins < 60) return `${diffMins} minute${diffMins === 1 ? '' : 's'} ago`;
  if (diffHours < 24) return `${diffHours} hour${diffHours === 1 ? '' : 's'} ago`;
  if (diffDays === 1) return 'yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  return date.toLocaleDateString();
}
