import { useState, useCallback, useEffect } from 'react';
import {
  DndContext,
  DragOverlay,
  closestCenter,
  PointerSensor,
  useSensor,
  useSensors,
  DragStartEvent,
  DragEndEvent,
} from '@dnd-kit/core';
import { Calendar, Loader2, AlertCircle, ChevronDown, ChevronUp, ClipboardList, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import { useColumnJobs, usePipelineStats, useEnrichJob } from '@/hooks';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import { JobDetailPanel } from '@/components/company/JobDetailPanel';
import {
  COLUMN_ORDER,
  COLUMN_LABELS,
  DroppableColumn,
  DraggableCard,
  PipelineCard,
} from '@/components/pipeline';
import type { TrackedJob, JobTrackingStatus, PipelineSummary } from '@/types';

// Type for pending application
interface PendingApplication {
  job_id: string;
  title: string;
  company_name: string;
  form_url: string | null;
}

export function PipelinePage() {
  const [mobileTab, setMobileTab] = useState<JobTrackingStatus>('saved');
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);
  const [activeJob, setActiveJob] = useState<TrackedJob | null>(null);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);

  // Pending applications banner state
  const [pendingApplications, setPendingApplications] = useState<PendingApplication[]>([]);
  const [isPendingExpanded, setIsPendingExpanded] = useState(false);

  // Refetch keys - increment to trigger column refetch
  const [refetchKeys, setRefetchKeys] = useState<Record<JobTrackingStatus, number>>({
    saved: 0,
    applied: 0,
    interviewing: 0,
    offer: 0,
    rejected: 0,
    withdrawn: 0,
  });

  const authenticatedFetch = useAuthenticatedFetch();

  // Fetch pending applications
  useEffect(() => {
    const fetchPendingApplications = async () => {
      try {
        const response = await authenticatedFetch<{ status: string; data: PendingApplication[] }>(
          API_ENDPOINTS.TRACKING_JOBS.PENDING_APPLICATIONS
        );
        if (response.status === 'success' && response.data) {
          setPendingApplications(response.data);
        }
      } catch (error) {
        console.error('Failed to fetch pending applications:', error);
      }
    };
    fetchPendingApplications();
  }, [authenticatedFetch]);

  // Fetch pipeline stats (counts + next event)
  const {
    stats,
    isLoading: isLoadingStats,
    error: statsError,
    refetch: refetchStats,
  } = usePipelineStats();

  // Job enrichment - updates selected job and refreshes data on completion
  const { enrichJob, isEnriching: isEnrichingJob } = useEnrichJob((enrichedJob) => {
    // Update selected job with enriched data, preserving tracking info
    setSelectedJob((prev) => {
      if (prev && 'tracking' in prev) {
        return { ...enrichedJob, tracking: prev.tracking } as TrackedJob;
      }
      return enrichedJob as TrackedJob;
    });
    // Refresh stats and the column containing this job
    refetchStats();
    if (selectedJob?.tracking?.status) {
      setRefetchKeys((prev) => ({
        ...prev,
        [selectedJob.tracking.status]: prev[selectedJob.tracking.status] + 1,
      }));
    }
  });

  // Configure drag sensors
  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8, // Require 8px of movement before drag starts
      },
    })
  );

  // Handle drag start
  const handleDragStart = useCallback((event: DragStartEvent) => {
    const job = event.active.data.current?.job as TrackedJob | undefined;
    if (job) {
      setActiveJob(job);
    }
  }, []);

  // Handle drag end
  const handleDragEnd = useCallback(
    async (event: DragEndEvent) => {
      const { active, over } = event;
      setActiveJob(null);

      if (!over) return;

      const job = active.data.current?.job as TrackedJob | undefined;
      const sourceStatus = active.data.current?.status as JobTrackingStatus | undefined;
      const targetStatus = over.id as JobTrackingStatus;

      if (!job || !sourceStatus || sourceStatus === targetStatus) return;

      // Update status via API
      setIsUpdatingStatus(true);
      try {
        const response = await authenticatedFetch<{ status: string }>(
          API_ENDPOINTS.TRACKING_JOBS.UPDATE_STATUS(job.id),
          {
            method: 'PATCH',
            body: { status: targetStatus },
          }
        );

        if (response.status === 'success') {
          // Trigger refetch for both affected columns
          setRefetchKeys((prev) => ({
            ...prev,
            [sourceStatus]: prev[sourceStatus] + 1,
            [targetStatus]: prev[targetStatus] + 1,
          }));
          // Refetch stats for updated counts
          refetchStats();
        }
      } catch (error) {
        console.error('Failed to update job status:', error);
      } finally {
        setIsUpdatingStatus(false);
      }
    },
    [authenticatedFetch, refetchStats]
  );

  // Next event from stats
  const nextEvent = stats?.next_event;
  const nextEventDate = nextEvent
    ? new Date(nextEvent.date).toLocaleDateString('en-US', {
        weekday: 'short',
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      })
    : null;

  // Show initial loading state (only for stats, columns load independently)
  if (isLoadingStats) {
    return (
      <div className="h-[calc(100vh-3.5rem)] flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-accent" />
          <p className="text-sm text-muted">Loading pipeline...</p>
        </div>
      </div>
    );
  }

  // Show error state for stats
  if (statsError) {
    return (
      <div className="h-[calc(100vh-3.5rem)] flex items-center justify-center">
        <div className="flex flex-col items-center gap-3 text-center px-4">
          <AlertCircle className="h-8 w-8 text-red-500" />
          <p className="text-sm text-primary">{statsError}</p>
          <Button variant="outline" size="sm" onClick={() => refetchStats()}>
            Try Again
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-[calc(100vh-3.5rem)] flex flex-col">
      {/* Header */}
      <div className="px-4 md:px-6 py-4 border-b border-border bg-background">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-3">
          <h1 className="text-xl md:text-2xl font-semibold text-primary">Pipeline</h1>
          {isUpdatingStatus && (
            <div className="flex items-center gap-2 text-sm text-muted">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Updating...</span>
            </div>
          )}
        </div>
      </div>

      {/* Pending Applications Banner */}
      {pendingApplications.length > 0 && (
        <div className="px-4 md:px-6 py-3 border-b border-amber-500/20 bg-gradient-to-r from-amber-500/10 via-amber-500/5 to-transparent">
          <div className="max-w-7xl mx-auto">
            <button
              onClick={() => setIsPendingExpanded(!isPendingExpanded)}
              className="w-full flex items-center justify-between text-left group"
            >
              <div className="flex items-center gap-3">
                <div className="p-1.5 rounded-md bg-amber-500/20">
                  <ClipboardList className="h-4 w-4 text-amber-500" />
                </div>
                <span className="text-sm font-medium text-primary">
                  {pendingApplications.length} application{pendingApplications.length !== 1 ? 's' : ''} ready to submit
                </span>
              </div>
              <div className="flex items-center gap-1.5 text-xs font-medium text-muted group-hover:text-primary transition-colors">
                <span>{isPendingExpanded ? 'Hide' : 'Show'}</span>
                {isPendingExpanded ? (
                  <ChevronUp className="h-3.5 w-3.5" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" />
                )}
              </div>
            </button>
            {isPendingExpanded && (
              <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {pendingApplications.map((app) => (
                  <div
                    key={app.job_id}
                    className="flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg bg-surface border border-border hover:border-amber-500/30 transition-colors"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-primary truncate">
                        {app.title}
                      </p>
                      <p className="text-xs text-muted truncate">
                        {app.company_name}
                      </p>
                    </div>
                    {app.form_url && (
                      <a
                        href={app.form_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium bg-amber-500/10 text-amber-500 hover:bg-amber-500/20 transition-colors flex-shrink-0"
                      >
                        <span>Open</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Mobile Tabs - visible only on mobile */}
      <div className="md:hidden border-b border-border bg-background overflow-x-auto">
        <div className="flex">
          {COLUMN_ORDER.map((status) => {
            const isActive = mobileTab === status;
            const count = getStatusCount(stats, status);
            return (
              <button
                key={status}
                onClick={() => setMobileTab(status)}
                className={cn(
                  'flex-1 min-w-0 px-4 py-3 text-sm font-medium transition-colors whitespace-nowrap',
                  isActive
                    ? 'text-primary border-b-2 border-accent'
                    : 'text-secondary'
                )}
              >
                {COLUMN_LABELS[status]}
                {count > 0 && (
                  <span className="ml-1.5 text-xs text-muted">({count})</span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Mobile List View - no drag and drop on mobile */}
      <div className="md:hidden flex-1 overflow-y-auto px-4 py-4">
        <PipelineColumn
          status={mobileTab}
          totalCount={getStatusCount(stats, mobileTab)}
          onSelectJob={setSelectedJob}
          variant="mobile"
          refetchKey={refetchKeys[mobileTab]}
        />
      </div>

      {/* Desktop Kanban Board with drag and drop */}
      <DndContext
        sensors={sensors}
        collisionDetection={closestCenter}
        onDragStart={handleDragStart}
        onDragEnd={handleDragEnd}
      >
        <div className="hidden md:block flex-1 overflow-x-auto px-6 py-4">
          <div className="max-w-7xl mx-auto h-full">
            <div className="flex gap-4 h-full min-w-max">
              {COLUMN_ORDER.map((status) => (
                <DroppableColumn key={status} status={status}>
                  <PipelineColumn
                    status={status}
                    totalCount={getStatusCount(stats, status)}
                    onSelectJob={setSelectedJob}
                    variant="desktop"
                    refetchKey={refetchKeys[status]}
                    isDragging={activeJob !== null}
                  />
                </DroppableColumn>
              ))}
            </div>
          </div>
        </div>

        {/* Drag overlay - shows the card being dragged */}
        <DragOverlay>
          {activeJob ? (
            <div className="opacity-90">
              <PipelineCard job={activeJob} onClick={() => {}} isDragging />
            </div>
          ) : null}
        </DragOverlay>
      </DndContext>

      {/* Footer summary */}
      <div className="border-t border-border bg-surface px-4 md:px-6 py-3 md:py-4">
        <div className="max-w-7xl mx-auto">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            {/* Next up */}
            <div>
              <h3 className="text-xs font-medium text-secondary uppercase tracking-wide mb-1 md:mb-2">
                Next Up
              </h3>
              {nextEvent ? (
                <div className="flex items-center gap-2 md:gap-3">
                  <Calendar className="h-4 w-4 text-accent flex-shrink-0" />
                  <div className="min-w-0">
                    <span className="text-sm font-medium text-primary">
                      {nextEventDate}
                    </span>
                    <span className="text-sm text-secondary ml-2 hidden sm:inline">
                      {nextEvent.type === 'interview' ? 'Interview at' : 'Follow-up with'}{' '}
                      {nextEvent.company_name}
                    </span>
                    <span className="text-sm text-secondary ml-2 sm:hidden">
                      {nextEvent.company_name}
                    </span>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-muted">No upcoming events</p>
              )}
            </div>

            {/* Stats - compact on mobile */}
            <div className="flex items-center gap-3 md:gap-6 text-sm">
              <span className="text-secondary">
                <span className="font-medium text-primary">
                  {stats?.saved ?? 0}
                </span>{' '}
                <span className="hidden sm:inline">saved</span>
                <span className="sm:hidden">S</span>
              </span>
              <span className="text-muted hidden md:inline">•</span>
              <span className="text-secondary">
                <span className="font-medium text-primary">
                  {stats?.applied ?? 0}
                </span>{' '}
                <span className="hidden sm:inline">applied</span>
                <span className="sm:hidden">A</span>
              </span>
              <span className="text-muted hidden md:inline">•</span>
              <span className="text-secondary">
                <span className="font-medium text-primary">
                  {stats?.interviewing ?? 0}
                </span>{' '}
                <span className="hidden sm:inline">interviewing</span>
                <span className="sm:hidden">I</span>
              </span>
              <span className="text-muted hidden md:inline">•</span>
              <span className="text-secondary">
                <span className="font-medium text-primary">
                  {stats?.offer ?? 0}
                </span>{' '}
                <span className="hidden sm:inline">offers</span>
                <span className="sm:hidden">O</span>
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Job Detail Panel */}
      <JobDetailPanel
        job={selectedJob}
        open={selectedJob !== null}
        onClose={() => setSelectedJob(null)}
        companyName={selectedJob?.company?.name}
        isEnriching={isEnrichingJob}
        onEnrich={async () => {
          if (!selectedJob) return;
          await enrichJob(selectedJob.id);
        }}
      />
    </div>
  );
}


// =============================================================================
// PipelineColumn - Single column with its own data fetching and pagination
// =============================================================================

interface PipelineColumnProps {
  status: JobTrackingStatus;
  totalCount: number;
  onSelectJob: (job: TrackedJob) => void;
  variant: 'desktop' | 'mobile';
  refetchKey?: number;
  isDragging?: boolean;
}

function PipelineColumn({
  status,
  totalCount,
  onSelectJob,
  variant,
  refetchKey = 0,
  isDragging = false,
}: PipelineColumnProps) {
  const {
    jobs,
    isLoading,
    isLoadingMore,
    error,
    hasMore,
    remainingCount,
    loadMore,
  } = useColumnJobs({ status, totalCount, refetchKey });

  if (variant === 'desktop') {
    return (
      <>
        {/* Column header */}
        <div className="flex items-center justify-between mb-3 px-1">
          <h2 className="text-sm font-medium text-secondary uppercase tracking-wide">
            {COLUMN_LABELS[status]}
          </h2>
          <span className="text-sm text-muted">({totalCount})</span>
        </div>

        {/* Column content */}
        <div className="flex-1 space-y-3 overflow-y-auto px-1 pb-1">
          {isLoading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-5 w-5 animate-spin text-muted" />
            </div>
          ) : error ? (
            <div className="rounded-lg border border-dashed border-red-300 p-4 text-center">
              <p className="text-sm text-red-500">{error}</p>
            </div>
          ) : jobs.length === 0 ? (
            <div className={cn(
              'rounded-lg border border-dashed border-border p-6 text-center transition-colors',
              isDragging && 'border-accent/50 bg-accent/5'
            )}>
              <p className="text-sm text-muted">
                {isDragging ? 'Drop here' : 'No jobs'}
              </p>
            </div>
          ) : (
            <>
              {jobs.map((job) => (
                <DraggableCard
                  key={job.id}
                  job={job}
                  status={status}
                  onClick={() => onSelectJob(job)}
                />
              ))}
              {hasMore && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="w-full text-muted hover:text-primary"
                  onClick={loadMore}
                  disabled={isLoadingMore}
                >
                  {isLoadingMore ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-2" />
                  ) : (
                    <ChevronDown className="h-4 w-4 mr-2" />
                  )}
                  Show {remainingCount} more
                </Button>
              )}
            </>
          )}
        </div>
      </>
    );
  }

  // Mobile variant - just the list, no drag and drop
  return (
    <div className="space-y-3">
      {isLoading ? (
        <div className="flex items-center justify-center py-8">
          <Loader2 className="h-5 w-5 animate-spin text-muted" />
        </div>
      ) : error ? (
        <div className="rounded-lg border border-dashed border-red-300 p-4 text-center">
          <p className="text-sm text-red-500">{error}</p>
        </div>
      ) : jobs.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-8 text-center">
          <p className="text-sm text-muted">No jobs in {COLUMN_LABELS[status].toLowerCase()}</p>
        </div>
      ) : (
        <>
          {jobs.map((job) => (
            <PipelineCard key={job.id} job={job} onClick={() => onSelectJob(job)} />
          ))}
          {hasMore && (
            <Button
              variant="ghost"
              size="sm"
              className="w-full text-muted hover:text-primary"
              onClick={loadMore}
              disabled={isLoadingMore}
            >
              {isLoadingMore ? (
                <Loader2 className="h-4 w-4 animate-spin mr-2" />
              ) : (
                <ChevronDown className="h-4 w-4 mr-2" />
              )}
              Show {remainingCount} more
            </Button>
          )}
        </>
      )}
    </div>
  );
}


// =============================================================================
// Helpers
// =============================================================================

function getStatusCount(stats: PipelineSummary | null, status: JobTrackingStatus): number {
  if (!stats) return 0;
  switch (status) {
    case 'saved':
      return stats.saved;
    case 'applied':
      return stats.applied;
    case 'interviewing':
      return stats.interviewing;
    case 'offer':
      return stats.offer;
    case 'rejected':
      return stats.rejected;
    default:
      return 0;
  }
}
