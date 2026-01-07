import { useMemo } from 'react';
import { Plus } from 'lucide-react';
import { JobCard } from './JobCard';
import { Spinner } from '@/components/ui/spinner';
import { cn } from '@/lib/utils';
import type { TrackedJob, JobStatus } from '@/types/pursuit';

interface JobsKanbanProps {
  jobs: TrackedJob[];
  isLoading: boolean;
  onJobClick: (job: TrackedJob) => void;
  onStatusChange: (jobId: string, newStatus: JobStatus) => void;
  onAddJob?: () => void;
}

interface KanbanColumn {
  id: JobStatus;
  title: string;
  color: string;
}

const COLUMNS: KanbanColumn[] = [
  { id: 'interested', title: 'Interested', color: 'bg-blue-500' },
  { id: 'applied', title: 'Applied', color: 'bg-yellow-500' },
  { id: 'interviewing', title: 'Interviewing', color: 'bg-purple-500' },
  { id: 'offer', title: 'Offer', color: 'bg-green-500' },
  { id: 'rejected', title: 'Rejected', color: 'bg-red-500' },
  { id: 'withdrawn', title: 'Withdrawn', color: 'bg-gray-500' },
];

export function JobsKanban({
  jobs,
  isLoading,
  onJobClick,
  onStatusChange,
  onAddJob,
}: JobsKanbanProps) {
  // Group jobs by status
  const jobsByStatus = useMemo(() => {
    const grouped: Record<JobStatus, TrackedJob[]> = {
      interested: [],
      applied: [],
      interviewing: [],
      offer: [],
      rejected: [],
      withdrawn: [],
    };

    jobs.forEach((job) => {
      if (grouped[job.status]) {
        grouped[job.status].push(job);
      }
    });

    return grouped;
  }, [jobs]);

  if (isLoading && jobs.length === 0) {
    return (
      <div className="flex items-center justify-center py-12">
        <Spinner size="md" />
      </div>
    );
  }

  return (
    <div className="flex gap-3 overflow-x-auto pb-2">
      {COLUMNS.map((column) => (
        <KanbanColumnComponent
          key={column.id}
          column={column}
          jobs={jobsByStatus[column.id]}
          onJobClick={onJobClick}
          onStatusChange={onStatusChange}
          onAddJob={column.id === 'interested' ? onAddJob : undefined}
        />
      ))}
    </div>
  );
}

interface KanbanColumnComponentProps {
  column: KanbanColumn;
  jobs: TrackedJob[];
  onJobClick: (job: TrackedJob) => void;
  onStatusChange: (jobId: string, newStatus: JobStatus) => void;
  onAddJob?: () => void;
}

function KanbanColumnComponent({
  column,
  jobs,
  onJobClick,
  onStatusChange,
  onAddJob,
}: KanbanColumnComponentProps) {
  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const draggedJobId = e.dataTransfer.getData('text/plain');
    if (draggedJobId) {
      onStatusChange(draggedJobId, column.id);
    }
  };

  return (
    <div className="flex-shrink-0 w-48">
      {/* Column header */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <div className={cn('w-2 h-2 rounded-full', column.color)} />
          <h3 className="font-medium text-sm text-foreground">{column.title}</h3>
          <span className="text-xs text-muted-foreground bg-muted px-1.5 py-0.5 rounded">
            {jobs.length}
          </span>
        </div>
        {onAddJob && (
          <button
            onClick={onAddJob}
            className="p-1 hover:bg-muted rounded transition-colors cursor-pointer"
            title="Add job"
          >
            <Plus className="h-4 w-4 text-muted-foreground" />
          </button>
        )}
      </div>

      {/* Column content - drop zone */}
      <div
        onDragOver={handleDragOver}
        onDrop={handleDrop}
        className={cn(
          'min-h-[200px] rounded-lg p-2',
          'bg-muted/30 border border-border/50',
          'space-y-2'
        )}
      >
        {jobs.length === 0 ? (
          <div className="flex items-center justify-center h-24 text-xs text-muted-foreground">
            No jobs
          </div>
        ) : (
          jobs.map((job) => (
            <JobCardWithDrop
              key={job.id}
              job={job}
              currentStatus={column.id}
              onClick={() => onJobClick(job)}
              onStatusChange={onStatusChange}
            />
          ))
        )}
      </div>
    </div>
  );
}

interface JobCardWithDropProps {
  job: TrackedJob;
  currentStatus: JobStatus;
  onClick: () => void;
  onStatusChange: (jobId: string, newStatus: JobStatus) => void;
}

function JobCardWithDrop({
  job,
  currentStatus,
  onClick,
  onStatusChange,
}: JobCardWithDropProps) {
  const handleDragStart = (e: React.DragEvent) => {
    e.dataTransfer.setData('text/plain', job.job_id);
    e.dataTransfer.effectAllowed = 'move';
  };

  return (
    <div
      draggable
      onDragStart={handleDragStart}
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => {
        e.preventDefault();
        const draggedJobId = e.dataTransfer.getData('text/plain');
        if (draggedJobId && draggedJobId !== job.job_id) {
          onStatusChange(draggedJobId, currentStatus);
        }
      }}
    >
      <JobCard job={job} onClick={onClick} />
    </div>
  );
}
