import { useState, useEffect } from 'react';
import { Building2, Sparkles, Loader2, ChevronDown, ChevronUp } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { HuntJobCard } from './HuntJobCard';
import { HuntContactCard } from './HuntContactCard';
import { HuntDetailModal } from './HuntDetailModal';
import { useHunt } from '@/hooks/useHunt';
import { useJobTracking } from '@/hooks/useJobTracking';
import { useContactTracking } from '@/hooks/useContactTracking';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedCompany, Job } from '@/types/company';
import type { JobMatch, ContactMatch } from '@/types/hunt';

interface Contact {
  id: string;
  name: string;
  title?: string;
  email?: string;
  linkedin_url?: string;
}

interface HuntCompanyCardProps {
  company: TrackedCompany;
  onCompanyClick?: (companyId: string) => void;
}

type ModalState =
  | { type: 'job'; match: JobMatch; job?: Job }
  | { type: 'contact'; match: ContactMatch; contact?: Contact }
  | null;

export function HuntCompanyCard({ company, onCompanyClick }: HuntCompanyCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [jobs, setJobs] = useState<Map<string, Job>>(new Map());
  const [contacts, setContacts] = useState<Map<string, Contact>>(new Map());
  const [modalState, setModalState] = useState<ModalState>(null);

  const authenticatedFetch = useAuthenticatedFetch();
  const {
    trackJob,
    untrackJob,
    updateJobStatus,
    getJobStatus
  } = useJobTracking(company.id);
  const {
    trackContact,
    untrackContact,
    updateContactStatus,
    getContactStatus
  } = useContactTracking(company.id);
  const {
    status,
    currentStep,
    jobMatches,
    contactMatches,
    error,
    startHunt,
    reset,
  } = useHunt({ companyId: company.id });

  const isHunting = status === 'hunting';
  const hasResults = jobMatches.length > 0 || contactMatches.length > 0;

  // Fetch job details for matched jobs
  useEffect(() => {
    const fetchJobs = async () => {
      if (jobMatches.length === 0) return;

      try {
        const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.JOBS(company.id));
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
  }, [jobMatches.length, company.id, authenticatedFetch]);

  // Fetch contact details for matched contacts
  useEffect(() => {
    const fetchContacts = async () => {
      if (contactMatches.length === 0) return;

      try {
        const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.CONTACTS(company.id));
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
  }, [contactMatches.length, company.id, authenticatedFetch]);

  const handleHunt = async () => {
    reset();
    setIsExpanded(true);
    await startHunt(company.id);
  };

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

  const getStatusBadge = () => {
    if (status === 'hunting') {
      return <Badge variant="warning">Hunting...</Badge>;
    }
    if (status === 'complete' && hasResults) {
      return <Badge variant="success">Complete</Badge>;
    }
    if (status === 'error') {
      return <Badge variant="error">Error</Badge>;
    }
    return null;
  };

  return (
    <>
      <Card className="overflow-hidden">
        {/* Header */}
        <div
          className="p-4 flex items-center gap-4 cursor-pointer hover:bg-elevated/50 transition-colors"
          onClick={() => hasResults && setIsExpanded(!isExpanded)}
        >
          {company.logo_url ? (
            <img
              src={company.logo_url}
              alt={`${company.name} logo`}
              className="h-12 w-12 rounded-lg object-contain bg-elevated"
            />
          ) : (
            <div className="h-12 w-12 rounded-lg bg-elevated flex items-center justify-center">
              <Building2 className="h-6 w-6 text-muted" />
            </div>
          )}

          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2">
              <h3
                className="text-lg font-medium text-primary truncate hover:text-accent cursor-pointer"
                onClick={(e) => {
                  e.stopPropagation();
                  onCompanyClick?.(company.id);
                }}
              >
                {company.name}
              </h3>
              {getStatusBadge()}
            </div>
            {currentStep && status === 'hunting' && (
              <p className="text-xs text-secondary mt-1">{currentStep.message}</p>
            )}
            {status === 'complete' && hasResults && (
              <p className="text-xs text-secondary mt-1">
                {jobMatches.length} matched jobs, {contactMatches.length} recommended contacts
              </p>
            )}
            {status === 'idle' && (
              <p className="text-xs text-muted mt-1">Click Hunt to find matching jobs and contacts</p>
            )}
            {error && (
              <p className="text-xs text-error mt-1">{error}</p>
            )}
          </div>

          <div className="flex items-center gap-2">
            <Button
              onClick={(e) => {
                e.stopPropagation();
                handleHunt();
              }}
              disabled={isHunting}
              size="sm"
            >
              {isHunting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Hunting...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  Hunt
                </>
              )}
            </Button>

            {hasResults && (
              <Button
                variant="ghost"
                size="icon"
                onClick={(e) => {
                  e.stopPropagation();
                  setIsExpanded(!isExpanded);
                }}
              >
                {isExpanded ? (
                  <ChevronUp className="h-4 w-4" />
                ) : (
                  <ChevronDown className="h-4 w-4" />
                )}
              </Button>
            )}
          </div>
        </div>

        {/* Results (expandable) */}
        {isExpanded && hasResults && (
          <CardContent className="border-t border-border pt-4">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Matched Jobs */}
              {jobMatches.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-secondary mb-3">
                    Matched Jobs ({jobMatches.length})
                  </h4>
                  <div className="space-y-2">
                    {jobMatches.map((match) => (
                      <HuntJobCard
                        key={match.job_id}
                        match={match}
                        job={jobs.get(match.job_id)}
                        currentStatus={getJobStatus(match.job_id)}
                        onTrack={(id, s) => trackJob(id, s)}
                        onUpdateStatus={(id, s) => updateJobStatus(id, s)}
                        onUntrack={(id) => untrackJob(id)}
                        onClick={handleJobClick}
                      />
                    ))}
                  </div>
                </div>
              )}

              {/* Recommended Contacts */}
              {contactMatches.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-secondary mb-3">
                    Recommended Contacts ({contactMatches.length})
                  </h4>
                  <div className="space-y-2">
                    {contactMatches.map((match) => (
                      <HuntContactCard
                        key={match.contact_id}
                        match={match}
                        contact={contacts.get(match.contact_id)}
                        currentStatus={getContactStatus(match.contact_id)}
                        onTrack={(id, s) => trackContact(id, s)}
                        onUpdateStatus={(id, s) => updateContactStatus(id, s)}
                        onUntrack={(id) => untrackContact(id)}
                        onClick={handleContactClick}
                      />
                    ))}
                  </div>
                </div>
              )}
            </div>
          </CardContent>
        )}

        {/* Loading state while hunting */}
        {isExpanded && status === 'hunting' && !hasResults && (
          <CardContent className="border-t border-border pt-4">
            <div className="flex items-center justify-center py-8 text-muted">
              <Loader2 className="h-5 w-5 animate-spin mr-2" />
              <span>Finding matches...</span>
            </div>
          </CardContent>
        )}
      </Card>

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
    </>
  );
}
