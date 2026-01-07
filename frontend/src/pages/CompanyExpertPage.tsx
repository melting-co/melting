import { useState } from 'react';
import { ArrowLeft, UserX } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { ThreeColumnLayout } from '@/components/layout/ThreeColumnLayout';
import { ContextSidebar } from '@/components/company/ContextSidebar';
import { CompanyCenter } from '@/components/company/CompanyCenter';
import { AgentChat } from '@/components/agent/AgentChat';
import { HuntChat } from '@/components/hunt/HuntChat';
import { useCompanyDetails } from '@/hooks/useCompanyDetails';
import { useHunt } from '@/hooks/useHunt';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';
import type { MeltingStatus } from '@/components/shared/MeltingSpinner';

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

interface CompanyExpertPageProps {
  companyId: string;
  highlightContactId?: string | null;
  initialTab?: 'discover' | 'pipeline' | 'research' | null;
  onBack: () => void;
  onOpenStudio?: (params: {
    contactId: string;
    companyId: string;
    jobId?: string;
    context?: StudioContext;
  }) => void;
}

export function CompanyExpertPage({ companyId, highlightContactId, initialTab, onBack, onOpenStudio }: CompanyExpertPageProps) {
  const {
    company,
    jobs,
    contacts,
    isLoading,
    error,
    refetch,
  } = useCompanyDetails(companyId);

  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();

  // Hunt state - shared between HuntResultsTab and HuntChat
  const huntState = useHunt({ companyId });

  // Loading states for Find buttons
  const [jobsStatus, setJobsStatus] = useState<MeltingStatus>('idle');
  const [contactsStatus, setContactsStatus] = useState<MeltingStatus>('idle');
  // Track active tab for conditional chat rendering
  // Format: "discover:hunt", "discover:jobs", "discover:contacts", "pipeline", "research"
  const [activeTab, setActiveTab] = useState('discover:hunt');

  // Subscribe to SSE for job scrape events
  const subscribeToJobEvents = () => {
    // EventSource automatically includes cookies for same-origin requests
    const eventSource = new EventSource(API_ENDPOINTS.COMPANIES.JOB_EVENTS(companyId));

    // Use addEventListener for named events (event: job_scrape)
    eventSource.addEventListener('job_scrape', (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.status === 'success') {
          setJobsStatus('success');
          toast({
            title: `Found ${data.job_count} jobs`,
            variant: 'default',
          });
          refetch();
          setTimeout(() => setJobsStatus('idle'), 2000);
        } else if (data.status === 'failed') {
          setJobsStatus('error');
          toast({
            title: 'Error',
            description: data.error || 'Failed to find jobs',
            variant: 'error',
          });
          setTimeout(() => setJobsStatus('idle'), 2000);
        }
        eventSource.close();
      } catch {
        // Ignore parse errors
      }
    });

    eventSource.onerror = () => {
      eventSource.close();
      // Don't show error - could just be connection timeout
    };
  };

  // Find jobs - calls the smart endpoint that auto-discovers job boards
  const handleFindJobs = async () => {
    setJobsStatus('loading');
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.DISCOVER_JOBS(companyId), {
        method: 'POST',
      });

      if (!response.ok) {
        throw new Error('Failed to find jobs');
      }

      const data = await response.json();

      // Check if scrape was queued (async) vs completed immediately (cache hit)
      if (data.data?.discovery_status === 'pending') {
        // Subscribe to SSE for completion event
        subscribeToJobEvents();
        toast({
          title: 'Finding jobs...',
          description: 'This may take a minute',
          variant: 'default',
        });
      } else {
        // Completed immediately (cache hit or sync scrape)
        setJobsStatus('success');
        toast({
          title: data.message || 'Jobs found',
          variant: 'default',
        });
        refetch();
        setTimeout(() => setJobsStatus('idle'), 2000);
      }
    } catch (err) {
      setJobsStatus('error');
      const message = err instanceof Error ? err.message : 'Failed to find jobs';
      toast({
        title: 'Error',
        description: message,
        variant: 'error',
      });
      setTimeout(() => setJobsStatus('idle'), 2000);
    }
  };

  // Find contacts - calls the smart endpoint that searches Apollo
  const handleFindContacts = async () => {
    setContactsStatus('loading');
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.DISCOVER_CONTACTS(companyId), {
        method: 'POST',
      });

      if (!response.ok) {
        throw new Error('Failed to find contacts');
      }

      const data = await response.json();
      setContactsStatus('success');
      toast({
        title: data.message || 'Contacts found',
        variant: 'default',
      });
      refetch(); // Refresh the contacts list
      setTimeout(() => setContactsStatus('idle'), 2000);
    } catch (err) {
      setContactsStatus('error');
      const message = err instanceof Error ? err.message : 'Failed to find contacts';
      toast({
        title: 'Error',
        description: message,
        variant: 'error',
      });
      setTimeout(() => setContactsStatus('idle'), 2000);
    }
  };


  const handleUntrack = async () => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.TRACK(companyId), {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error('Failed to untrack company');
      }

      toast({
        title: 'Company untracked',
        variant: 'default',
      });

      onBack();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to untrack company';
      toast({
        title: 'Error',
        description: message,
        variant: 'error',
      });
    }
  };

  const handleAgentError = (errorMessage: string) => {
    toast({
      title: 'Agent Error',
      description: errorMessage,
      variant: 'error',
    });
  };

  // Refetch data when agent writes to DB
  const handleDataChanged = (_dataType: 'jobs' | 'contacts' | 'messages') => {
    // Refetch to sync UI with DB
    refetch();
  };

  // Only show full-page loading on initial load (when we have no company data yet)
  // During refetch, keep the layout mounted so AgentChat doesn't reset
  if (isLoading && !company) {
    return (
      <div className="min-h-screen bg-background">
        <Header onBack={onBack} companyName="" onUntrack={() => {}} />
        <div className="flex items-center justify-center h-[calc(100vh-65px)]">
          <Spinner size="lg" />
        </div>
      </div>
    );
  }

  // Error state (only if we have no company data)
  if (!company) {
    return (
      <div className="min-h-screen bg-background">
        <Header onBack={onBack} companyName="" onUntrack={() => {}} />
        <div className="flex flex-col items-center justify-center h-[calc(100vh-65px)] text-center">
          <p className="text-error mb-4">{error || 'Company not found'}</p>
          <Button onClick={refetch} variant="secondary">
            Try Again
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background flex flex-col">
      <Header
        onBack={onBack}
        companyName={company.name}
        onUntrack={handleUntrack}
      />

      <main className="flex-1 p-4 overflow-hidden">
        <ThreeColumnLayout
          leftPanel={
            <ContextSidebar
              company={company}
              jobsCount={jobs.length}
              contactsCount={contacts.length}
              onFindJobs={handleFindJobs}
              onFindContacts={handleFindContacts}
              jobsStatus={jobsStatus}
              contactsStatus={contactsStatus}
            />
          }
          centerPanel={
            <CompanyCenter
              company={company}
              companyId={companyId}
              jobs={jobs}
              contacts={contacts}
              onFindJobs={handleFindJobs}
              onFindContacts={handleFindContacts}
              onRefetch={refetch}
              highlightContactId={highlightContactId}
              initialTab={initialTab}
              onActiveTabChange={setActiveTab}
              huntState={huntState}
              onOpenStudio={onOpenStudio}
            />
          }
          rightPanel={
            activeTab === 'discover:hunt' ? (
              <HuntChat
                companyName={company.name}
                huntState={huntState}
                onDataChanged={handleDataChanged}
              />
            ) : activeTab === 'research' ? (
              <AgentChat
                companyId={companyId}
                companyName={company.name}
                onError={handleAgentError}
                onDataChanged={handleDataChanged}
              />
            ) : null
          }
          className="h-[calc(100vh-65px-32px)]"
        />
      </main>
    </div>
  );
}

interface HeaderProps {
  onBack: () => void;
  companyName: string;
  onUntrack: () => void;
}

function Header({ onBack, companyName, onUntrack }: HeaderProps) {
  return (
    <header className="border-b border-border bg-surface px-6 py-4 flex-shrink-0">
      <div className="flex items-center justify-between max-w-full">
        <div className="flex items-center gap-4">
          <button
            onClick={onBack}
            className="flex items-center gap-1 text-sm text-secondary hover:text-primary transition-colors cursor-pointer"
          >
            <ArrowLeft className="h-4 w-4" />
            Dashboard
          </button>
          {companyName && (
            <>
              <span className="text-border">|</span>
              <h1 className="text-xl font-semibold text-primary">{companyName}</h1>
            </>
          )}
        </div>

        {companyName && (
          <Button
            variant="ghost"
            size="sm"
            onClick={onUntrack}
            className="text-secondary hover:text-error"
          >
            <UserX className="h-4 w-4 mr-1" />
            Untrack
          </Button>
        )}
      </div>
    </header>
  );
}
