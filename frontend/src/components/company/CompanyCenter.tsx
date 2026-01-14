import { useState, useEffect } from 'react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { CompanyOverview } from './CompanyOverview';
import { CompanyResearchReport } from './CompanyResearchReport';
import { NewsSection } from './NewsSection';
import { JobsList } from './JobsList';
import { ContactsList } from './ContactsList';
import { HuntResultsTab } from '@/components/hunt/HuntResultsTab';
import { PipelineTab } from '@/components/pursuit/PipelineTab';
import { useSequence } from '@/hooks/useSequence';
import { useToast } from '@/contexts/ToastContext';
import { cn } from '@/lib/utils';
import type { TrackedCompany, Job } from '@/types/company';
import type { UseHuntReturn } from '@/hooks/useHunt';
import type { Contact } from './ContactsList';

type DiscoverSubTab = 'hunt' | 'jobs' | 'contacts';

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

interface CompanyCenterProps {
  company: TrackedCompany;
  companyId: string;
  jobs: Job[];
  contacts: Contact[];
  isLoadingJobs?: boolean;
  isLoadingContacts?: boolean;
  onFindJobs: () => void;
  onFindContacts: () => void;
  onRefetch?: () => void;
  highlightContactId?: string | null;
  highlightJobId?: string | null;
  initialTab?: 'discover' | 'pipeline' | 'research' | null;
  onActiveTabChange?: (tab: string) => void;
  huntState: UseHuntReturn;
  onOpenStudio?: (params: {
    contactId: string;
    companyId: string;
    jobId?: string;
    context?: StudioContext;
  }) => void;
}

