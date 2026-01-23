import { Link } from 'react-router-dom';
import {
  ExternalLink,
  MapPin,
  Calendar,
  Clock,
  DollarSign,
  ChevronRight,
  RefreshCw,
  Sparkles,
  Loader2,
  ArrowRight,
  Bookmark,
} from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Badge,
} from '@/components/ui';
import { cn } from '@/lib/utils';
import type { Job, TrackedJob, JobTrackingStatus } from '@/types';

// Type guard to check if job is a TrackedJob
function isTrackedJob(job: Job | TrackedJob | null): job is TrackedJob {
  return job !== null && 'tracking' in job && job.tracking !== undefined;
}

interface JobDetailPanelProps {
  job: Job | TrackedJob | null;
  open: boolean;
  onClose: () => void;
  companyName?: string;
  /** Called when user wants to enrich job data via scraping service */
  onEnrich?: () => Promise<void> | void;
  /** Whether enrichment is in progress */
  isEnriching?: boolean;
  /** Called when user updates status */
  onUpdateStatus?: (jobId: string, status: JobTrackingStatus) => Promise<void>;
  /** Whether status update is in progress */
  isUpdatingStatus?: boolean;
  /** Called when user wants to save/track the job */
  onSaveJob?: (jobId: string) => Promise<void> | void;
  /** Whether save is in progress */
  isSavingJob?: boolean;
}

const PIPELINE_STAGES: { key: JobTrackingStatus; label: string }[] = [
  { key: 'saved', label: 'Saved' },
  { key: 'applied', label: 'Applied' },
  { key: 'interviewing', label: 'Interview' },
  { key: 'offer', label: 'Offer' },
];

