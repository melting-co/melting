import { useState, useMemo } from 'react';
import { Bookmark, ExternalLink, RefreshCw } from 'lucide-react';
import { Button, Input } from '@/components/ui';
import { cn } from '@/lib/utils';
import { mockTrackedJobs } from '@/mocks/jobs';
import { JobDetailPanel } from './JobDetailPanel';
import type { TrackedJob } from '@/types';

interface JobsTabProps {
  companyId: string;
}

export function JobsTab({ companyId }: JobsTabProps) {
  const [filter, setFilter] = useState('');
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);
  const [isEnrichingJob, setIsEnrichingJob] = useState(false);

  // Get jobs for this company
  const { savedJobs, allJobs } = useMemo(() => {
    const companyJobs = mockTrackedJobs.filter((j) => j.company_id === companyId);
    const saved = companyJobs.filter((j) => j.tracking);
    // For demo, we show some "unsaved" jobs too - in real app this would come from API
    const unsaved: TrackedJob[] = [
      {
        id: 'job-unsaved-1',
        company_id: companyId,
        title: 'Senior Frontend Engineer',
        department: 'Dashboard',
        location: 'San Francisco, CA',
        remote_policy: 'hybrid',
        salary_min: 170000,
        salary_max: 210000,
        salary_currency: 'USD',
        employment_type: 'full_time',
        url: 'https://stripe.com/jobs/frontend',
        posted_at: '2025-01-02T00:00:00Z',
        created_at: '2025-01-02T00:00:00Z',
        updated_at: '2025-01-02T00:00:00Z',
        tracking: undefined as never,
      },
      {
        id: 'job-unsaved-2',
        company_id: companyId,
        title: 'Product Manager',
        department: 'Payments',
        location: 'San Francisco, CA',
        remote_policy: 'hybrid',
        salary_min: 160000,
        salary_max: 200000,
        salary_currency: 'USD',
        employment_type: 'full_time',
        url: 'https://stripe.com/jobs/pm',
        posted_at: '2025-01-03T00:00:00Z',
        created_at: '2025-01-03T00:00:00Z',
        updated_at: '2025-01-03T00:00:00Z',
        tracking: undefined as never,
      },
    ];

    return { savedJobs: saved, allJobs: unsaved };
  }, [companyId]);

  const filteredSavedJobs = useMemo(() => {
    if (!filter) return savedJobs;
    const lowerFilter = filter.toLowerCase();
    return savedJobs.filter(
      (j) =>
        j.title.toLowerCase().includes(lowerFilter) ||
        j.department?.toLowerCase().includes(lowerFilter)
    );
  }, [savedJobs, filter]);

  const filteredAllJobs = useMemo(() => {
    if (!filter) return allJobs;
    const lowerFilter = filter.toLowerCase();
    return allJobs.filter(
      (j) =>
        j.title.toLowerCase().includes(lowerFilter) ||
        j.department?.toLowerCase().includes(lowerFilter)
    );
  }, [allJobs, filter]);

  if (savedJobs.length === 0 && allJobs.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <p className="text-primary font-medium mb-2">No jobs found yet</p>
        <p className="text-secondary text-sm mb-4">
          Click "Find Jobs" to discover open positions.
        </p>
        <Button>Find Jobs</Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Filter and refresh */}
      <div className="flex items-center gap-3">
        <Input
          placeholder="Filter jobs..."
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="flex-1"
        />
        <Button variant="secondary" size="sm">
          <RefreshCw className="h-4 w-4 mr-2" />
          Refresh
        </Button>
        <span className="text-xs text-muted">Updated 2h ago</span>
      </div>

      {/* Saved jobs */}
      {filteredSavedJobs.length > 0 && (
        <section>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
            Your Saved Jobs
            <span className="ml-2 text-muted">{filteredSavedJobs.length}</span>
          </h3>
          <div className="space-y-2">
            {filteredSavedJobs.map((job) => (
              <JobRow
                key={job.id}
                job={job}
                saved
                onClick={() => setSelectedJob(job)}
              />
            ))}
          </div>
        </section>
      )}

      {/* All jobs */}
      {filteredAllJobs.length > 0 && (
        <section>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
            All Jobs
            <span className="ml-2 text-muted">{filteredAllJobs.length}</span>
          </h3>
          <div className="space-y-2">
            {filteredAllJobs.map((job) => (
              <JobRow
                key={job.id}
                job={job}
                saved={false}
                onClick={() => setSelectedJob(job)}
              />
            ))}
          </div>
          <button className="mt-4 text-sm text-accent hover:text-accent-hover">
            Show 18 more jobs
          </button>
        </section>
      )}

      {/* Job Detail Panel */}
      <JobDetailPanel
        job={selectedJob}
        open={selectedJob !== null}
        onClose={() => setSelectedJob(null)}
        isEnriching={isEnrichingJob}
        onEnrich={async () => {
          if (!selectedJob) return;
          setIsEnrichingJob(true);
          try {
            // TODO: Call scraping service API to enrich job
            // await api.enrichJob(selectedJob.id);
            console.log('Enriching job:', selectedJob.id);
            // Simulate API call
            await new Promise(resolve => setTimeout(resolve, 2000));
            // TODO: Refresh job data after enrichment
          } catch (error) {
            console.error('Failed to enrich job:', error);
          } finally {
            setIsEnrichingJob(false);
          }
        }}
      />
    </div>
  );
}

interface JobRowProps {
  job: TrackedJob;
  saved: boolean;
  onClick: () => void;
}

function JobRow({ job, saved, onClick }: JobRowProps) {
  const locationCity = job.location?.split(',')[0];
  const locationParts: string[] = [];
  if (locationCity) locationParts.push(locationCity);
  if (job.remote_policy === 'remote') locationParts.push('Remote');
  else if (job.remote_policy === 'hybrid') locationParts.push('Hybrid');
  const formattedLocation = locationParts.join(' / ') || 'Location not specified';

  const formatJobSalary = () => {
    const min = job.salary_min;
    const max = job.salary_max;
    if (!min && !max) return null;
    const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
    if (min && max) return `${format(min)}-${format(max)}`;
    if (min) return `${format(min)}+`;
    return `Up to ${format(max!)}`;
  };

  const salary = formatJobSalary();

  return (
    <div
      onClick={onClick}
      className="flex items-start gap-3 p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors group cursor-pointer"
    >
      <span className={cn('mt-0.5', saved ? 'text-accent' : 'text-muted')}>
        <Bookmark className={cn('h-4 w-4', saved && 'fill-current')} />
      </span>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <h4 className="text-sm font-medium text-primary truncate">{job.title}</h4>
          {job.url && (
            <a
              href={job.url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="text-muted hover:text-secondary opacity-0 group-hover:opacity-100 transition-opacity"
            >
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
        <p className="text-xs text-secondary mt-0.5">
          {job.department && <span>{job.department}</span>}
          {job.department && ' - '}
          {formattedLocation}
          {salary && <span className="ml-2 text-muted">{salary}</span>}
        </p>
      </div>
      <Button
        variant={saved ? 'ghost' : 'secondary'}
        size="sm"
        onClick={(e) => e.stopPropagation()}
        className={cn(
          'opacity-0 group-hover:opacity-100 transition-opacity',
          saved && 'text-secondary'
        )}
      >
        {saved ? 'Unsave' : 'Save'}
      </Button>
    </div>
  );
}
