import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { CompanyOverview } from './CompanyOverview';
import { JobsList, type Job } from './JobsList';
import { ContactsList, type Contact } from './ContactsList';
import type { TrackedCompany } from '@/types/company';

interface CompanyCenterProps {
  company: TrackedCompany;
  companyId: string;
  jobs: Job[];
  contacts: Contact[];
  isLoadingJobs: boolean;
  isLoadingContacts: boolean;
  onFindJobs: () => void;
  onFindContacts: () => void;
}

export function CompanyCenter({
  company,
  companyId,
  jobs,
  contacts,
  isLoadingJobs,
  isLoadingContacts,
  onFindJobs,
  onFindContacts,
}: CompanyCenterProps) {
  return (
    <div className="h-full flex flex-col">
      <Tabs defaultValue="overview" className="flex-1 flex flex-col">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="jobs">
            Jobs {jobs.length > 0 && `(${jobs.length})`}
          </TabsTrigger>
          <TabsTrigger value="contacts">
            Contacts {contacts.length > 0 && `(${contacts.length})`}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="flex-1 overflow-y-auto">
          <CompanyOverview company={company} />
        </TabsContent>

        <TabsContent value="jobs" className="flex-1 overflow-y-auto">
          <JobsList
            jobs={jobs}
            companyId={companyId}
            isLoading={isLoadingJobs}
            onFindJobs={onFindJobs}
          />
        </TabsContent>

        <TabsContent value="contacts" className="flex-1 overflow-y-auto">
          <ContactsList
            contacts={contacts}
            companyId={companyId}
            isLoading={isLoadingContacts}
            onFindContacts={onFindContacts}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}
