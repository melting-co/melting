import { Calendar, Star, Clock } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { TrackedJob, JobPriority } from '@/types/pursuit';

interface JobCardProps {
  job: TrackedJob;
  onClick: () => void;
}

const priorityConfig: Record<JobPriority, { icon: React.ReactNode; color: string }> = {
  high: { icon: <Star className="h-3 w-3 fill-amber-500 text-amber-500" />, color: 'border-l-amber-500' },
  medium: { icon: <Star className="h-3 w-3 text-blue-500" />, color: 'border-l-blue-500' },
  low: { icon: null, color: 'border-l-border' },
};

export function JobCard({ job, onClick }: JobCardProps) {
  const priority = priorityConfig[job.priority || 'low'];
  const hasInterview = !!job.interview_date;

  return (
    <div
      onClick={onClick}
      className={cn(
        'bg-card border border-border rounded-md p-3 cursor-pointer',
        'hover:border-primary hover:shadow-sm transition-all',
        'border-l-2',
        priority.color
      )}
    >
      {/* Title */}
      <h4 className="font-medium text-sm text-foreground line-clamp-2">{job.title}</h4>

      {/* Meta info */}
      <div className="flex items-center gap-2 mt-2 text-xs text-muted-foreground">
        {/* Match score */}
        {job.match_score && (
          <span className="flex items-center gap-1">
            <span
              className={cn(
                'inline-block w-2 h-2 rounded-full',
                job.match_score >= 80
                  ? 'bg-green-500'
                  : job.match_score >= 60
                  ? 'bg-yellow-500'
                  : 'bg-gray-400'
              )}
            />
            {job.match_score}%
          </span>
        )}

        {/* Priority indicator */}
        {priority.icon && (
          <span className="flex items-center gap-0.5">{priority.icon}</span>
        )}

        {/* Interview date */}
        {hasInterview && (
          <span className="flex items-center gap-1 text-primary">
            <Calendar className="h-3 w-3" />
            {formatDate(job.interview_date!)}
          </span>
        )}

        {/* Applied date (for applied/interviewing status) */}
        {job.applied_at && !hasInterview && (
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            {formatDate(job.applied_at)}
          </span>
        )}
      </div>

      {/* Recent activity hint */}
      {job.recent_activities && job.recent_activities.length > 0 && job.recent_activities[0] && (
        <div className="mt-2 text-xs text-muted-foreground truncate">
          {formatActivityType(job.recent_activities[0].activity_type)}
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
  if (diffDays < 7) return `${diffDays}d ago`;

  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function formatActivityType(type: string): string {
  const labels: Record<string, string> = {
    added_to_pipeline: 'Added to pipeline',
    added_from_hunt: 'added from discovery',
    status_changed: 'Status changed',
    application_submitted: 'Application submitted',
    interview_scheduled: 'Interview scheduled',
    interview_completed: 'Interview completed',
    offer_received: 'Offer received',
    note_added: 'Note added',
  };
  return labels[type] || type.replace(/_/g, ' ');
}
