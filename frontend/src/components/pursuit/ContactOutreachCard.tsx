import { Mail, Clock, FileEdit, MessageCircle, Pause } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import type { SequenceEnrollment, EnrollmentStatus } from '@/types/pursuit';

interface ContactOutreachCardProps {
  enrollment: SequenceEnrollment;
  onReviewDraft: () => void;
  onViewDetails: () => void;
  onViewConversation?: () => void;
}

const statusConfig: Record<
  EnrollmentStatus,
  { label: string; color: string; icon: React.ReactNode }
> = {
  draft_pending: {
    label: 'Draft ready',
    color: 'border-l-amber-500',
    icon: <FileEdit className="h-3.5 w-3.5 text-amber-500" />,
  },
  responded: {
    label: 'Replied!',
    color: 'border-l-green-500',
    icon: <MessageCircle className="h-3.5 w-3.5 text-green-500" />,
  },
  active: {
    label: 'In sequence',
    color: 'border-l-blue-500',
    icon: <Mail className="h-3.5 w-3.5 text-blue-500" />,
  },
  paused: {
    label: 'Paused',
    color: 'border-l-gray-400',
    icon: <Pause className="h-3.5 w-3.5 text-gray-400" />,
  },
  completed: {
    label: 'Completed',
    color: 'border-l-gray-300',
    icon: <Mail className="h-3.5 w-3.5 text-gray-400" />,
  },
  bounced: {
    label: 'Bounced',
    color: 'border-l-red-500',
    icon: <Mail className="h-3.5 w-3.5 text-red-500" />,
  },
  error: {
    label: 'Error',
    color: 'border-l-red-500',
    icon: <Mail className="h-3.5 w-3.5 text-red-500" />,
  },
};

export function ContactOutreachCard({
  enrollment,
  onReviewDraft,
  onViewDetails,
  onViewConversation,
}: ContactOutreachCardProps) {
  const { contact, status, current_step, next_step_at, step_info } = enrollment;
  const config = statusConfig[status];
  const totalSteps = step_info?.total_steps || 4;

  const needsAction = status === 'draft_pending' || status === 'responded';

  return (
    <div
      className={cn(
        'bg-card border border-border rounded-md p-3 cursor-pointer',
        'hover:border-primary/50 transition-all',
        'border-l-2',
        config.color
      )}
      onClick={onViewDetails}
    >
      {/* Contact name and title */}
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <h4 className="font-medium text-sm text-foreground truncate">
            {contact.first_name} {contact.last_name}
          </h4>
          {contact.title && (
            <p className="text-xs text-muted-foreground truncate">{contact.title}</p>
          )}
        </div>
        <div className="flex items-center gap-1 text-xs text-muted-foreground">
          {config.icon}
        </div>
      </div>

      {/* Status info */}
      <div className="mt-2 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs">
          {needsAction ? (
            <span
              className={cn(
                'font-medium',
                status === 'draft_pending' && 'text-amber-600',
                status === 'responded' && 'text-green-600'
              )}
            >
              {config.label}
            </span>
          ) : (
            <>
              <span className="text-muted-foreground">
                Step {current_step}/{totalSteps}
              </span>
              {next_step_at && (
                <span className="flex items-center gap-1 text-muted-foreground">
                  <Clock className="h-3 w-3" />
                  {formatNextDate(next_step_at)}
                </span>
              )}
            </>
          )}
        </div>

        {/* Action button */}
        {needsAction && (
          <Button
            size="sm"
            variant={status === 'responded' ? 'default' : 'outline'}
            className="h-7 text-xs px-3"
            onClick={(e) => {
              e.stopPropagation();
              if (status === 'responded' && onViewConversation) {
                onViewConversation();
              } else {
                onReviewDraft();
              }
            }}
          >
            {status === 'draft_pending' ? 'Review Draft →' : 'View Response'}
          </Button>
        )}
      </div>
    </div>
  );
}

function formatNextDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffDays = Math.floor((date.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Tomorrow';
  if (diffDays < 7) return `${diffDays}d`;

  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}
