import { useState, useCallback, useEffect } from 'react';
import { motion } from 'framer-motion';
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
import { Loader2, AlertCircle, ChevronDown, ChevronUp, ClipboardList, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import { useColumnJobs, usePipelineStats } from '@/hooks';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import {
  COLUMN_ORDER,
  COLUMN_LABELS,
  COLUMN_COLORS,
  COLUMN_BORDER_COLORS,
  DroppableColumn,
  DraggableCard,
  PipelineCard,
  PipelineStats,
  PipelineFilters,
  JobDetailModal,
  getPriorityFromStatus,
} from '@/components/pipeline';
import type { PriorityFilter } from '@/components/pipeline';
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
  const [activeJob, setActiveJob] = useState<TrackedJob | null>(null);
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);

  // Filter state
  const [searchQuery, setSearchQuery] = useState('');
  const [priorityFilter, setPriorityFilter] = useState<PriorityFilter>('all');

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

  // Show initial loading state (only for stats, columns load independently)
  if (isLoadingStats) {
    return (
      <div className="h-[calc(100vh-3.5rem)] flex items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-accent" />
          <p className="text-sm text-muted-foreground">Loading applications...</p>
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
          <p className="text-sm text-foreground">{statsError}</p>
          <Button variant="outline" size="sm" onClick={() => refetchStats()}>
            Try Again
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-[calc(100vh-3.5rem)] flex flex-col">
      {/* Header + Stats + Filters - clean flow like Lovable */}
      <div className="px-4 md:px-6 py-6 bg-background">
        <div className="max-w-7xl mx-auto">
          {/* Title row */}
          <div className="flex items-start justify-between mb-6">
            <div>
              <h1 className="text-xl font-bold text-foreground">Applications</h1>
              <p className="text-sm text-muted-foreground mt-0.5">Track your job applications across stages</p>
            </div>
            {isUpdatingStatus && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Updating...</span>
              </div>
            )}
          </div>

          {/* Stats */}
          <PipelineStats stats={stats} isLoading={isLoadingStats} />

          {/* Filters */}
          <PipelineFilters
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            priorityFilter={priorityFilter}
            onPriorityChange={setPriorityFilter}
          />
        </div>
      </div>

      {/* Pending Applications Banner */}
      {pendingApplications.length > 0 && (
        <div className="px-4 md:px-6 py-3 border-b border-amber-500/20 bg-gradient-to-r from-amber-500/20 via-amber-500/5 to-transparent">
          <div className="max-w-7xl mx-auto">
            <button
              onClick={() => setIsPendingExpanded(!isPendingExpanded)}
              className="w-full flex items-center justify-between text-left group cursor-pointer"
            >
              <div className="flex items-center gap-3">
                <div className="p-1.5 rounded-md bg-amber-500/20">
                  <ClipboardList className="h-4 w-4 text-amber-500" />
                </div>
                <span className="text-sm font-medium text-foreground">
                  {pendingApplications.length} application{pendingApplications.length !== 1 ? 's' : ''} ready to submit
                </span>
              </div>
              <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground group-hover:text-foreground transition-colors">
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
                    className="flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg bg-card border border-border shadow-sm hover:border-amber-500/30 transition-colors"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-foreground truncate">
                        {app.title}
                      </p>
                      <p className="text-xs text-muted-foreground truncate">
                        {app.company_name}
                      </p>
                    </div>
                    {app.form_url && (
                      <a
                        href={app.form_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium bg-amber-500/20 text-amber-500 hover:bg-amber-500/20 transition-colors flex-shrink-0"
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
                    ? 'text-foreground border-b-2 border-accent'
                    : 'text-muted-foreground-foreground'
                )}
              >
                {COLUMN_LABELS[status]}
                {count > 0 && (
                  <span className="ml-1.5 text-xs text-muted-foreground">({count})</span>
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
          searchQuery={searchQuery}
          priorityFilter={priorityFilter}
        />
      </div>

      {/* Desktop Kanban Board with drag and drop */}
      <DndContext
        sensors={sensors}
        collisionDetection={closestCenter}
        onDragStart={handleDragStart}
        onDragEnd={handleDragEnd}
      >
        <div className="hidden md:block flex-1 px-6 py-4">
          <div className="max-w-7xl mx-auto h-full">
            <div className="grid grid-cols-5 gap-3 h-full">
              {COLUMN_ORDER.map((status) => (
                <DroppableColumn key={status} status={status}>
                  <PipelineColumn
                    status={status}
                    totalCount={getStatusCount(stats, status)}
                    onSelectJob={setSelectedJob}
                    variant="desktop"
                    refetchKey={refetchKeys[status]}
                    isDragging={activeJob !== null}
                    searchQuery={searchQuery}
                    priorityFilter={priorityFilter}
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
              <PipelineCard job={activeJob} isDragging />
            </div>
          ) : null}
        </DragOverlay>
      </DndContext>

      {/* Job Detail Modal */}
      <JobDetailModal
        job={selectedJob}
        open={selectedJob !== null}
        onClose={() => setSelectedJob(null)}
        onDataChanged={() => {
          if (selectedJob?.tracking?.status) {
            setRefetchKeys((prev) => ({
              ...prev,
              [selectedJob.tracking.status]: prev[selectedJob.tracking.status] + 1,
            }));
          }
          refetchStats();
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
  searchQuery?: string;
  priorityFilter?: PriorityFilter;
}

function PipelineColumn({
  status,
  totalCount,
  onSelectJob,
  variant,
  refetchKey = 0,
  isDragging = false,
  searchQuery = '',
  priorityFilter = 'all',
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

  // Apply client-side filters
  const filteredJobs = jobs.filter((job) => {
    // Search filter
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      const matchesTitle = job.title.toLowerCase().includes(q);
      const matchesCompany = job.company?.name?.toLowerCase().includes(q) ?? false;
      const skills = job.enrichment?.additional_data?.skills ?? [];
      const matchesSkills = skills.some((s: string) => s.toLowerCase().includes(q));
      if (!matchesTitle && !matchesCompany && !matchesSkills) return false;
    }

    // Priority filter
    if (priorityFilter !== 'all') {
      const jobPriority = getPriorityFromStatus(job.tracking?.status ?? status);
      if (jobPriority !== priorityFilter) return false;
    }

    return true;
  });

  if (variant === 'desktop') {
    return (
      <>
        {/* Column header */}
        <div className="flex items-center justify-between mb-3 px-1">
          <div className="flex items-center gap-2">
            <span className={cn(
              'px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-widest',
              COLUMN_COLORS[status]
            )}>
              {COLUMN_LABELS[status]}
            </span>
            <span className="text-xs font-semibold text-foreground">{totalCount}</span>
          </div>
        </div>

        {/* Column content */}
        <div className={cn(
          'flex-1 space-y-3 overflow-y-auto p-2 rounded-lg border border-dashed border-border bg-surface/30',
          COLUMN_BORDER_COLORS[status],
          'border-t-2'
        )}>
          {isLoading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            </div>
          ) : error ? (
            <div className="rounded-lg border border-dashed border-red-300 p-4 text-center">
              <p className="text-sm text-red-500">{error}</p>
            </div>
          ) : filteredJobs.length === 0 ? (
            <div className={cn(
              'rounded-lg border border-dashed border-border p-6 text-center transition-colors',
              isDragging && 'border-accent/50 bg-accent/10'
            )}>
              <p className="text-sm text-muted-foreground">
                {isDragging ? 'Drop here' : (searchQuery || priorityFilter !== 'all') ? 'No matches' : 'No jobs'}
              </p>
            </div>
          ) : (
            <>
              {filteredJobs.map((job, index) => (
                <motion.div
                  key={job.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.03, duration: 0.2 }}
                >
                  <DraggableCard
                    job={job}
                    status={status}
                    onClick={() => onSelectJob(job)}
                  />
                </motion.div>
              ))}
              {hasMore && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="w-full text-muted-foreground hover:text-foreground"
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
          <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
        </div>
      ) : error ? (
        <div className="rounded-lg border border-dashed border-red-300 p-4 text-center">
          <p className="text-sm text-red-500">{error}</p>
        </div>
      ) : filteredJobs.length === 0 ? (
        <div className="rounded-lg border border-dashed border-border p-8 text-center">
          <p className="text-sm text-muted-foreground">
            {(searchQuery || priorityFilter !== 'all') ? 'No matches' : `No jobs in ${COLUMN_LABELS[status].toLowerCase()}`}
          </p>
        </div>
      ) : (
        <>
          {filteredJobs.map((job, index) => (
            <motion.div
              key={job.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.03, duration: 0.2 }}
            >
              <PipelineCard job={job} onClick={() => onSelectJob(job)} />
            </motion.div>
          ))}
          {hasMore && (
            <Button
              variant="ghost"
              size="sm"
              className="w-full text-muted-foreground hover:text-foreground"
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
