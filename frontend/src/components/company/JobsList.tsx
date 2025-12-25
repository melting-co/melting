import { useState, useEffect } from 'react';
import { Briefcase, MapPin, Calendar, ExternalLink, Search, Clock } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { EmptyState } from '@/components/shared/EmptyState';
import { StatusBadge, type JobStatus } from '@/components/shared/StatusBadge';
import { TrackButton } from '@/components/shared/TrackButton';
import { FilterBar } from '@/components/shared/FilterBar';
import { FilterDropdown } from '@/components/shared/FilterDropdown';
import { useJobTracking } from '@/hooks/useJobTracking';
import { useFilter } from '@/hooks/useFilter';
import { cn } from '@/lib/utils';

export interface Job {
  id: string;
  title: string;
  location?: string;
  posted_at?: string;
  application_url?: string;
  department?: string;
  employment_type?: string;
  experience_level?: string;
  salary_range?: string;
  is_active?: boolean;
  is_tracked?: boolean;
  tracking_status?: string;
}

interface JobsListProps {
  jobs: Job[];
  companyId: string;
  isLoading: boolean;
  onFindJobs: () => void;
  onRefetch?: () => void;
  lastJobScrapeAt?: string;
}

type ViewTab = 'all' | 'my';

export function JobsList({ jobs, companyId, isLoading, onFindJobs, onRefetch, lastJobScrapeAt }: JobsListProps) {
  const [activeTab, setActiveTab] = useState<ViewTab>('all');
  const {
    trackJob,
    untrackJob,
    updateJobStatus,
  } = useJobTracking(companyId);

  // Wrap tracking operations to trigger refetch
  const handleTrack = async (jobId: string, status: JobStatus) => {
    await trackJob(jobId, status);
    onRefetch?.();
  };

  const handleUntrack = async (jobId: string) => {
    await untrackJob(jobId);
    onRefetch?.();
  };

  const handleUpdateStatus = async (jobId: string, status: JobStatus) => {
    await updateJobStatus(jobId, status);
    onRefetch?.();
  };

  const myJobs = jobs.filter((job) => job.is_tracked);
  const baseJobs = activeTab === 'all' ? jobs : myJobs;

  // Filtering
  const {
    filteredItems: filteredJobs,
    searchValue,
    setSearchValue,
    filters,
    setFilter,
    clearFilters,
    hasActiveFilters,
    getUniqueValues,
  } = useFilter({
    items: baseJobs,
    searchFields: ['title'],
    filterableFields: ['location', 'department'],
  });

  // Clear filters when tab changes
  useEffect(() => {
    clearFilters();
  }, [activeTab, clearFilters]);

  const locations = getUniqueValues('location');
  const departments = getUniqueValues('department');

  const displayJobs = filteredJobs;

  if (isLoading) {
    return (
      <div className="space-y-3">
        {[1, 2, 3].map((i) => (
          <Card key={i} className="animate-pulse">
            <CardContent className="p-4">
              <div className="h-5 bg-elevated rounded w-2/3 mb-2" />
              <div className="h-4 bg-elevated rounded w-1/3" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Sub-tabs */}
      <div className="flex gap-1 border-b border-border">
        <button
          onClick={() => setActiveTab('all')}
          className={cn(
            'px-3 py-2 text-sm font-medium transition-colors relative',
            activeTab === 'all'
              ? 'text-accent'
              : 'text-secondary hover:text-primary'
          )}
        >
          All Jobs {jobs.length > 0 && `(${jobs.length})`}
          {activeTab === 'all' && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
          )}
        </button>
        <button
          onClick={() => setActiveTab('my')}
          className={cn(
            'px-3 py-2 text-sm font-medium transition-colors relative',
            activeTab === 'my'
              ? 'text-accent'
              : 'text-secondary hover:text-primary'
          )}
        >
          My Jobs {myJobs.length > 0 && `(${myJobs.length})`}
          {activeTab === 'my' && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
          )}
        </button>
      </div>

      {/* Last searched info */}
      {lastJobScrapeAt && (
        <div className="flex items-center justify-between text-xs text-muted">
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            Last searched: {formatDate(lastJobScrapeAt)}
          </span>
          <button
            onClick={onFindJobs}
            className="text-accent hover:text-accent-hover transition-colors"
          >
            Refresh
          </button>
        </div>
      )}

      {/* Filter bar */}
      {baseJobs.length > 0 && (
        <FilterBar
          searchPlaceholder="Search jobs..."
          searchValue={searchValue}
          onSearchChange={setSearchValue}
          onClear={clearFilters}
          hasActiveFilters={hasActiveFilters}
        >
          <FilterDropdown
            label="Location"
            options={locations}
            selectedValue={filters.location ?? null}
            onSelect={(value) => setFilter('location', value)}
            placeholder="All locations"
          />
          <FilterDropdown
            label="Department"
            options={departments}
            selectedValue={filters.department ?? null}
            onSelect={(value) => setFilter('department', value)}
            placeholder="All departments"
          />
        </FilterBar>
      )}

      {/* Job list */}
      {displayJobs.length === 0 ? (
        hasActiveFilters ? (
          <EmptyState
            icon={Search}
            title="No jobs match your filters"
            description="Try adjusting your search or filter criteria."
            action={{
              label: 'Clear filters',
              onClick: clearFilters,
            }}
          />
        ) : activeTab === 'all' ? (
          <EmptyState
            icon={Briefcase}
            title="No jobs found"
            description="Ask the Company Expert to find open positions at this company."
            action={{
              label: 'Find Jobs',
              onClick: onFindJobs,
            }}
          />
        ) : (
          <EmptyState
            icon={Briefcase}
            title="No tracked jobs"
            description="Track jobs you're interested in to see them here."
          />
        )
      ) : (
        <div className="space-y-3">
          {displayJobs.map((job) => {
            const status = (job.tracking_status as JobStatus) || null;
            return (
              <Card key={job.id} className="hover:bg-elevated/50 transition-colors">
                <CardContent className="p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="font-medium text-primary">{job.title}</h3>
                        {status && (
                          <StatusBadge status={status} type="job" />
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-3 mt-1.5 text-sm text-secondary">
                        {job.department && (
                          <span className="flex items-center gap-1">
                            <Briefcase className="h-3.5 w-3.5" />
                            {job.department}
                          </span>
                        )}
                        {job.location && (
                          <span className="flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5" />
                            {job.location}
                          </span>
                        )}
                        {job.posted_at && (
                          <span className="flex items-center gap-1">
                            <Calendar className="h-3.5 w-3.5" />
                            {formatDate(job.posted_at)}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <TrackButton
                        currentStatus={status}
                        type="job"
                        onTrack={(s) => handleTrack(job.id, s as JobStatus)}
                        onUpdateStatus={(s) => handleUpdateStatus(job.id, s as JobStatus)}
                        onUntrack={() => handleUntrack(job.id)}
                      />
                      {job.application_url && (
                        <a
                          href={job.application_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-accent hover:text-accent-hover transition-colors p-1"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <ExternalLink className="h-4 w-4" />
                        </a>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

function formatDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;
  return date.toLocaleDateString();
}