export function CompanyCenter({
  company,
  companyId,
  jobs,
  contacts,
  isLoadingJobs = false,
  isLoadingContacts = false,
  onFindJobs,
  onFindContacts,
  onRefetch,
  highlightContactId,
  highlightJobId,
  initialTab,
  onActiveTabChange,
  huntState,
  onOpenStudio,
}: CompanyCenterProps) {
  // Determine initial tab based on props
  const getInitialTab = () => {
    // Use explicit initialTab if provided
    if (initialTab) return initialTab;
    // Switch to pipeline if highlighting a job/contact
    if (highlightContactId || highlightJobId) return 'pipeline';
    // Default to discover tab
    return 'discover';
  };

  const [activeTab, setActiveTab] = useState(getInitialTab);
  const [discoverSubTab, setDiscoverSubTab] = useState<DiscoverSubTab>('hunt');

  // Notify parent of initial tab state on mount
  useEffect(() => {
    if (activeTab === 'discover') {
      onActiveTabChange?.(`discover:${discoverSubTab}`);
    } else {
      onActiveTabChange?.(activeTab);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // Only on mount

  // Sequence state for contact enrollment
  const { enrollments, enrollContacts, refetch: refetchSequence } = useSequence(companyId);
  const { toast } = useToast();

  // Switch tab when initialTab prop changes (e.g., returning from studio)
  useEffect(() => {
    if (initialTab) {
      setActiveTab(initialTab);
    }
  }, [initialTab]);

  // Switch to pipeline tab when highlight props change
  useEffect(() => {
    if (highlightContactId || highlightJobId) {
      setActiveTab('pipeline');
    }
  }, [highlightContactId, highlightJobId]);

  // Notify parent when tab changes (include sub-tab for discover)
  const notifyTabChange = (mainTab: string, subTab?: DiscoverSubTab) => {
    if (mainTab === 'discover' && subTab) {
      onActiveTabChange?.(`discover:${subTab}`);
    } else {
      onActiveTabChange?.(mainTab);
    }
  };

  // Handle main tab change
  const handleTabChange = (tab: string) => {
    const validTab = tab as 'discover' | 'pipeline' | 'research';
    setActiveTab(validTab);
    if (tab === 'discover') {
      notifyTabChange(tab, discoverSubTab);
    } else {
      notifyTabChange(tab);
    }
  };

  // Handle discover sub-tab change
  const handleDiscoverSubTabChange = (subTab: DiscoverSubTab) => {
    setDiscoverSubTab(subTab);
    notifyTabChange('discover', subTab);
  };

  return (
    <div className="h-full flex flex-col">
      <Tabs value={activeTab} onValueChange={handleTabChange} className="flex-1 flex flex-col">
        <TabsList>
          <TabsTrigger value="discover">Discover</TabsTrigger>
          <TabsTrigger value="pipeline">Pipeline</TabsTrigger>
          <TabsTrigger value="research">Research</TabsTrigger>
        </TabsList>

        {/* Discover Tab - Hunt results + All Jobs + All Contacts */}
        <TabsContent value="discover" className="flex-1 overflow-hidden flex flex-col">
          {/* Sub-tabs */}
          <div className="flex gap-1 border-b border-border px-4 pt-2">
            <button
              onClick={() => handleDiscoverSubTabChange('hunt')}
              className={cn(
                'px-3 py-2 text-sm font-medium transition-colors relative cursor-pointer',
                discoverSubTab === 'hunt'
                  ? 'text-accent'
                  : 'text-secondary hover:text-primary'
              )}
            >
              Discovery
              {discoverSubTab === 'hunt' && (
                <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
              )}
            </button>
            <button
              onClick={() => handleDiscoverSubTabChange('jobs')}
              className={cn(
                'px-3 py-2 text-sm font-medium transition-colors relative cursor-pointer',
                discoverSubTab === 'jobs'
                  ? 'text-accent'
                  : 'text-secondary hover:text-primary'
              )}
            >
              All Jobs {jobs.length > 0 && `(${jobs.length})`}
              {discoverSubTab === 'jobs' && (
                <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
              )}
            </button>
            <button
              onClick={() => handleDiscoverSubTabChange('contacts')}
              className={cn(
                'px-3 py-2 text-sm font-medium transition-colors relative cursor-pointer',
                discoverSubTab === 'contacts'
                  ? 'text-accent'
                  : 'text-secondary hover:text-primary'
              )}
            >
              All Contacts {contacts.length > 0 && `(${contacts.length})`}
              {discoverSubTab === 'contacts' && (
                <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
              )}
            </button>
          </div>

          {/* Sub-tab content */}
          <div className="flex-1 overflow-y-auto p-4">
            {discoverSubTab === 'hunt' && (
              <HuntResultsTab
                companyId={companyId}
                companyName={company.name}
                onRefetch={onRefetch}
                huntState={huntState}
                onNavigateToPipeline={() => handleTabChange('pipeline')}
              />
            )}
            {discoverSubTab === 'jobs' && (
              <JobsList
                jobs={jobs}
                companyId={companyId}
                isLoading={isLoadingJobs}
                onFindJobs={onFindJobs}
                onRefetch={onRefetch}
                lastJobScrapeAt={company.last_job_scrape_at}
              />
            )}
            {discoverSubTab === 'contacts' && (
              <ContactsList
                contacts={contacts}
                companyId={companyId}
                companyName={company.name}
                companyDomain={company.domain}
                isLoading={isLoadingContacts}
                onFindContacts={onFindContacts}
                lastContactsSearchAt={company.last_contacts_search_at}
                highlightContactId={highlightContactId}
                enrollments={enrollments}
                onEnrollContact={async (contactId) => {
                  const result = await enrollContacts([contactId]);
                  if (result.contacts_no_email.length > 0) {
                    toast({
                      title: 'Contact has no email',
                      description: 'Cannot add to sequence without an email address.',
                      variant: 'error',
                    });
                  }
                  await refetchSequence();
                }}
                onNavigateToPipeline={() => handleTabChange('pipeline')}
              />
            )}
          </div>
        </TabsContent>

        {/* Pipeline Tab - Jobs kanban + Outreach list */}
        <TabsContent value="pipeline" className="flex-1 overflow-hidden p-4">
          <PipelineTab
            companyId={companyId}
            onAddJob={onFindJobs}
            onOpenStudio={onOpenStudio}
            company={company}
          />
        </TabsContent>

        {/* Research Tab - Company overview, research report, news */}
        <TabsContent value="research" className="flex-1 overflow-y-auto">
          <div className="space-y-6">
            <CompanyOverview company={company} />
            <CompanyResearchReport companyId={companyId} companyName={company.name} />
            <NewsSection companyId={companyId} companyName={company.name} />
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
