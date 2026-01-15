import {
  CheckCircle2,
  Circle,
  Calendar,
  MessageSquare,
  Award,
  XCircle,
  PlusCircle,
  ArrowRight,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import type { JobActivity, ActivityType } from '@/types';

interface TimelineTabProps {
  activities: JobActivity[];
}

const ACTIVITY_CONFIG: Record<
  ActivityType,
  { icon: typeof Circle; color: string; bgColor: string }
> = {
  tracked: {
    icon: PlusCircle,
    color: 'text-blue-600',
    bgColor: 'bg-blue-100 dark:bg-blue-900/30',
  },
  status_change: {
    icon: ArrowRight,
    color: 'text-purple-600',
    bgColor: 'bg-purple-100 dark:bg-purple-900/30',
  },
  interview_scheduled: {
    icon: Calendar,
    color: 'text-accent',
    bgColor: 'bg-accent/10',
  },
  interview_completed: {
    icon: CheckCircle2,
    color: 'text-green-600',
    bgColor: 'bg-green-100 dark:bg-green-900/30',
  },
  offer_received: {
    icon: Award,
    color: 'text-amber-600',
    bgColor: 'bg-amber-100 dark:bg-amber-900/30',
  },
  offer_accepted: {
    icon: CheckCircle2,
    color: 'text-green-600',
    bgColor: 'bg-green-100 dark:bg-green-900/30',
  },
  offer_declined: {
    icon: XCircle,
    color: 'text-red-600',
    bgColor: 'bg-red-100 dark:bg-red-900/30',
  },
  note_added: {
    icon: MessageSquare,
    color: 'text-gray-600',
    bgColor: 'bg-gray-100 dark:bg-gray-800',
  },
  custom: {
    icon: Circle,
    color: 'text-gray-600',
    bgColor: 'bg-gray-100 dark:bg-gray-800',
  },
};

function formatDate(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays === 0) {
    return 'Today';
  } else if (diffDays === 1) {
    return 'Yesterday';
  } else if (diffDays < 7) {
    return `${diffDays} days ago`;
  } else {
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: date.getFullYear() !== now.getFullYear() ? 'numeric' : undefined,
    });
  }
}

function formatTime(dateStr: string): string {
  return new Date(dateStr).toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  });
}

export function TimelineTab({ activities }: TimelineTabProps) {
  if (activities.length === 0) {
    return (
      <div className="text-center py-12">
        <Circle className="h-12 w-12 text-muted mx-auto mb-4" />
        <h3 className="text-lg font-medium text-primary mb-2">No activity yet</h3>
        <p className="text-secondary text-sm">
          Activity will appear here as you progress through your application.
        </p>
      </div>
    );
  }

  // Group activities by date
  const groupedActivities = activities.reduce<Record<string, JobActivity[]>>(
    (groups, activity) => {
      const date = formatDate(activity.occurred_at);
      if (!groups[date]) {
        groups[date] = [];
      }
      groups[date].push(activity);
      return groups;
    },
    {}
  );

  return (
    <div className="space-y-6">
      {Object.entries(groupedActivities).map(([date, dayActivities]) => (
        <div key={date}>
          <h3 className="text-sm font-medium text-muted mb-3">{date}</h3>
          <div className="space-y-3">
            {dayActivities.map((activity) => {
              const config = ACTIVITY_CONFIG[activity.activity_type] || ACTIVITY_CONFIG.custom;
              const Icon = config.icon;

              return (
                <div
                  key={activity.id}
                  className="flex gap-3 p-4 bg-surface rounded-lg border border-border"
                >
                  <div
                    className={cn(
                      'flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center',
                      config.bgColor
                    )}
                  >
                    <Icon className={cn('h-4 w-4', config.color)} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-medium text-primary">
                        {activity.title}
                      </p>
                      <span className="text-xs text-muted flex-shrink-0">
                        {formatTime(activity.occurred_at)}
                      </span>
                    </div>
                    {activity.notes && (
                      <p className="text-sm text-secondary mt-1">{activity.notes}</p>
                    )}
                    {activity.metadata && Object.keys(activity.metadata).length > 0 && (
                      <div className="mt-2 text-xs text-muted">
                        {'from_status' in activity.metadata && 'to_status' in activity.metadata && (
                          <span>
                            {String(activity.metadata.from_status)} → {String(activity.metadata.to_status)}
                          </span>
                        )}
                        {'outcome' in activity.metadata && (
                          <span
                            className={cn(
                              'px-1.5 py-0.5 rounded',
                              activity.metadata.outcome === 'positive' &&
                                'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
                              activity.metadata.outcome === 'negative' &&
                                'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400',
                              activity.metadata.outcome === 'neutral' &&
                                'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400'
                            )}
                          >
                            {String(activity.metadata.outcome)}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
