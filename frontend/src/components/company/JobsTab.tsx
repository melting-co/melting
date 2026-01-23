import { useState, useMemo, useCallback } from 'react';
import { Briefcase, ExternalLink, RefreshCw, Loader2, Check, Search } from 'lucide-react';
import { Button, Input } from '@/components/ui';
import { JobDetailPanel } from './JobDetailPanel';
import { CompanyJobsKanban } from './CompanyJobsKanban';
import { useTrackJob, useDiscoverJobs, useTrackedJobIds, useEnrichJob, type TrackedJobRecord } from '@/hooks';
import type { Job, TrackedJob, JobTrackingStatus } from '@/types';

// 24 hours in milliseconds
const COOLDOWN_MS = 24 * 60 * 60 * 1000;

/** Check if the last scrape was within the cooldown period */
function isWithinCooldown(lastScrapeAt?: string): boolean {
  if (!lastScrapeAt) return false;
  const lastScrape = new Date(lastScrapeAt).getTime();
  const now = Date.now();
  return now - lastScrape < COOLDOWN_MS;
}

/** Format time since last scrape */
function formatTimeSinceScrape(lastScrapeAt: string): string {
  const lastScrape = new Date(lastScrapeAt).getTime();
  const now = Date.now();
  const hoursAgo = Math.floor((now - lastScrape) / (1000 * 60 * 60));

  if (hoursAgo < 1) return 'less than an hour ago';
  if (hoursAgo === 1) return '1 hour ago';
  if (hoursAgo < 24) return `${hoursAgo} hours ago`;
  return new Date(lastScrapeAt).toLocaleDateString();
}

interface JobsTabProps {
  companyId: string;
  jobs?: Job[];
  isLoading?: boolean;
  onRefresh?: () => void;
  /** When jobs were last scraped (for 24-hour cooldown) */
  lastJobsScrapeAt?: string;
}

type JobViewMode = 'all' | 'saved';

