/**
 * Shared kanban components for pipeline views.
 * Used by both the main PipelinePage and company-specific job kanban.
 */

import { useDraggable, useDroppable } from '@dnd-kit/core';
import { CSS } from '@dnd-kit/utilities';
import { GripVertical, Flame, Thermometer, Snowflake, MapPin, Clock, Building2, DollarSign } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { TrackedJob, JobTrackingStatus } from '@/types';

// =============================================================================
// Constants
// =============================================================================

export const COLUMN_ORDER: JobTrackingStatus[] = ['saved', 'applied', 'interviewing', 'offer', 'rejected'];

export const COLUMN_LABELS: Record<JobTrackingStatus, string> = {
  saved: 'Saved',
  applied: 'Applied',
  interviewing: 'Interview',
  offer: 'Offer',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
};

export const COLUMN_COLORS: Record<JobTrackingStatus, string> = {
  saved: 'bg-muted text-muted-foreground',
  applied: 'bg-blue-500/25 text-blue-600',
  interviewing: 'bg-amber-500/25 text-amber-600',
  offer: 'bg-emerald-500/25 text-emerald-600',
  rejected: 'bg-red-500/25 text-red-600',
  withdrawn: 'bg-gray-500/25 text-gray-500',
};

export const COLUMN_BORDER_COLORS: Record<JobTrackingStatus, string> = {
  saved: 'border-t-muted-foreground/40',
  applied: 'border-t-blue-500',
  interviewing: 'border-t-amber-500',
  offer: 'border-t-emerald-500',
  rejected: 'border-t-red-500',
  withdrawn: 'border-t-gray-500',
};

// =============================================================================
// Helpers
// =============================================================================

export function formatSalary(min?: number, max?: number): string | null {
  if (!min && !max) return null;
  const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
  if (min && max) return `${format(min)}-${format(max)}`;
  if (min) return `${format(min)}+`;
  return `Up to ${format(max!)}`;
}

// =============================================================================
// Priority Helpers
// =============================================================================

export type Priority = 'hot' | 'warm' | 'cold';

export function getPriorityFromStatus(status: JobTrackingStatus): Priority | null {
  if (status === 'interviewing' || status === 'offer') return 'hot';
  if (status === 'applied') return 'warm';
  if (status === 'saved') return 'cold';
  return null; // rejected/withdrawn
}

interface PriorityIconProps {
  status: JobTrackingStatus;
  className?: string;
}

export function PriorityIcon({ status, className }: PriorityIconProps) {
  const priority = getPriorityFromStatus(status);
  if (!priority) return null;

  if (priority === 'hot') {
    return <Flame className={cn('w-3.5 h-3.5 text-red-500', className)} />;
  }
  if (priority === 'warm') {
    return <Thermometer className={cn('w-3.5 h-3.5 text-amber-500', className)} />;
  }
  return <Snowflake className={cn('w-3.5 h-3.5 text-blue-500', className)} />;
}

export function getDaysInStage(job: TrackedJob): number {
  const createdAt = job.tracking?.created_at;
  if (!createdAt) return 0;
  return Math.floor((Date.now() - new Date(createdAt).getTime()) / (1000 * 60 * 60 * 24));
}

export interface NextAction {
  text: string;
  type: 'action' | 'interview';
}

export function getNextAction(job: TrackedJob): NextAction | null {
  const status = job.tracking?.status;
  if (!status) return null;

  if (status === 'saved') {
    return { text: 'Apply', type: 'action' };
  }

  if (status === 'applied') {
    const appliedAt = job.tracking?.applied_at;
    if (appliedAt) {
      const daysSinceApplied = Math.floor(
        (Date.now() - new Date(appliedAt).getTime()) / (1000 * 60 * 60 * 24)
      );
      if (daysSinceApplied >= 7) {
        return { text: 'Follow up', type: 'action' };
      }
    }
    return null;
  }

  if (status === 'interviewing' && job.next_interview) {
    const date = new Date(job.next_interview.date);
    const formattedDate = date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
    });
    return {
      text: `${job.next_interview.type} · ${formattedDate}`,
      type: 'interview',
    };
  }

  return null;
}

// =============================================================================
// DroppableColumn - Wrapper that makes a column a drop target
// =============================================================================

interface DroppableColumnProps {
  status: JobTrackingStatus;
  children: React.ReactNode;
}

