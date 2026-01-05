import { useState, useEffect, useCallback, useRef } from 'react';
import { Sparkles, Loader2, Clock } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { HuntJobCard } from './HuntJobCard';
import { HuntContactCard } from './HuntContactCard';
import { HuntProgress } from './HuntProgress';
import { HuntDetailModal } from './HuntDetailModal';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useJobTracking } from '@/hooks/useJobTracking';
import { useContactTracking } from '@/hooks/useContactTracking';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Job } from '@/types/company';
import type { JobMatch, ContactMatch } from '@/types/hunt';
import type { UseHuntReturn } from '@/hooks/useHunt';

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
}

type ModalState =
  | { type: 'job'; match: JobMatch; job?: Job }
  | { type: 'contact'; match: ContactMatch; contact?: Contact }
  | null;

export function HuntResultsTab({ companyId, companyName, onRefetch, huntState }: HuntResultsTabProps) {
  const [jobs, setJobs] = useState<Map<string, Job>>(new Map());
  const [contacts, setContacts] = useState<Map<string, Contact>>(new Map());
  const [modalState, setModalState] = useState<ModalState>(null);
  const [enrichingJobs, setEnrichingJobs] = useState<Set<string>>(new Set());
  const [enrichingContacts, setEnrichingContacts] = useState<Set<string>>(new Set());

  const authenticatedFetch = useAuthenticatedFetch();
  const {
    trackJob,
    untrackJob,
    updateJobStatus,
    getJobStatus
  } = useJobTracking(companyId);
  const {
    trackContact,
    untrackContact,
    updateContactStatus,
    getContactStatus
  } = useContactTracking(companyId);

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
      {/* Header with Hunt Button */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-medium text-primary">Hunt Results</h3>
          <p className="text-sm text-secondary mt-1">
            AI-matched jobs and recommended contacts at {companyName}
          </p>
          {lastHuntedAt && !isHunting && (
            <p className="text-xs text-muted mt-1 flex items-center gap-1">
              <Clock className="h-3 w-3" />
              Last hunted: {formatRelativeTime(lastHuntedAt)}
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
              Hunting...
            </>
          ) : (
            <>
              <Sparkles className="h-4 w-4" />
              {hasResults ? 'Hunt Again' : 'Start Hunt'}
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
        <div className="text-center py-12">
          <div className="h-16 w-16 rounded-full bg-elevated flex items-center justify-center mx-auto mb-4">
            <Sparkles className="h-8 w-8 text-muted" />
          </div>
          <h4 className="text-lg font-medium text-primary mb-2">No hunt results yet</h4>
          <p className="text-secondary max-w-md mx-auto mb-4">
            Click "Start Hunt" to find jobs that match your profile and contacts who can help.
          </p>
        </div>
      )}

      {/* Results */}
      {hasResults && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Matched Jobs */}
          <div>
            <h4 className="text-sm font-medium text-secondary mb-3">
              Matched Jobs ({jobMatches.length})
            </h4>
            {jobMatches.length > 0 ? (
              <div className="space-y-2">
                {jobMatches.map((match) => (
                  <HuntJobCard
                    key={match.job_id}
                    match={match}
                    job={jobs.get(match.job_id)}
                    currentStatus={getJobStatus(match.job_id)}
                    isEnriching={enrichingJobs.has(match.job_id)}
                    onTrack={(id, s) => trackJob(id, s)}
                    onUpdateStatus={(id, s) => updateJobStatus(id, s)}
                    onUntrack={(id) => untrackJob(id)}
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
            <h4 className="text-sm font-medium text-secondary mb-3">
              Recommended Contacts ({contactMatches.length})
            </h4>
            {contactMatches.length > 0 ? (
              <div className="space-y-2">
                {contactMatches.map((match) => (
                  <HuntContactCard
                    key={match.contact_id}
                    match={match}
                    contact={contacts.get(match.contact_id)}
                    currentStatus={getContactStatus(match.contact_id)}
                    isEnriching={enrichingContacts.has(match.contact_id)}
                    onTrack={(id, s) => trackContact(id, s)}
                    onUpdateStatus={(id, s) => updateContactStatus(id, s)}
                    onUntrack={(id) => untrackContact(id)}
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
          jobStatus={getJobStatus(modalState.match.job_id)}
          onTrackJob={(s) => trackJob(modalState.match.job_id, s)}
          onUpdateJobStatus={(s) => updateJobStatus(modalState.match.job_id, s)}
          onUntrackJob={() => untrackJob(modalState.match.job_id)}
          onClose={closeModal}
        />
      )}
      {modalState?.type === 'contact' && (
        <HuntDetailModal
          type="contact"
          matchReason={modalState.match.reason}
          contact={modalState.contact}
          contactStatus={getContactStatus(modalState.match.contact_id)}
          onTrackContact={(s) => trackContact(modalState.match.contact_id, s)}
          onUpdateContactStatus={(s) => updateContactStatus(modalState.match.contact_id, s)}
          onUntrackContact={() => untrackContact(modalState.match.contact_id)}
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