export function JobsTab({ companyId, jobs = [], isLoading = false, onRefresh, lastJobsScrapeAt }: JobsTabProps) {
  const [filter, setFilter] = useState('');
  const [selectedJob, setSelectedJob] = useState<Job | TrackedJob | null>(null);
  const [viewMode, setViewMode] = useState<JobViewMode>('all');

  // Fetch tracked job IDs and tracking data from API
  const { trackedJobIds, trackingData, refetch: refetchTrackedJobs } = useTrackedJobIds(companyId);
  // Local state to optimistically update UI before API confirms
  const [optimisticSavedIds, setOptimisticSavedIds] = useState<Set<string>>(new Set());
  // Local tracking data updates (for optimistic notes updates)
  const [localTrackingUpdates, setLocalTrackingUpdates] = useState<Map<string, Partial<TrackedJobRecord>>>(new Map());

  const { trackJob, updateStatus, isLoading: isSaving } = useTrackJob();
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);
  // Pass onRefresh to hook - it will be called when SSE receives job_scrape completion
  const { discoverJobs, isDiscovering, error: discoveryError } = useDiscoverJobs(onRefresh);

  // Job enrichment with SSE - callback updates selectedJob and refreshes jobs list
  const { enrichJob, isEnriching: isEnrichingJob } = useEnrichJob((enrichedJob) => {
    // Update selected job immediately, preserving tracking data
    setSelectedJob((prev) => {
      if (prev && 'tracking' in prev) {
        return { ...enrichedJob, tracking: prev.tracking } as TrackedJob;
      }
      return enrichedJob;
    });

    // Refresh jobs list from DB so enrichment persists when re-selecting
    onRefresh?.();
  });

  // Combine tracked IDs from API with optimistic updates
  const savedJobIds = useMemo(() => {
    const combined = new Set(trackedJobIds);
    optimisticSavedIds.forEach((id) => combined.add(id));
    return combined;
  }, [trackedJobIds, optimisticSavedIds]);

  const handleSaveJob = useCallback(async (jobId: string) => {
    // Optimistic update
    setOptimisticSavedIds((prev) => new Set(prev).add(jobId));

    const result = await trackJob({ jobId });
    if (!result) {
      // Rollback on failure
      setOptimisticSavedIds((prev) => {
        const next = new Set(prev);
        next.delete(jobId);
        return next;
      });
    } else {
      // Update selectedJob to be a TrackedJob so panel shows "Saved" state
      setSelectedJob((prev) => {
        if (prev && prev.id === jobId) {
          return {
            ...prev,
            tracking: {
              status: 'saved' as const,
              applied_at: null,
              interview_date: null,
              notes: null,
              offer: null,
              created_at: new Date().toISOString(),
            },
          } as TrackedJob;
        }
        return prev;
      });
      // Refetch to sync with server
      refetchTrackedJobs();
    }
  }, [trackJob, refetchTrackedJobs]);

  const handleDiscoverJobs = async () => {
    await discoverJobs(companyId);
    // SSE subscription will trigger onRefresh when jobs are ready
  };


  const handleUpdateStatus = useCallback(async (jobId: string, status: JobTrackingStatus) => {
    setIsUpdatingStatus(true);
    try {
      const result = await updateStatus({ jobId, status });
      if (result) {
        // Update local tracking data
        setLocalTrackingUpdates((prev) => {
          const next = new Map(prev);
          next.set(jobId, { ...prev.get(jobId), status });
          return next;
        });
        // Update selectedJob
        setSelectedJob((prev) => {
          if (prev && prev.id === jobId && 'tracking' in prev) {
            return {
              ...prev,
              tracking: { ...prev.tracking, status },
            } as TrackedJob;
          }
          return prev;
        });
        // Refetch tracking data to update kanban view
        refetchTrackedJobs();
      }
    } finally {
      setIsUpdatingStatus(false);
    }
  }, [updateStatus, refetchTrackedJobs]);

  /**
   * Convert a Job to TrackedJob by merging tracking data.
   * Returns plain Job if not tracked.
   */
  const getJobWithTracking = useCallback((job: Job): Job | TrackedJob => {
    const tracking = trackingData.get(job.id);
    const localUpdates = localTrackingUpdates.get(job.id);

    if (!tracking && !localUpdates) {
      return job;
    }

    // Merge API tracking data with local updates
    const mergedTracking = {
      status: (localUpdates?.status ?? tracking?.status ?? 'saved') as JobTrackingStatus,
      notes: localUpdates?.notes ?? tracking?.notes ?? null,
      applied_at: tracking?.applied_at ?? null,
      interview_date: tracking?.interview_date ?? null,
      offer: tracking?.offer ?? null,
    };

    return {
      ...job,
      tracking: mergedTracking,
    } as TrackedJob;
  }, [trackingData, localTrackingUpdates]);

  const handleSelectJob = useCallback((job: Job) => {
    setSelectedJob(getJobWithTracking(job));
  }, [getJobWithTracking]);

  // Filter jobs by search term and view mode
  const filteredJobs = useMemo(() => {
    let result = jobs;

    // Filter by view mode
    if (viewMode === 'saved') {
      result = result.filter((j) => savedJobIds.has(j.id));
    }

    // Filter by search term
    if (filter) {
      const lowerFilter = filter.toLowerCase();
      result = result.filter(
        (j) =>
          j.title.toLowerCase().includes(lowerFilter) ||
          j.department?.toLowerCase().includes(lowerFilter)
      );
    }

    return result;
  }, [jobs, filter, viewMode, savedJobIds]);

  // Count of saved jobs for badge
  const savedJobCount = useMemo(() => {
    return jobs.filter((j) => savedJobIds.has(j.id)).length;
  }, [jobs, savedJobIds]);

  // Loading state
  if (isLoading) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 flex items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted" />
      </div>
    );
  }

  // Check cooldown status
  const inCooldown = isWithinCooldown(lastJobsScrapeAt);

  // Empty state - differentiate between "never searched" and "searched but empty"
  if (jobs.length === 0) {
    const hasSearchedBefore = !!lastJobsScrapeAt;

    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <Briefcase className="h-8 w-8 text-muted mx-auto mb-3" />
        {hasSearchedBefore ? (
          <>
            <p className="text-primary font-medium mb-2">No jobs found</p>
            <p className="text-secondary text-sm mb-4">
              This company doesn't appear to have any open positions right now.
            </p>
            {lastJobsScrapeAt && (
              <p className="text-xs text-muted mb-4">
                Last checked {formatTimeSinceScrape(lastJobsScrapeAt)}
              </p>
            )}
          </>
        ) : (
          <>
            <p className="text-primary font-medium mb-2">No jobs found yet</p>
            <p className="text-secondary text-sm mb-4">
              Click "Find Jobs" to discover open positions.
            </p>
          </>
        )}
        {discoveryError && (
          <p className="text-red-500 text-sm mb-4">{discoveryError}</p>
        )}
        <Button onClick={handleDiscoverJobs} disabled={isDiscovering || inCooldown}>
          {isDiscovering ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Discovering...
            </>
          ) : (
            <>
              <Search className="h-4 w-4 mr-2" />
              {hasSearchedBefore ? 'Check Again' : 'Find Jobs'}
            </>
          )}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Last discovered indicator */}
      {lastJobsScrapeAt && (
        <p className="text-sm text-muted" title={new Date(lastJobsScrapeAt).toLocaleString()}>
          Last discovered {formatTimeSinceScrape(lastJobsScrapeAt)}
          {inCooldown && <span className="ml-1">(refresh available in 24h)</span>}
        </p>
      )}

      {/* View mode toggle */}
      <div className="flex items-center gap-1 p-1 bg-elevated rounded-lg w-fit">
        <button
          onClick={() => setViewMode('all')}
          className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${
            viewMode === 'all'
              ? 'bg-surface text-primary shadow-sm'
              : 'text-secondary hover:text-primary'
          }`}
        >
          All Jobs
          <span className="ml-1.5 text-muted">{jobs.length}</span>
        </button>
        <button
          onClick={() => setViewMode('saved')}
          className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${
            viewMode === 'saved'
              ? 'bg-surface text-primary shadow-sm'
              : 'text-secondary hover:text-primary'
          }`}
        >
          My Jobs
          <span className="ml-1.5 text-muted">{savedJobCount}</span>
        </button>
      </div>

      {/* Filter and actions */}
      <div className="flex items-center gap-3">
        <Input
          placeholder="Filter jobs..."
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="flex-1"
        />
        <Button
          variant="secondary"
          size="sm"
          onClick={handleDiscoverJobs}
          disabled={isDiscovering || inCooldown}
          title={inCooldown ? 'Job discovery available after 24 hours' : 'Find new jobs'}
        >
          {isDiscovering ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Discovering...
            </>
          ) : (
            <>
              <Search className="h-4 w-4 mr-2" />
              Find Jobs
            </>
          )}
        </Button>
        {onRefresh && (
          <Button variant="ghost" size="sm" onClick={onRefresh}>
            <RefreshCw className="h-4 w-4" />
          </Button>
        )}
      </div>

      {/* Jobs content - Kanban for My Jobs, List for All Jobs */}
      {viewMode === 'saved' ? (
        <CompanyJobsKanban
          jobs={jobs}
          trackedJobIds={savedJobIds}
          trackingData={trackingData}
          onSelectJob={(job) => setSelectedJob(job)}
          onUpdateStatus={handleUpdateStatus}
          isUpdatingStatus={isUpdatingStatus}
        />
      ) : (
        <section>
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
            Available Jobs
            <span className="ml-2 text-muted">{filteredJobs.length}</span>
          </h3>
          {filteredJobs.length > 0 ? (
            <div className="space-y-2">
              {filteredJobs.map((job) => (
                <JobRow
                  key={job.id}
                  job={job}
                  onClick={() => handleSelectJob(job)}
                  isSaved={savedJobIds.has(job.id)}
                  isSaving={isSaving}
                  onSave={() => handleSaveJob(job.id)}
                />
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted py-4">No jobs match your filter.</p>
          )}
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
          await enrichJob(selectedJob.id);
        }}
        onUpdateStatus={handleUpdateStatus}
        isUpdatingStatus={isUpdatingStatus}
        onSaveJob={handleSaveJob}
        isSavingJob={isSaving}
      />
    </div>
  );
}

interface JobRowProps {
  job: Job;
  onClick: () => void;
  isSaved: boolean;
  isSaving: boolean;
  onSave: () => void;
}

function JobRow({ job, onClick, isSaved, isSaving, onSave }: JobRowProps) {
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
      <span className="mt-0.5 text-muted">
        <Briefcase className="h-4 w-4" />
      </span>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <h4 className="text-sm font-medium text-primary truncate">{job.title}</h4>
          {job.application_url && (
            <a
              href={job.application_url}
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
      {isSaved ? (
        <span className="flex items-center gap-1 text-xs text-green-600">
          <Check className="h-3 w-3" />
          Saved
        </span>
      ) : (
        <Button
          variant="secondary"
          size="sm"
          onClick={(e) => {
            e.stopPropagation();
            onSave();
          }}
          disabled={isSaving}
          className="opacity-0 group-hover:opacity-100 transition-opacity"
        >
          {isSaving ? <Loader2 className="h-3 w-3 animate-spin" /> : 'Save'}
        </Button>
      )}
    </div>
  );
}
