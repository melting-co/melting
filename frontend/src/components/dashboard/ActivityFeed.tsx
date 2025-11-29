import { useState } from 'react';
import { Building2, Briefcase, Users, Mail, Clock, ChevronDown, ChevronUp } from 'lucide-react';
import { Card } from '@/components/ui/card';
import type { Activity, ActivityType } from '@/types/dashboard';

function getActivityIcon(type: ActivityType) {
  switch (type) {
    case 'company_tracked':
      return <Building2 className="w-4 h-4 text-blue-500" />;
    case 'job_tracked':
      return <Briefcase className="w-4 h-4 text-green-500" />;
    case 'contact_tracked':
      return <Users className="w-4 h-4 text-purple-500" />;
    case 'message_sent':
    case 'message_received':
      return <Mail className="w-4 h-4 text-orange-500" />;
    default:
      return <Clock className="w-4 h-4 text-secondary" />;
  }
}

function getActivityLabel(type: ActivityType): string {
  switch (type) {
    case 'company_tracked':
      return 'Started tracking';
    case 'job_tracked':
      return 'Tracked job';
    case 'contact_tracked':
      return 'Added contact';
    case 'message_sent':
      return 'Sent message';
    case 'message_received':
      return 'Received message';
    default:
      return 'Activity';
  }
}

function formatTimestamp(timestamp: string | null): string {
  if (!timestamp) return '';

  const date = new Date(timestamp);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return 'Just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;

  return date.toLocaleDateString();
}

interface ActivityItemProps {
  activity: Activity;
}

function ActivityItem({ activity }: ActivityItemProps) {
  return (
    <div className="flex items-start gap-3 py-3">
      <div className="flex-shrink-0 mt-0.5">
        {getActivityIcon(activity.activity_type)}
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm text-primary truncate">
          <span className="text-secondary">{getActivityLabel(activity.activity_type)}</span>
          {' '}
          <span className="font-medium">{activity.entity_name}</span>
        </p>
        <p className="text-xs text-muted mt-0.5">
          {formatTimestamp(activity.timestamp)}
          {activity.status && (
            <span className="ml-2 capitalize">• {activity.status.replace(/_/g, ' ')}</span>
          )}
        </p>
      </div>
    </div>
  );
}

interface ActivityFeedProps {
  activities: Activity[];
  defaultExpanded?: boolean;
}

export function ActivityFeed({ activities, defaultExpanded = true }: ActivityFeedProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  return (
    <Card className="p-6">
      <button
        className="w-full flex items-center justify-between text-left"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <h3 className="text-sm font-medium text-secondary">
          Recent Activity {activities.length > 0 && `(${activities.length})`}
        </h3>
        <div className="text-secondary">
          {isExpanded ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </div>
      </button>

      {isExpanded && (
        <>
          {activities.length === 0 ? (
            <p className="text-sm text-muted text-center py-4 mt-2">
              No recent activity. Start by tracking a company!
            </p>
          ) : (
            <div className="divide-y divide-border mt-2">
              {activities.map((activity, index) => (
                <ActivityItem key={`${activity.entity_id}-${index}`} activity={activity} />
              ))}
            </div>
          )}
        </>
      )}
    </Card>
  );
}
