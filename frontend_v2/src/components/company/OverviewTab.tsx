import { Link } from 'react-router-dom';
import { Briefcase, MessageSquare, Search, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui';
import { useDiscoverJobs, useSearchContacts, useCompanyOutreach } from '@/hooks';
import type { Company, Job, Contact } from '@/types';

interface OverviewTabProps {
  company: Company;
  companyId: string;
  jobs?: Job[];
  contacts?: Contact[];
  onRefreshJobs?: () => void;
  onRefreshContacts?: () => void;
}

export function OverviewTab({ company, companyId, jobs = [], contacts = [], onRefreshJobs, onRefreshContacts }: OverviewTabProps) {
  // Pass onRefreshJobs to hook - SSE will call it when job discovery completes
  const { discoverJobs, isDiscovering } = useDiscoverJobs(onRefreshJobs);
  const { searchContacts, isSearching } = useSearchContacts();
  const { pendingDrafts } = useCompanyOutreach(companyId);

  const handleDiscoverJobs = async () => {
    await discoverJobs(companyId);
    // SSE subscription will trigger onRefreshJobs when jobs are ready
  };

  const handleSearchContacts = async () => {
    const result = await searchContacts(companyId);
    if (result && onRefreshContacts) {
      onRefreshContacts();
    }
  };
  // Use passed jobs/contacts data
  const jobCount = jobs.length;
  const contactCount = contacts.length;

  return (
    <div className="space-y-6">
      {/* Company Description */}
      {company.description && (
        <div className="rounded-lg border border-border bg-surface p-5">
          <p className="text-sm text-secondary leading-relaxed">
            {company.description}
          </p>
        </div>
      )}

      {/* Activity Summary with details */}
      <div className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Your Activity
        </h3>
        <div className="grid grid-cols-3 gap-4">
          {/* Jobs */}
          <Link
            to={`/company/${companyId}?tab=jobs`}
            className="group text-center p-4 rounded-lg bg-elevated hover:bg-elevated-hover transition-colors"
          >
            <p className="text-2xl font-semibold text-primary">
              {jobCount}
            </p>
            <p className="text-sm text-secondary">jobs found</p>
          </Link>

          {/* Contacts */}
          <Link
            to={`/company/${companyId}?tab=contacts`}
            className="group text-center p-4 rounded-lg bg-elevated hover:bg-elevated-hover transition-colors"
          >
            <p className="text-2xl font-semibold text-primary">
              {contactCount}
            </p>
            <p className="text-sm text-secondary">contacts</p>
          </Link>

          {/* Outreach */}
          <Link
            to={`/company/${companyId}?tab=outreach`}
            className="group text-center p-4 rounded-lg bg-elevated hover:bg-elevated-hover transition-colors"
          >
            <p className="text-2xl font-semibold text-primary">
              {pendingDrafts.length}
            </p>
            <p className="text-sm text-secondary">drafts ready</p>
          </Link>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="flex items-center gap-3">
        <Button variant="secondary" onClick={handleDiscoverJobs} disabled={isDiscovering}>
          {isDiscovering ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <Briefcase className="h-4 w-4 mr-2" />
          )}
          {isDiscovering ? 'Discovering...' : 'Find Jobs'}
        </Button>
        <Button variant="secondary" onClick={handleSearchContacts} disabled={isSearching}>
          {isSearching ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <MessageSquare className="h-4 w-4 mr-2" />
          )}
          {isSearching ? 'Searching...' : 'Find Contacts'}
        </Button>
        <Button variant="secondary">
          <Search className="h-4 w-4 mr-2" />
          Research with Claude
        </Button>
      </div>
    </div>
  );
}