function PipelineStepper({ status }: { status: JobTrackingStatus }) {
  const currentIndex = PIPELINE_STAGES.findIndex((s) => s.key === status);

  return (
    <div className="flex items-center gap-1">
      {PIPELINE_STAGES.map((stage, i) => {
        const isComplete = i < currentIndex;
        const isCurrent = i === currentIndex;
        const isPending = i > currentIndex;

        return (
          <div key={stage.key} className="flex items-center">
            <div
              className={cn(
                'flex items-center justify-center w-6 h-6 rounded-full text-xs font-medium',
                isComplete && 'bg-accent text-white',
                isCurrent && 'border-2 border-accent text-accent',
                isPending && 'border border-border text-muted'
              )}
            >
              {isComplete ? '✓' : i + 1}
            </div>
            {i < PIPELINE_STAGES.length - 1 && (
              <ChevronRight
                className={cn(
                  'w-4 h-4 mx-1',
                  isComplete ? 'text-accent' : 'text-muted'
                )}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

export function JobDetailPanel({
  job,
  open,
  onClose,
  companyName,
  onEnrich,
  isEnriching = false,
  onUpdateStatus,
  isUpdatingStatus = false,
  onSaveJob,
  isSavingJob = false,
}: JobDetailPanelProps) {
  const tracked = job && isTrackedJob(job) ? job : null;

  if (!job) return null;

  const handleUpdateStatus = async (status: JobTrackingStatus) => {
    if (onUpdateStatus && job) {
      await onUpdateStatus(job.id, status);
    }
  };

  const formatSalary = () => {
    const min = job.salary_min;
    const max = job.salary_max;
    if (!min && !max) return null;
    const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
    if (min && max) return `${format(min)} - ${format(max)}`;
    if (min) return `${format(min)}+`;
    return `Up to ${format(max!)}`;
  };

  const formatPostedDate = (dateStr?: string) => {
    if (!dateStr) return null;
    const date = new Date(dateStr);
    const now = new Date();
    const diffDays = Math.floor(
      (now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24)
    );
    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  };

  const formatInterviewDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', {
      weekday: 'short',
      month: 'short',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    });
  };

  const salary = formatSalary();
  const postedDate = formatPostedDate(job.posted_at);

  const getStatusBadgeVariant = (status: JobTrackingStatus) => {
    switch (status) {
      case 'interviewing':
        return 'default';
      case 'offer':
        return 'success';
      case 'rejected':
      case 'withdrawn':
        return 'error';
      default:
        return 'secondary';
    }
  };

  const getNextActionButton = () => {
    if (!tracked?.tracking || !onUpdateStatus) return null;

    switch (tracked.tracking.status) {
      case 'saved':
        return (
          <Button
            size="sm"
            onClick={() => handleUpdateStatus('applied')}
            disabled={isUpdatingStatus}
          >
            {isUpdatingStatus ? (
              <Loader2 className="h-4 w-4 animate-spin mr-1.5" />
            ) : null}
            Mark Applied
          </Button>
        );
      case 'applied':
        return (
          <Button
            size="sm"
            onClick={() => handleUpdateStatus('interviewing')}
            disabled={isUpdatingStatus}
          >
            {isUpdatingStatus ? (
              <Loader2 className="h-4 w-4 animate-spin mr-1.5" />
            ) : null}
            Mark Interviewing
          </Button>
        );
      default:
        return null;
    }
  };

  return (
    <Dialog open={open} onClose={onClose} position="right">
      <DialogHeader onClose={onClose}>
        <DialogTitle>{job.title}</DialogTitle>
        <p className="text-sm text-secondary mt-1">
          {companyName || job.company?.name}
          {job.department && ` · ${job.department}`}
        </p>
      </DialogHeader>

      <DialogContent>
        <div className="space-y-5">
          {/* Quick Info */}
          <div className="flex flex-wrap gap-x-4 gap-y-2 text-sm">
            {job.location && (
              <div className="flex items-center gap-1.5 text-secondary">
                <MapPin className="h-4 w-4" />
                <span>
                  {job.location.split(',')[0]}
                  {job.remote_policy === 'remote' && ' / Remote'}
                  {job.remote_policy === 'hybrid' && ' / Hybrid'}
                </span>
              </div>
            )}
            {salary && (
              <div className="flex items-center gap-1.5 text-secondary">
                <DollarSign className="h-4 w-4" />
                <span>{salary}</span>
              </div>
            )}
            {postedDate && (
              <div className="flex items-center gap-1.5 text-muted">
                <Clock className="h-4 w-4" />
                <span>Posted {postedDate}</span>
              </div>
            )}
          </div>

          {/* Status section - for tracked jobs */}
          {tracked?.tracking && (
            <div className="bg-surface rounded-lg border border-border p-4">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-medium text-primary">Status</span>
                <Badge variant={getStatusBadgeVariant(tracked.tracking.status)}>
                  {tracked.tracking.status.charAt(0).toUpperCase() +
                    tracked.tracking.status.slice(1)}
                </Badge>
              </div>
              <PipelineStepper status={tracked.tracking.status} />
              {tracked.tracking.applied_at && (
                <p className="text-xs text-muted mt-2">
                  Applied{' '}
                  {new Date(tracked.tracking.applied_at).toLocaleDateString(
                    'en-US',
                    { month: 'short', day: 'numeric' }
                  )}
                </p>
              )}
            </div>
          )}

          {/* Next Interview Preview */}
          {tracked?.next_interview && (
            <div className="bg-accent/10 rounded-lg border border-accent/20 p-4">
              <div className="flex items-center gap-2 mb-2">
                <Calendar className="h-4 w-4 text-accent" />
                <span className="text-sm font-medium text-accent">
                  Next Interview
                </span>
              </div>
              <p className="text-sm text-primary font-medium">
                {tracked.next_interview.type}
              </p>
              <p className="text-sm text-secondary">
                {formatInterviewDate(tracked.next_interview.date)}
              </p>
              {tracked.next_interview.with && (
                <p className="text-xs text-muted mt-1">
                  With: {tracked.next_interview.with}
                </p>
              )}
            </div>
          )}

          {/* Enrichment status */}
          {job.enrichment_status === 'processing' && (
            <div className="flex items-center gap-2 p-3 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800">
              <Loader2 className="h-4 w-4 text-amber-600 animate-spin" />
              <p className="text-sm text-amber-800 dark:text-amber-200">
                Fetching job details...
              </p>
            </div>
          )}

          {/* Brief description preview */}
          {job.enrichment?.description && (
            <div>
              <h4 className="text-sm font-medium text-primary mb-2">
                Description
              </h4>
              <p className="text-sm text-secondary line-clamp-3">
                {job.enrichment.description}
              </p>
            </div>
          )}

          {/* Manage Application CTA - for tracked jobs */}
          {tracked && (
            <Link
              to={`/jobs/${job.id}`}
              onClick={onClose}
              className="flex items-center justify-between p-4 bg-accent/5 hover:bg-accent/10 rounded-lg border border-accent/20 transition-colors group"
            >
              <div>
                <p className="text-sm font-medium text-accent">
                  Manage Application
                </p>
                <p className="text-xs text-muted">
                  View timeline, interviews, offer details, and notes
                </p>
              </div>
              <ArrowRight className="h-5 w-5 text-accent group-hover:translate-x-1 transition-transform" />
            </Link>
          )}
        </div>
      </DialogContent>

      {/* Footer actions */}
      <div className="flex items-center justify-between p-6 border-t border-border">
        <div className="flex items-center gap-3">
          {job.application_url && (
            <a
              href={job.application_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover"
            >
              View Posting
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
          {onEnrich && !job.enriched_at && (
            <Button
              variant="ghost"
              size="sm"
              onClick={onEnrich}
              disabled={isEnriching}
            >
              {isEnriching ? (
                <>
                  <RefreshCw className="h-4 w-4 mr-1.5 animate-spin" />
                  Enriching...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4 mr-1.5" />
                  Enrich Details
                </>
              )}
            </Button>
          )}
          {job.enriched_at && (
            <Link
              to={`/jobs/${job.id}?tab=details`}
              onClick={onClose}
              className="inline-flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover"
            >
              <Sparkles className="h-3.5 w-3.5" />
              View Job Details
            </Link>
          )}
        </div>
        <div className="flex items-center gap-2">
          {!tracked && onSaveJob && (
            <Button
              size="sm"
              onClick={() => onSaveJob(job.id)}
              disabled={isSavingJob}
            >
              {isSavingJob ? (
                <Loader2 className="h-4 w-4 animate-spin mr-1.5" />
              ) : (
                <Bookmark className="h-4 w-4 mr-1.5" />
              )}
              Save Job
            </Button>
          )}
          {getNextActionButton()}
        </div>
      </div>
    </Dialog>
  );
}
