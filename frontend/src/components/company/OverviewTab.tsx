import { Link } from 'react-router-dom';
import { Briefcase, MessageSquare, Search, Loader2, Rss } from 'lucide-react';
import { Button } from '@/components/ui';
import { useDiscoverJobs, useSearchContacts, useCompanyNews } from '@/hooks';
import type { Company, Job, Contact, PendingDraft } from '@/types';

interface OverviewTabProps {
  company: Company;
  companyId: string;
  jobs?: Job[];
  contacts?: Contact[];
  pendingDrafts?: PendingDraft[];
  onRefreshJobs?: () => void;
  onRefreshContacts?: () => void;
}

export function OverviewTab({ company, companyId, jobs = [], contacts = [], pendingDrafts = [], onRefreshJobs, onRefreshContacts }: OverviewTabProps) {
  // Pass onRefreshJobs to hook - SSE will call it when job discovery completes
  const { discoverJobs, isDiscovering } = useDiscoverJobs(onRefreshJobs);
  const { searchContacts, isSearching } = useSearchContacts();
  const { news, isDiscovering: isDiscoveringNews, discoverNews } = useCompanyNews(companyId);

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

  const handleDiscoverNews = async () => {
    await discoverNews();
  };

  // Use passed jobs/contacts data
  const jobCount = jobs.length;
  const contactCount = contacts.length;
  const newsCount = news.length;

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
            to={`/companies/${companyId}?tab=jobs`}
            className="group text-center p-4 rounded-lg bg-elevated hover:bg-elevated-hover transition-colors"
          >
            <p className="text-2xl font-semibold text-primary">
              {jobCount}
            </p>
            <p className="text-sm text-secondary">jobs found</p>
          </Link>

          {/* Contacts */}
          <Link
            to={`/companies/${companyId}?tab=contacts`}
            className="group text-center p-4 rounded-lg bg-elevated hover:bg-elevated-hover transition-colors"
          >
            <p className="text-2xl font-semibold text-primary">
              {contactCount}
            </p>
            <p className="text-sm text-secondary">contacts</p>
          </Link>

          {/* Outreach */}
          <Link
            to={`/companies/${companyId}?tab=outreach`}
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
      <div className="grid grid-cols-2 gap-3">
        <Button variant="secondary" onClick={handleDiscoverJobs} disabled={isDiscovering}>
          {isDiscovering ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <Briefcase className="h-4 w-4 mr-2" />
          )}
          {isDiscovering ? 'Discovering...' : (jobCount > 0 ? 'Scan for New Jobs' : 'Find Jobs')}
        </Button>
        <Button variant="secondary" onClick={handleSearchContacts} disabled={isSearching}>
          {isSearching ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <MessageSquare className="h-4 w-4 mr-2" />
          )}
          {isSearching ? 'Searching...' : (contactCount > 0 ? 'Scan for New Contacts' : 'Find Contacts')}
        </Button>
        <Button variant="secondary" onClick={handleDiscoverNews} disabled={isDiscoveringNews}>
          {isDiscoveringNews ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <Rss className="h-4 w-4 mr-2" />
          )}
          {isDiscoveringNews ? 'Discovering...' : (newsCount > 0 ? 'Scan for News' : 'Discover News')}
        </Button>
        <Link to={`/companies/${companyId}?tab=research`}>
          <Button variant="secondary" className="w-full">
            <Search className="h-4 w-4 mr-2" />
            Research Company with AI Assistant
          </Button>
        </Link>
      </div>
    </div>
  );
}
