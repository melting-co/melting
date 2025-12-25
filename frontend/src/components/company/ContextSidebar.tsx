import { Building2, Briefcase, Users, MapPin, Globe, Clock } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { MeltingSpinner, type MeltingStatus } from '@/components/shared/MeltingSpinner';
import type { TrackedCompany } from '@/types/company';

interface ContextSidebarProps {
  company: TrackedCompany;
  jobsCount: number;
  contactsCount: number;
  onFindJobs: () => void;
  onFindContacts: () => void;
  jobsStatus?: MeltingStatus;
  contactsStatus?: MeltingStatus;
}

export function ContextSidebar({
  company,
  jobsCount,
  contactsCount,
  onFindJobs,
  onFindContacts,
  jobsStatus = 'idle',
  contactsStatus = 'idle',
}: ContextSidebarProps) {
  // Use backend's combined location field, or construct from city/state/country
  const location = company.location || [company.city, company.state, company.country]
    .filter(Boolean)
    .join(', ');

  // Check if a career scrape is currently in progress (queued or processing)
  const isScrapeInProgress = company.job_scrape_status === 'queued' || company.job_scrape_status === 'processing';
  const isJobsButtonDisabled = jobsStatus === 'loading' || isScrapeInProgress;

  // Determine button text based on state
  const getJobsButtonText = () => {
    if (jobsStatus === 'loading') return 'Scraping...';
    if (company.job_scrape_status === 'queued') return 'Scraping...';
    if (company.job_scrape_status === 'processing') return 'Scraping...';
    return 'Find Jobs';
  };

  return (
    <div className="flex flex-col gap-4 h-full">
      {/* Company Info */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <Building2 className="h-4 w-4 text-accent" />
            Company
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-center gap-3">
            {company.logo_url ? (
              <img
                src={company.logo_url}
                alt={`${company.name} logo`}
                className="h-10 w-10 rounded-md object-contain bg-elevated"
              />
            ) : (
              <div className="h-10 w-10 rounded-md bg-elevated flex items-center justify-center">
                <Building2 className="h-5 w-5 text-muted" />
              </div>
            )}
            <div className="min-w-0">
              <p className="font-medium text-primary truncate">{company.name}</p>
              {company.domain && (
                <p className="text-xs text-secondary truncate">{company.domain}</p>
              )}
            </div>
          </div>

          <div className="space-y-2 text-sm">
            {company.industry && (
              <div className="flex items-center gap-2 text-secondary">
                <Briefcase className="h-3.5 w-3.5 flex-shrink-0" />
                <span className="truncate">{company.industry}</span>
              </div>
            )}
            {location && (
              <div className="flex items-center gap-2 text-secondary">
                <MapPin className="h-3.5 w-3.5 flex-shrink-0" />
                <span className="truncate">{location}</span>
              </div>
            )}
            {(company.employee_count || company.company_size) && (
              <div className="flex items-center gap-2 text-secondary">
                <Users className="h-3.5 w-3.5 flex-shrink-0" />
                <span>
                  {company.employee_count
                    ? `${company.employee_count.toLocaleString()} employees`
                    : company.company_size}
                </span>
              </div>
            )}
            {company.domain && (
              <div className="flex items-center gap-2 text-secondary">
                <Globe className="h-3.5 w-3.5 flex-shrink-0" />
                <a
                  href={`https://${company.domain}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-accent hover:underline truncate"
                >
                  {company.domain}
                </a>
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Jobs Section */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center justify-between text-base">
            <span className="flex items-center gap-2">
              <Briefcase className="h-4 w-4 text-accent" />
              Jobs
            </span>
            <span className="text-sm font-normal text-secondary">({jobsCount})</span>
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          <Button
            variant="secondary"
            size="sm"
            className="w-full gap-2"
            onClick={onFindJobs}
            disabled={isJobsButtonDisabled}
          >
            <MeltingSpinner status={isScrapeInProgress ? 'loading' : jobsStatus} />
            {getJobsButtonText()}
          </Button>
          {company.last_job_scrape_at && (
            <p className="text-xs text-muted flex items-center gap-1 justify-center">
              <Clock className="h-3 w-3" />
              Last searched: {formatRelativeDate(company.last_job_scrape_at)}
            </p>
          )}
        </CardContent>
      </Card>

      {/* Contacts Section */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center justify-between text-base">
            <span className="flex items-center gap-2">
              <Users className="h-4 w-4 text-accent" />
              Contacts
            </span>
            <span className="text-sm font-normal text-secondary">({contactsCount})</span>
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          <Button
            variant="secondary"
            size="sm"
            className="w-full gap-2"
            onClick={onFindContacts}
            disabled={contactsStatus === 'loading'}
          >
            <MeltingSpinner status={contactsStatus} />
            {contactsStatus === 'loading' ? 'Finding...' : 'Find Contacts'}
          </Button>
          {company.last_contacts_search_at && (
            <p className="text-xs text-muted flex items-center gap-1 justify-center">
              <Clock className="h-3 w-3" />
              Last searched: {formatRelativeDate(company.last_contacts_search_at)}
            </p>
          )}
        </CardContent>
      </Card>

    </div>
  );
}

function formatRelativeDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;
  return date.toLocaleDateString();
}
