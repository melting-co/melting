import { Mail, Clock, FileEdit, Pause, UserX, Send, AlertCircle, Linkedin } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import type { SequenceEnrollment, EnrollmentStatus } from '@/types/pursuit';

interface ContactOutreachCardProps {
  enrollment: SequenceEnrollment;
  onReviewDraft: () => void;
  onViewDetails: () => void;
}

const statusConfig: Record<
  EnrollmentStatus,
  { label: string; color: string; icon: React.ReactNode }
> = {
  active: {
    label: 'Ready for draft',
    color: 'border-l-amber-500',
    icon: <FileEdit className="h-3.5 w-3.5 text-amber-500" />,
  },
  draft_pending: {
    label: 'Draft ready',
    color: 'border-l-amber-500',
    icon: <FileEdit className="h-3.5 w-3.5 text-amber-500" />,
  },
  awaiting_response: {
    label: 'Awaiting response',
    color: 'border-l-blue-500',
    icon: <Send className="h-3.5 w-3.5 text-blue-500" />,
  },
  paused: {
    label: 'Paused',
    color: 'border-l-gray-400',
    icon: <Pause className="h-3.5 w-3.5 text-gray-400" />,
  },
  engaged: {
    label: 'Replied',
    color: 'border-l-green-500',
    icon: <Mail className="h-3.5 w-3.5 text-green-500" />,
  },
  exhausted: {
    label: 'Exhausted',
    color: 'border-l-gray-300',
    icon: <UserX className="h-3.5 w-3.5 text-gray-400" />,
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
}: ContactOutreachCardProps) {
  const { contact, status, current_step, last_sent_at, step_info } = enrollment;
  const config = statusConfig[status];
  const totalSteps = step_info?.total_steps || 3;

  // Check if contact has been enriched but has no email
  const hasEmail = !!contact.email;
  const isEnriched = !!contact.enriched_at;
  const noEmailAfterEnrich = isEnriched && !hasEmail;
  const hasLinkedIn = !!contact.linkedin_url;

  // Determine display based on status
  const needsAction = status === 'draft_pending' || status === 'active';
  const isAwaiting = status === 'awaiting_response';
  const isExhausted = status === 'exhausted';

  // Build status display text
  const getStatusDisplay = () => {
    if (needsAction) {
      return (
        <>
          <span className="text-muted-foreground">
            Step {current_step} of {totalSteps}
          </span>
          <span className="text-amber-600 font-medium">Draft ready</span>
        </>
      );
    }

    if (isAwaiting) {
      const isAwaitingFinalResponse = current_step > totalSteps;
      return (
        <>
          <span className="text-muted-foreground">
            {isAwaitingFinalResponse
              ? `All ${totalSteps} steps sent`
              : `Step ${current_step} of ${totalSteps}`}
          </span>
          {last_sent_at && (
            <span className="flex items-center gap-1 text-muted-foreground">
              <Clock className="h-3 w-3" />
              Sent {formatSentDate(last_sent_at)}
            </span>
          )}
        </>
      );
    }

    if (isExhausted) {
      // For exhausted, current_step is past the last step (e.g., 4 for a 3-step sequence)
      const stepsCompleted = Math.min(current_step - 1, totalSteps);
      return (
        <span className="text-muted-foreground">
          Completed {stepsCompleted} {stepsCompleted === 1 ? 'step' : 'steps'} · No response
        </span>
      );
    }

    // Default for paused, bounced, error
    return (
      <>
        <span className="text-muted-foreground">
          Step {current_step} of {totalSteps}
        </span>
        <span className="text-muted-foreground">{config.label}</span>
      </>
    );
  };

  return (
    <div
      className={cn(
        'bg-card border border-border rounded-md p-3 cursor-pointer',
        'hover:border-primary/50 transition-all',
        'border-l-2',
        noEmailAfterEnrich ? 'border-l-orange-500' : config.color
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
          {noEmailAfterEnrich ? (
            <AlertCircle className="h-3.5 w-3.5 text-orange-500" />
          ) : (
            config.icon
          )}
        </div>
      </div>

      {/* No email warning */}
      {noEmailAfterEnrich && (
        <div className="mt-2 flex items-center gap-1.5 text-xs text-amber-500 bg-amber-500/10 border border-amber-500/20 rounded px-2 py-1">
          <AlertCircle className="h-3 w-3 flex-shrink-0" />
          <span>No email found</span>
          {hasLinkedIn && (
            <>
              <span className="text-muted-foreground">·</span>
              <span className="flex items-center gap-1">
                <Linkedin className="h-3 w-3" />
                LinkedIn only
              </span>
            </>
          )}
        </div>
      )}

      {/* Status info */}
      <div className="mt-2 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs">
          {getStatusDisplay()}
        </div>

        {/* Action button - only for draft_pending with email */}
        {needsAction && hasEmail && (
          <Button
            size="sm"
            variant="outline"
            className="h-7 text-xs px-3"
            onClick={(e) => {
              e.stopPropagation();
              onReviewDraft();
            }}
          >
            Review Draft &rarr;
          </Button>
        )}

        {/* LinkedIn button for contacts without email */}
        {noEmailAfterEnrich && hasLinkedIn && (
          <Button
            size="sm"
            variant="outline"
            className="h-7 text-xs px-3 gap-1"
            onClick={(e) => {
              e.stopPropagation();
              window.open(contact.linkedin_url, '_blank');
            }}
          >
            <Linkedin className="h-3 w-3" />
            Message
          </Button>
        )}
      </div>
    </div>
  );
}

/**
 * Format a sent date as "X days ago" or similar relative time
 */
function formatSentDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  // Handle edge cases (negative or zero)
  if (diffDays <= 0) return 'today';
  if (diffDays === 1) return '1 day ago';
  if (diffDays < 7) return `${diffDays} days ago`;
  if (diffDays < 14) return '1 week ago';
  if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;

  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}
