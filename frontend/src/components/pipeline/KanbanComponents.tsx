/**
 * Shared kanban components for pipeline views.
 * Used by both the main PipelinePage and company-specific job kanban.
 */

import { useDraggable, useDroppable } from '@dnd-kit/core';
import { CSS } from '@dnd-kit/utilities';
import { ExternalLink, GripVertical } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { TrackedJob, JobTrackingStatus } from '@/types';

// =============================================================================
// Constants
// =============================================================================

export const COLUMN_ORDER: JobTrackingStatus[] = ['saved', 'applied', 'interviewing', 'offer'];

export const COLUMN_LABELS: Record<JobTrackingStatus, string> = {
  saved: 'Saved',
  applied: 'Applied',
  interviewing: 'Interview',
  offer: 'Offer',
  rejected: 'Rejected',
  withdrawn: 'Withdrawn',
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
        'flex-1 min-w-[280px] max-w-[320px] flex flex-col rounded-lg transition-colors',
        isOver && 'bg-accent/5 ring-2 ring-accent/20'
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
  onClick: () => void;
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
  onClick: () => void;
  isDragging?: boolean;
  dragHandleProps?: React.HTMLAttributes<HTMLDivElement>;
  /** Whether to show company name (default true) */
  showCompany?: boolean;
}

export function PipelineCard({ job, onClick, isDragging, dragHandleProps, showCompany = true }: PipelineCardProps) {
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
              {showCompany && job.company?.name && (
                <p className="text-xs text-secondary truncate">{job.company.name}</p>
              )}
              <h3 className={cn(
                "text-sm font-medium text-primary truncate",
                showCompany && "mt-0.5"
              )}>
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