export function DroppableColumn({ status, children }: DroppableColumnProps) {
  const { isOver, setNodeRef } = useDroppable({
    id: status,
  });

  return (
    <div
      ref={setNodeRef}
      className={cn(
        'flex flex-col rounded-lg transition-colors',
        isOver && 'bg-accent/10 ring-2 ring-accent/20'
      )}
    >
      {children}
    </div>
  );
}

// =============================================================================
// DraggableCard - Card wrapper that makes it draggable
// =============================================================================

interface DraggableCardProps {
  job: TrackedJob;
  status: JobTrackingStatus;
  onClick?: () => void;
}

export function DraggableCard({ job, status, onClick }: DraggableCardProps) {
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
  onClick?: () => void;
  isDragging?: boolean;
  dragHandleProps?: React.HTMLAttributes<HTMLDivElement>;
  /** Whether to show company name (default true) */
  showCompany?: boolean;
}

export function PipelineCard({ job, onClick, isDragging, dragHandleProps, showCompany = true }: PipelineCardProps) {
  const salary = formatSalary(job.salary_min, job.salary_max);
  const daysInStage = getDaysInStage(job);
  const nextAction = getNextAction(job);
  const skills = job.enrichment?.additional_data?.skills?.slice(0, 3) ?? [];
  const location = job.location;
  const remotePolicy = job.remote_policy;
  const dateAdded = job.tracking?.created_at
    ? new Date(job.tracking.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
    : null;
  const status = job.tracking?.status;

  return (
    <div
      className={cn(
        'glass-card p-3 transition-colors group',
        onClick && 'cursor-pointer',
        isDragging
          ? 'shadow-lg ring-2 ring-accent'
          : 'hover:border-accent/30'
      )}
      onClick={onClick}
    >
      {/* Header row */}
      <div className="flex items-start gap-2">
        {/* Drag handle */}
        {dragHandleProps && (
          <div
            {...dragHandleProps}
            className="flex-shrink-0 mt-0.5 cursor-grab active:cursor-grabbing text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity"
            onClick={(e) => e.stopPropagation()}
          >
            <GripVertical className="h-3.5 w-3.5" />
          </div>
        )}

        <div className="flex-1 min-w-0">
          {/* Title + Priority */}
          <div className="flex items-center justify-between gap-1">
            <h3 className="text-sm font-semibold text-foreground truncate">
              {job.title}
            </h3>
            {status && <PriorityIcon status={status} />}
          </div>

          {/* Company with icon */}
          {showCompany && job.company?.name && (
            <p className="text-xs text-muted-foreground flex items-center gap-1 mt-0.5">
              <Building2 className="w-3 h-3 flex-shrink-0" />
              {job.company.name}
            </p>
          )}
        </div>
      </div>

      {/* Details */}
      <div className="mt-2 space-y-1">
        {/* Salary */}
        {salary && (
          <p className="text-[11px] text-muted-foreground flex items-center gap-1">
            <DollarSign className="w-3 h-3 flex-shrink-0" />
            {salary}
          </p>
        )}

        {/* Location with remote badge */}
        {(location || remotePolicy) && (
          <p className="text-[11px] text-muted-foreground flex items-center gap-1">
            <MapPin className="w-3 h-3 flex-shrink-0" />
            <span className="truncate">{location || ''}</span>
            {remotePolicy && (
              <span className="ml-auto px-1.5 py-0 h-4 inline-flex items-center rounded border border-border text-[9px] capitalize">
                {remotePolicy}
              </span>
            )}
          </p>
        )}
      </div>

      {/* Timeline */}
      <div className="mt-2 pt-2 border-t border-border/50 flex items-center justify-between">
        <p className="text-[10px] text-muted-foreground flex items-center gap-1">
          <Clock className="w-3 h-3" />
          {daysInStage}d in stage
        </p>
        {dateAdded && <p className="text-[10px] text-muted-foreground">{dateAdded}</p>}
      </div>

      {/* Next action callout */}
      {nextAction && (
        <div className="mt-1.5 px-2 py-1 rounded bg-accent/10 border border-accent/20">
          <p className="text-[10px] text-accent font-medium truncate">
            {nextAction.text}
          </p>
        </div>
      )}

      {/* Skills tags */}
      {skills.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {skills.map((skill) => (
            <span
              key={skill}
              className="px-1.5 py-0 h-4 inline-flex items-center rounded bg-elevated text-[9px] text-muted-foreground"
            >
              {skill}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
