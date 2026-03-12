/**
 * Kanban board for a company's tracked jobs.
 * Shows jobs grouped by tracking status with drag-and-drop to change status.
 */

import { useState, useCallback, useMemo } from 'react';
import {
  DndContext,
  DragOverlay,
  pointerWithin,
  PointerSensor,
  useSensor,
  useSensors,
  DragStartEvent,
  DragEndEvent,
} from '@dnd-kit/core';
import { Loader2, ChevronDown } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import {
  COLUMN_ORDER,
  COLUMN_LABELS,
  COLUMN_COLORS,
  COLUMN_BORDER_COLORS,
  DroppableColumn,
  DraggableCard,
  PipelineCard,
} from '@/components/pipeline';
import type { Job, TrackedJob, JobTrackingStatus } from '@/types';
import type { TrackedJobRecord } from '@/hooks';

// =============================================================================
// Types
// =============================================================================

interface CompanyJobsKanbanProps {
  /** All jobs for this company */
  jobs: Job[];
  /** Set of tracked job IDs */
  trackedJobIds: Set<string>;
  /** Map of job_id -> tracking record */
  trackingData: Map<string, TrackedJobRecord>;
  /** Callback when job status is updated */
  onUpdateStatus: (jobId: string, status: JobTrackingStatus) => Promise<void>;
  /** Whether status update is in progress */
  isUpdatingStatus?: boolean;
  /** Callback when a job card is clicked */
  onSelectJob?: (job: TrackedJob) => void;
}

// =============================================================================
// CompanyJobsKanban Component
// =============================================================================

