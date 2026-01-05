import { useState, useEffect } from 'react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { CompanyOverview } from './CompanyOverview';
import { CompanyResearchReport } from './CompanyResearchReport';
import { NewsSection } from './NewsSection';
import { JobsList } from './JobsList';
import { ContactsList, type Contact } from './ContactsList';
import { MessagesList } from './MessagesList';
import { HuntResultsTab } from '@/components/hunt/HuntResultsTab';
import type { TrackedCompany, Job } from '@/types/company';
import type { UseHuntReturn } from '@/hooks/useHunt';

interface CompanyCenterProps {
  company: TrackedCompany;
  companyId: string;
  jobs: Job[];
  contacts: Contact[];
  messagesCount: number;
  isLoadingJobs: boolean;
  isLoadingContacts: boolean;
  isLoadingMessages: boolean;
  onFindJobs: () => void;
  onFindContacts: () => void;
  onRefetch?: () => void;
  highlightContactId?: string | null;
  highlightJobId?: string | null;
  onActiveTabChange?: (tab: string) => void;
  huntState: UseHuntReturn;
}

export function CompanyCenter({
  company,
  companyId,
  jobs,
  contacts,
  messagesCount,
  isLoadingJobs,
  isLoadingContacts,
  isLoadingMessages,
  onFindJobs,
  onFindContacts,
  onRefetch,
  highlightContactId,
  highlightJobId,
  onActiveTabChange,
  huntState,
}: CompanyCenterProps) {
  // Determine initial tab based on highlight props
  const getInitialTab = () => {
    if (highlightContactId) return 'contacts';
    if (highlightJobId) return 'jobs';
    return 'overview';
  };

  const [activeTab, setActiveTab] = useState(getInitialTab);
  const [localHighlightJobId, setLocalHighlightJobId] = useState<string | null>(highlightJobId ?? null);
  const [localHighlightContactId, setLocalHighlightContactId] = useState<string | null>(highlightContactId ?? null);

  // Switch to contacts tab when highlightContactId changes (from external navigation)
  useEffect(() => {
    if (highlightContactId) {
      setActiveTab('contacts');
      setLocalHighlightContactId(highlightContactId);
    }
  }, [highlightContactId]);

  // Switch to jobs tab when highlightJobId changes (from external navigation)
  useEffect(() => {
    if (highlightJobId) {
      setActiveTab('jobs');
      setLocalHighlightJobId(highlightJobId);
    }
  }, [highlightJobId]);

  // Notify parent when tab changes
  const handleTabChange = (tab: string) => {
    setActiveTab(tab);
    onActiveTabChange?.(tab);
  };

  return (
    <div className="h-full flex flex-col">
      <Tabs value={activeTab} onValueChange={handleTabChange} className="flex-1 flex flex-col">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="hunt">My Hunt</TabsTrigger>
          <TabsTrigger value="jobs">
            Jobs {jobs.length > 0 && `(${jobs.length})`}
          </TabsTrigger>
          <TabsTrigger value="contacts">
            Contacts {contacts.length > 0 && `(${contacts.length})`}
          </TabsTrigger>
          <TabsTrigger value="messages">
            Messages {messagesCount > 0 && `(${messagesCount})`}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="flex-1 overflow-y-auto">
          <div className="space-y-6">
            <CompanyOverview company={company} />
            <CompanyResearchReport companyId={companyId} companyName={company.name} />
            <NewsSection companyId={companyId} companyName={company.name} />
          </div>
        </TabsContent>

        <TabsContent value="hunt" className="flex-1 overflow-y-auto">
          <HuntResultsTab
            companyId={companyId}
            companyName={company.name}
            onRefetch={onRefetch}
            huntState={huntState}
          />
        </TabsContent>

        <TabsContent value="jobs" className="flex-1 overflow-y-auto">
          <JobsList
            jobs={jobs}
            companyId={companyId}
            isLoading={isLoadingJobs}
            onFindJobs={onFindJobs}
            onRefetch={onRefetch}
            lastJobScrapeAt={company.last_job_scrape_at}
            highlightJobId={localHighlightJobId}
          />
        </TabsContent>

        <TabsContent value="contacts" className="flex-1 overflow-y-auto">
          <ContactsList
            contacts={contacts}
            companyId={companyId}
            companyName={company.name}
            isLoading={isLoadingContacts}
            onFindContacts={onFindContacts}
            onRefetch={onRefetch}
            highlightContactId={localHighlightContactId}
            lastContactsSearchAt={company.last_contacts_search_at}
          />
        </TabsContent>

        <TabsContent value="messages" className="flex-1 overflow-y-auto">
          <MessagesList companyId={companyId} isLoading={isLoadingMessages} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
