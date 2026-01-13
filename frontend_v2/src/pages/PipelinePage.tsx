import { useState, useCallback } from 'react';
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
import { useDraggable, useDroppable } from '@dnd-kit/core';
import { CSS } from '@dnd-kit/utilities';
import { Calendar, ExternalLink, Loader2, AlertCircle, ChevronDown, GripVertical } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import { useColumnJobs, usePipelineStats } from '@/hooks';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import { JobDetailPanel } from '@/components/company/JobDetailPanel';
import type { TrackedJob, JobTrackingStatus, PipelineSummary } from '@/types';

const COLUMN_ORDER: JobTrackingStatus[] = ['saved', 'applied', 'interviewing', 'offer'];

const COLUMN_LABELS: Record<JobTrackingStatus, string> = {
  saved: 'Saved',
  applied: 'Applied',
  interviewing: 'Interview',
  offer: 'Offer',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
};

export function PipelinePage() {
  const [mobileTab, setMobileTab] = useState<JobTrackingStatus>('saved');
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);
  const [isEnrichingJob, setIsEnrichingJob] = useState(false);
  const [activeJob, setActiveJob] = useState<TrackedJob | null>(null);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);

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

  // Fetch pipeline stats (counts + next event)
  const {
    stats,
    isLoading: isLoadingStats,
    error: statsError,
    refetch: refetchStats,
  } = usePipelineStats();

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
          setIsEnrichingJob(true);
          try {
            console.log('Enriching job:', selectedJob.id);
            await new Promise(resolve => setTimeout(resolve, 2000));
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

// =============================================================================
// DroppableColumn - Wrapper that makes a column a drop target
// =============================================================================

interface DroppableColumnProps {
  status: JobTrackingStatus;
  children: React.ReactNode;
}

function DroppableColumn({ status, children }: DroppableColumnProps) {
  const { isOver, setNodeRef } = useDroppable({
    id: status,
  });

  return (
    <div
      ref={setNodeRef}
      className={cn(
        'flex-1 min-w-[280px] max-w-[320px] flex flex-col rounded-lg transition-colors',
        isOver && 'bg-accent/5 ring-2 ring-accent/20'
      )}
    >
      {children}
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
// DraggableCard - Card wrapper that makes it draggable
// =============================================================================

interface DraggableCardProps {
  job: TrackedJob;
  status: JobTrackingStatus;
  onClick: () => void;
}

function DraggableCard({ job, status, onClick }: DraggableCardProps) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    isDragging,
  } = useDraggable({
    id: job.id,
    data: { job, status },
  });

  const style = transform
    ? {
        transform: CSS.Translate.toString(transform),
      }
    : undefined;

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={cn(isDragging && 'opacity-50')}
    >
      <PipelineCard
        job={job}
        onClick={onClick}
        dragHandleProps={{ ...attributes, ...listeners }}
      />
    </div>
  );
}

// =============================================================================
// PipelineCard - Individual job card
// =============================================================================

interface PipelineCardProps {
  job: TrackedJob;
  onClick: () => void;
  isDragging?: boolean;
  dragHandleProps?: React.HTMLAttributes<HTMLDivElement>;
}

function PipelineCard({ job, onClick, isDragging, dragHandleProps }: PipelineCardProps) {
  const salary = formatSalary(job.salary_min, job.salary_max);
  const appliedDate = job.tracking?.applied_at
    ? new Date(job.tracking.applied_at).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
      })
    : null;

  return (
    <div
      className={cn(
        'block rounded-lg border border-border bg-surface p-3 transition-all duration-200 cursor-pointer group',
        isDragging
          ? 'shadow-lg ring-2 ring-accent'
          : 'hover:bg-elevated hover:shadow-md hover:-translate-y-0.5'
      )}
      onClick={onClick}
    >
      <div className="flex items-start gap-2">
        {/* Drag handle */}
        {dragHandleProps && (
          <div
            {...dragHandleProps}
            className="flex-shrink-0 mt-1 cursor-grab active:cursor-grabbing text-muted hover:text-secondary"
            onClick={(e) => e.stopPropagation()}
          >
            <GripVertical className="h-4 w-4" />
          </div>
        )}

        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between mb-2">
            <div className="flex-1 min-w-0">
              <p className="text-xs text-secondary truncate">{job.company?.name}</p>
              <h3 className="text-sm font-medium text-primary truncate mt-0.5">
                {job.title}
              </h3>
            </div>
            {job.application_url && (
              <a
                href={job.application_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-muted hover:text-secondary opacity-0 group-hover:opacity-100 transition-opacity p-1"
                onClick={(e) => e.stopPropagation()}
              >
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>

          {salary && <p className="text-xs text-muted mb-2">{salary}</p>}

          {/* Status-specific info */}
          {job.tracking?.status === 'applied' && appliedDate && (
            <p className="text-xs text-secondary">Applied {appliedDate}</p>
          )}

          {job.tracking?.status === 'interviewing' && job.next_interview && (
            <div className="mt-2 p-2 rounded bg-accent/10 border border-accent/20">
              <p className="text-xs font-medium text-accent">
                {new Date(job.next_interview.date).toLocaleDateString('en-US', {
                  weekday: 'short',
                  hour: 'numeric',
                  minute: '2-digit',
                })}
              </p>
              <p className="text-xs text-secondary mt-0.5">{job.next_interview.type}</p>
              {job.next_interview.with && (
                <p className="text-xs text-muted mt-0.5">w/ {job.next_interview.with}</p>
              )}
            </div>
          )}
        </div>
      </div>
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

function formatSalary(min?: number, max?: number): string | null {
  if (!min && !max) return null;
  const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
  if (min && max) return `${format(min)}-${format(max)}`;
  if (min) return `${format(min)}+`;
  return `Up to ${format(max!)}`;
}