export function CompanyJobsKanban({
  jobs,
  trackedJobIds,
  trackingData,
  onUpdateStatus,
  isUpdatingStatus = false,
  onSelectJob,
}: CompanyJobsKanbanProps) {
  const [activeJob, setActiveJob] = useState<TrackedJob | null>(null);
  const [mobileTab, setMobileTab] = useState<JobTrackingStatus>('saved');
  // Optimistic status updates for immediate UI feedback
  const [optimisticStatuses, setOptimisticStatuses] = useState<Map<string, JobTrackingStatus>>(new Map());

  // Configure drag sensors
  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8, // Require 8px of movement before drag starts
      },
    })
  );

  // Convert jobs to TrackedJobs by merging with tracking data and optimistic updates
  const trackedJobs = useMemo(() => {
    return jobs
      .filter((job) => trackedJobIds.has(job.id))
      .map((job): TrackedJob => {
        const tracking = trackingData.get(job.id);
        // Use optimistic status if available, otherwise use tracking data
        const status = optimisticStatuses.get(job.id) ?? tracking?.status ?? 'saved';
        return {
          ...job,
          tracking: {
            status,
            notes: tracking?.notes ?? null,
            applied_at: tracking?.applied_at ?? null,
            interview_date: tracking?.interview_date ?? null,
            offer: tracking?.offer ?? null,
          },
          next_interview:
            status === 'interviewing' && tracking?.interview_date
              ? {
                  date: tracking.interview_date,
                  type: 'Interview',
                }
              : undefined,
        };
      });
  }, [jobs, trackedJobIds, trackingData, optimisticStatuses]);

  // Group jobs by status
  const jobsByStatus = useMemo(() => {
    const grouped: Record<JobTrackingStatus, TrackedJob[]> = {
      saved: [],
      applied: [],
      interviewing: [],
      offer: [],
      rejected: [],
      withdrawn: [],
    };

    trackedJobs.forEach((job) => {
      const status = job.tracking?.status ?? 'saved';
      grouped[status].push(job);
    });

    return grouped;
  }, [trackedJobs]);

  // Get counts for each status
  const statusCounts = useMemo(() => {
    const counts: Record<JobTrackingStatus, number> = {
      saved: 0,
      applied: 0,
      interviewing: 0,
      offer: 0,
      rejected: 0,
      withdrawn: 0,
    };

    trackedJobs.forEach((job) => {
      const status = job.tracking?.status ?? 'saved';
      counts[status]++;
    });

    return counts;
  }, [trackedJobs]);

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

      // Optimistic update - immediately move the job in the UI
      setOptimisticStatuses((prev) => {
        const next = new Map(prev);
        next.set(job.id, targetStatus);
        return next;
      });

      // Update status via API in background
      try {
        await onUpdateStatus(job.id, targetStatus);
      } finally {
        // Clear optimistic status after API completes (data will be refetched)
        setOptimisticStatuses((prev) => {
          const next = new Map(prev);
          next.delete(job.id);
          return next;
        });
      }
    },
    [onUpdateStatus]
  );

  // Empty state - no tracked jobs
  if (trackedJobs.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border p-8 text-center">
        <p className="text-muted-foreground">No saved jobs yet</p>
        <p className="text-sm text-muted-foreground-foreground mt-1">
          Save jobs from the "All Jobs" tab to track your applications
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Mobile Tabs */}
      <div className="md:hidden border-b border-border bg-background overflow-x-auto -mx-4 px-4">
        <div className="flex">
          {COLUMN_ORDER.map((status) => {
            const isActive = mobileTab === status;
            const count = statusCounts[status];
            return (
              <button
                key={status}
                onClick={() => setMobileTab(status)}
                className={cn(
                  'flex-1 min-w-0 px-3 py-2 text-sm font-medium transition-colors whitespace-nowrap',
                  isActive
                    ? 'text-foreground border-b-2 border-accent'
                    : 'text-muted-foreground-foreground'
                )}
              >
                {COLUMN_LABELS[status]}
                {count > 0 && (
                  <span className="ml-1 text-xs text-muted-foreground">({count})</span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Mobile List View - no drag and drop on mobile */}
      <div className="md:hidden">
        <KanbanColumn
          status={mobileTab}
          jobs={jobsByStatus[mobileTab]}
          variant="mobile"
          onSelectJob={onSelectJob}
        />
      </div>

      {/* Desktop Kanban Board with drag and drop */}
      <DndContext
        sensors={sensors}
        collisionDetection={pointerWithin}
        onDragStart={handleDragStart}
        onDragEnd={handleDragEnd}
      >
        <div className="hidden md:block">
          <div className="grid grid-cols-5 gap-3 min-h-[400px]">
            {COLUMN_ORDER.map((status) => (
              <DroppableColumn key={status} status={status}>
                <KanbanColumn
                  status={status}
                  jobs={jobsByStatus[status]}
                  variant="desktop"
                  isDragging={activeJob !== null}
                  onSelectJob={onSelectJob}
                />
              </DroppableColumn>
            ))}
          </div>
        </div>

        {/* Drag overlay - shows the card being dragged */}
        <DragOverlay>
          {activeJob ? (
            <div className="opacity-90">
              <PipelineCard job={activeJob} onClick={() => {}} isDragging showCompany={false} />
            </div>
          ) : null}
        </DragOverlay>
      </DndContext>

      {/* Updating indicator */}
      {isUpdatingStatus && (
        <div className="flex items-center justify-center gap-2 text-sm text-muted-foreground py-2">
          <Loader2 className="h-4 w-4 animate-spin" />
          <span>Updating...</span>
        </div>
      )}
    </div>
  );
}

// =============================================================================
// KanbanColumn - Single column showing jobs of a status
// =============================================================================

interface KanbanColumnProps {
  status: JobTrackingStatus;
  jobs: TrackedJob[];
  variant: 'desktop' | 'mobile';
  isDragging?: boolean;
  onSelectJob?: (job: TrackedJob) => void;
}

function KanbanColumn({
  status,
  jobs,
  variant,
  isDragging = false,
  onSelectJob,
}: KanbanColumnProps) {
  const [showAll, setShowAll] = useState(false);
  const INITIAL_LIMIT = 10;

  const visibleJobs = showAll ? jobs : jobs.slice(0, INITIAL_LIMIT);
  const hasMore = jobs.length > INITIAL_LIMIT && !showAll;
  const remainingCount = jobs.length - INITIAL_LIMIT;

  if (variant === 'desktop') {
    return (
      <>
        {/* Column header - matches Pipeline page */}
        <div className="flex items-center justify-between mb-3 px-1">
          <div className="flex items-center gap-2">
            <span className={cn(
              'px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-widest',
              COLUMN_COLORS[status]
            )}>
              {COLUMN_LABELS[status]}
            </span>
            <span className="text-xs font-semibold text-foreground">{jobs.length}</span>
          </div>
        </div>

        {/* Column content - matches Pipeline page */}
        <div className={cn(
          'flex-1 space-y-3 overflow-y-auto p-2 rounded-lg border border-dashed border-border',
          COLUMN_BORDER_COLORS[status],
          'border-t-2'
        )}>
          {jobs.length === 0 ? (
            <div
              className={cn(
                'rounded-lg border border-dashed border-border p-6 text-center transition-colors',
                isDragging && 'border-accent/50 bg-accent/10'
              )}
            >
              <p className="text-sm text-muted-foreground">
                {isDragging ? 'Drop here' : 'No jobs'}
              </p>
            </div>
          ) : (
            <>
              {visibleJobs.map((job) => (
                <DraggableCard
                  key={job.id}
                  job={job}
                  status={status}
                  onClick={onSelectJob ? () => onSelectJob(job) : undefined}
                />
              ))}
              {hasMore && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="w-full text-muted-foreground hover:text-foreground"
                  onClick={() => setShowAll(true)}
                >
                  <ChevronDown className="h-4 w-4 mr-2" />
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
      {jobs.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-8 text-center">
          <p className="text-sm text-muted-foreground">
            No jobs in {COLUMN_LABELS[status].toLowerCase()}
          </p>
        </div>
      ) : (
        <>
          {visibleJobs.map((job) => (
            <PipelineCard
              key={job.id}
              job={job}
              showCompany={false}
              onClick={onSelectJob ? () => onSelectJob(job) : undefined}
            />
          ))}
          {hasMore && (
            <Button
              variant="ghost"
              size="sm"
              className="w-full text-muted-foreground hover:text-foreground"
              onClick={() => setShowAll(true)}
            >
              <ChevronDown className="h-4 w-4 mr-2" />
              Show {remainingCount} more
            </Button>
          )}
        </>
      )}
    </div>
  );
}
