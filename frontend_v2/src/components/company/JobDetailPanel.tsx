import { useState } from 'react';
import {
  ExternalLink,
  MapPin,
  Calendar,
  Clock,
  Briefcase,
  DollarSign,
  Edit3,
  ChevronRight,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Badge,
  Textarea,
} from '@/components/ui';
import { cn } from '@/lib/utils';
import type { TrackedJob, JobTrackingStatus } from '@/types';

interface JobDetailPanelProps {
  job: TrackedJob | null;
  open: boolean;
  onClose: () => void;
  companyName?: string;
  /** Called when user wants to enrich job data via scraping service */
  onEnrich?: () => Promise<void> | void;
  /** Whether enrichment is in progress */
  isEnriching?: boolean;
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
}: JobDetailPanelProps) {
  const [isEditingNotes, setIsEditingNotes] = useState(false);
  const [notes, setNotes] = useState(job?.tracking?.notes || '');
  const [showFullDescription, setShowFullDescription] = useState(false);

  if (!job) return null;

  const formatSalary = () => {
    const min = job.salary_min;
    const max = job.salary_max;
    if (!min && !max) return null;
    const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
    if (min && max) return `${format(min)} - ${format(max)}`;
    if (min) return `${format(min)}+`;
    return `Up to ${format(max!)}`;
  };

  const formatEmploymentType = (type?: string) => {
    if (!type) return null;
    return type
      .replace('_', ' ')
      .replace(/\b\w/g, (l) => l.toUpperCase());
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
  const employmentType = formatEmploymentType(job.employment_type);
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
    switch (job.tracking?.status) {
      case 'saved':
        return <Button>Mark as Applied</Button>;
      case 'applied':
        return <Button>Schedule Interview</Button>;
      case 'interviewing':
        return <Button>Record Outcome</Button>;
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
        <div className="space-y-6">
          {/* Location, Salary, Type row */}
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
            {employmentType && (
              <div className="flex items-center gap-1.5 text-secondary">
                <Briefcase className="h-4 w-4" />
                <span>{employmentType}</span>
              </div>
            )}
            {job.experience_level && (
              <div className="flex items-center gap-1.5 text-secondary">
                <span className="text-muted">Level:</span>
                <span>{job.experience_level}</span>
              </div>
            )}
            {postedDate && (
              <div className="flex items-center gap-1.5 text-muted">
                <Clock className="h-4 w-4" />
                <span>Posted {postedDate}</span>
              </div>
            )}
          </div>

          {/* Status section */}
          {job.tracking && (
            <div className="bg-surface rounded-lg border border-border p-4">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-medium text-primary">Status</span>
                <Badge variant={getStatusBadgeVariant(job.tracking.status)}>
                  {job.tracking.status.charAt(0).toUpperCase() +
                    job.tracking.status.slice(1)}
                </Badge>
              </div>
              <PipelineStepper status={job.tracking.status} />
              {job.tracking.applied_at && (
                <p className="text-xs text-muted mt-2">
                  Applied{' '}
                  {new Date(job.tracking.applied_at).toLocaleDateString(
                    'en-US',
                    { month: 'short', day: 'numeric' }
                  )}
                </p>
              )}
            </div>
          )}

          {/* Next Interview */}
          {job.next_interview && (
            <div className="bg-accent/10 rounded-lg border border-accent/20 p-4">
              <div className="flex items-center gap-2 mb-2">
                <Calendar className="h-4 w-4 text-accent" />
                <span className="text-sm font-medium text-accent">
                  Next Interview
                </span>
              </div>
              <p className="text-sm text-primary font-medium">
                {job.next_interview.type}
              </p>
              <p className="text-sm text-secondary">
                {formatInterviewDate(job.next_interview.date)}
              </p>
              {job.next_interview.with && (
                <p className="text-xs text-muted mt-1">
                  With: {job.next_interview.with}
                </p>
              )}
            </div>
          )}

          {/* Description */}
          {job.description && (
            <div>
              <h4 className="text-sm font-medium text-primary mb-2">
                Description
              </h4>
              <div
                className={cn(
                  'text-sm text-secondary',
                  !showFullDescription && 'line-clamp-4'
                )}
              >
                {job.description}
              </div>
              {job.description.length > 200 && (
                <button
                  onClick={() => setShowFullDescription(!showFullDescription)}
                  className="text-sm text-accent hover:text-accent-hover mt-1"
                >
                  {showFullDescription ? 'Show less' : 'Show more'}
                </button>
              )}
            </div>
          )}

          {/* Notes */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <h4 className="text-sm font-medium text-primary">Your Notes</h4>
              {!isEditingNotes && (
                <button
                  onClick={() => setIsEditingNotes(true)}
                  className="text-muted hover:text-secondary"
                >
                  <Edit3 className="h-4 w-4" />
                </button>
              )}
            </div>
            {isEditingNotes ? (
              <div className="space-y-2">
                <Textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Add notes about this job..."
                  rows={3}
                />
                <div className="flex justify-end gap-2">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      setNotes(job.tracking?.notes || '');
                      setIsEditingNotes(false);
                    }}
                  >
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => {
                      // TODO: Save notes via API
                      setIsEditingNotes(false);
                    }}
                  >
                    Save
                  </Button>
                </div>
              </div>
            ) : (
              <p className="text-sm text-secondary">
                {notes || (
                  <span className="text-muted italic">No notes yet</span>
                )}
              </p>
            )}
          </div>
        </div>
      </DialogContent>

      {/* Footer actions */}
      <div className="flex items-center justify-between p-6 border-t border-border">
        <div className="flex items-center gap-3">
          {job.url && (
            <a
              href={job.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 text-sm text-accent hover:text-accent-hover"
            >
              View Posting
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
          {onEnrich && (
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
        </div>
        <div className="flex items-center gap-2">
          {getNextActionButton()}
        </div>
      </div>
    </Dialog>
  );
}
