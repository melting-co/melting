import { useState, useEffect, useRef } from 'react';
import {
  Calendar,
  Clock,
  Star,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Plus,
  MapPin,
  Briefcase,
  Users,
  DollarSign,
  Sparkles,
  X,
  Check,
  Loader2,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedJob, JobActivity, JobStatus, JobPriority, EnrichmentStatus } from '@/types/pursuit';

interface JobDetailPanelProps {
  open: boolean;
  job: TrackedJob | null;
  onClose: () => void;
  getTimeline: (jobId: string) => Promise<JobActivity[]>;
  updateStatus: (jobId: string, status: JobStatus) => Promise<void>;
  updatePriority: (jobId: string, priority: JobPriority) => Promise<void>;
  addActivity: (
    jobId: string,
    activityType: string,
    details?: Record<string, unknown>
  ) => Promise<void>;
  onJobUpdated?: () => void;
  onRemove?: (jobId: string) => Promise<void>;
}

const STATUS_OPTIONS: { value: JobStatus; label: string }[] = [
  { value: 'interested', label: 'Interested' },
  { value: 'applied', label: 'Applied' },
  { value: 'interviewing', label: 'Interviewing' },
  { value: 'offer', label: 'Offer' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'withdrawn', label: 'Withdrawn' },
];

const PRIORITY_OPTIONS: { value: JobPriority; label: string; color: string }[] = [
  { value: 'high', label: 'High', color: 'text-amber-500' },
  { value: 'medium', label: 'Medium', color: 'text-blue-500' },
  { value: 'low', label: 'Low', color: 'text-muted-foreground' },
];

export function JobDetailPanel({
  open,
  job,
  onClose,
  getTimeline,
  updateStatus: _updateStatus,
  updatePriority,
  addActivity,
  onJobUpdated,
  onRemove,
}: JobDetailPanelProps) {
  const [timeline, setTimeline] = useState<JobActivity[]>([]);
  const [isLoadingTimeline, setIsLoadingTimeline] = useState(false);
  const [priorityDropdownOpen, setPriorityDropdownOpen] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const [isAddingNote, setIsAddingNote] = useState(false);
  const [isRemoving, setIsRemoving] = useState(false);
  const [noteText, setNoteText] = useState('');
  const [showAllRequirements, setShowAllRequirements] = useState(false);
  const [isEnriching, setIsEnriching] = useState(false);
  const [localEnrichmentStatus, setLocalEnrichmentStatus] = useState<EnrichmentStatus>(null);
  const [dropdownPosition, setDropdownPosition] = useState({ top: 0, left: 0 });
  const priorityButtonRef = useRef<HTMLButtonElement>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  // Fetch timeline when job changes
  useEffect(() => {
    if (open && job) {
      setIsLoadingTimeline(true);
      setLocalEnrichmentStatus(job.enrichment_status ?? null);
      getTimeline(job.job_id)
        .then(setTimeline)
        .catch((err) => console.error('Failed to fetch timeline:', err))
        .finally(() => setIsLoadingTimeline(false));
    }
  }, [open, job, getTimeline]);

  // Handle escape key
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };

    if (open) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }

    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [open, onClose]);

  if (!open || !job) return null;

  const handlePriorityChange = async (newPriority: JobPriority) => {
    setIsUpdating(true);
    try {
      await updatePriority(job.job_id, newPriority);
    } catch (err) {
      console.error('Failed to update priority:', err);
    } finally {
      setIsUpdating(false);
      setPriorityDropdownOpen(false);
    }
  };

  const handleAddNote = async () => {
    if (!noteText.trim()) return;

    try {
      await addActivity(job.job_id, 'note_added', { note: noteText.trim() });
      // Refresh timeline
      const updatedTimeline = await getTimeline(job.job_id);
      setTimeline(updatedTimeline);
      // Reset form
      setNoteText('');
      setIsAddingNote(false);
    } catch (err) {
      console.error('Failed to add note:', err);
    }
  };

  const handleCancelNote = () => {
    setNoteText('');
    setIsAddingNote(false);
  };

  const handleRemoveJob = async () => {
    if (!onRemove || !confirm('Remove this job from your pipeline?')) return;
    setIsRemoving(true);
    try {
      await onRemove(job.job_id);
      onClose();
    } catch (err) {
      console.error('Failed to remove job:', err);
    } finally {
      setIsRemoving(false);
    }
  };

  const handleEnrichJob = async () => {
    setIsEnriching(true);
    setLocalEnrichmentStatus('in_progress');

    // Start SSE listener BEFORE triggering enrichment
    const eventSource = new EventSource(API_ENDPOINTS.JOBS.ENRICH_EVENTS(job.job_id), {
      withCredentials: true,
    });

    const timeout = setTimeout(() => {
      eventSource.close();
      // Timeout - try refetching to check status
      onJobUpdated?.();
      setIsEnriching(false);
    }, 60000); // 60 second timeout

    eventSource.addEventListener('job_enrich', (event: MessageEvent) => {
      try {
        const data = JSON.parse(event.data);
        if (data.status === 'success' && data.job) {
          clearTimeout(timeout);
          eventSource.close();
          setLocalEnrichmentStatus('completed');
          onJobUpdated?.();
          setIsEnriching(false);
        } else if (data.status === 'failed') {
          clearTimeout(timeout);
          eventSource.close();
          setLocalEnrichmentStatus(null);
          setIsEnriching(false);
        }
      } catch {
        // Ignore parse errors
      }
    });

    eventSource.onerror = () => {
      clearTimeout(timeout);
      eventSource.close();
      onJobUpdated?.();
      setIsEnriching(false);
    };

    // Now trigger the enrichment
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.JOBS.ENRICH(job.job_id), {
        method: 'POST',
      });
      if (!response.ok) {
        clearTimeout(timeout);
        eventSource.close();
        setLocalEnrichmentStatus(null);
        setIsEnriching(false);
      }
    } catch (err) {
      console.error('Failed to enrich job:', err);
      clearTimeout(timeout);
      eventSource.close();
      setLocalEnrichmentStatus(null);
      setIsEnriching(false);
    }
  };

  const currentStatus = STATUS_OPTIONS.find((s) => s.value === job.status);
  const currentPriority = PRIORITY_OPTIONS.find((p) => p.value === (job.priority || 'low'));

  const isEnriched = localEnrichmentStatus === 'completed' || job.enrichment_status === 'completed';
  const isEnrichmentInProgress = localEnrichmentStatus === 'in_progress' || job.enrichment_status === 'in_progress';
  const jobDetails = job.job_details;
  const requirements = jobDetails?.requirements || [];
  const skills = jobDetails?.additional_data?.skills || [];
  const benefits = jobDetails?.additional_data?.benefits || [];
  const visibleRequirements = showAllRequirements ? requirements : requirements.slice(0, 5);

  return (
    <>
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative z-10 w-full max-w-[680px] max-h-[85vh] overflow-hidden bg-background rounded-lg shadow-xl border border-border mx-4 flex flex-col">
        {/* Header */}
        <div className="flex items-start justify-between p-6 border-b border-border shrink-0">
          <div className="flex-1 min-w-0 pr-4">
            <h2 className="text-xl font-semibold text-foreground truncate">{job.title}</h2>
            <p className="text-sm text-muted-foreground mt-1">{job.company_name}</p>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-md hover:bg-muted transition-colors shrink-0 cursor-pointer"
          >
            <X className="h-5 w-5 text-muted-foreground" />
          </button>
        </div>

        {/* Content - scrollable */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Status and Priority row */}
          <div className="flex items-start gap-6 flex-wrap">
            {/* Status badge and Priority control */}
            <div className="flex items-center gap-4">
              {/* Status - read-only badge */}
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Status</label>
                <span className="inline-flex items-center px-3 py-1.5 rounded-md bg-muted text-sm text-foreground">
                  {currentStatus?.label || job.status}
                </span>
              </div>

              {/* Priority dropdown */}
              <div>
                <label className="block text-xs text-muted-foreground mb-1">Priority</label>
                <button
                  ref={priorityButtonRef}
                  onClick={() => {
                    if (!priorityDropdownOpen && priorityButtonRef.current) {
                      const rect = priorityButtonRef.current.getBoundingClientRect();
                      setDropdownPosition({
                        top: rect.bottom + 4,
                        left: rect.left,
                      });
                    }
                    setPriorityDropdownOpen(!priorityDropdownOpen);
                  }}
                  disabled={isUpdating}
                  className={cn(
                    'flex items-center gap-2 px-3 py-1.5 rounded-md border border-border cursor-pointer',
                    'bg-card hover:bg-muted transition-colors text-sm',
                    isUpdating && 'opacity-50 cursor-not-allowed'
                  )}
                >
                  <Star
                    className={cn(
                      'h-3.5 w-3.5',
                      currentPriority?.color,
                      job.priority === 'high' && 'fill-current'
                    )}
                  />
                  {currentPriority?.label || 'Low'}
                  <ChevronDown className="h-4 w-4" />
                </button>
              </div>
            </div>

            {/* Quick info badges - show enriched data if available */}
            <div className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
              {/* Salary - only show if enriched */}
              {isEnriched && jobDetails?.salary && (jobDetails.salary.min || jobDetails.salary.max) && (
                <div className="flex items-center gap-1.5 text-green-600">
                  <DollarSign className="h-4 w-4" />
                  <span>{formatSalary(jobDetails.salary)}</span>
                </div>
              )}

              {/* Location */}
              {job.location && (
                <div className="flex items-center gap-1.5">
                  <MapPin className="h-4 w-4" />
                  <span>{job.location}</span>
                </div>
              )}

              {/* Remote policy */}
              {(isEnriched ? jobDetails?.additional_data?.remote_policy : job.remote_policy) && (
                <span className="text-muted-foreground">
                  {isEnriched ? jobDetails?.additional_data?.remote_policy : job.remote_policy}
                </span>
              )}

              {/* Employment type */}
              {(isEnriched ? jobDetails?.additional_data?.employment_type : job.employment_type) && (
                <span className="text-muted-foreground">
                  {isEnriched ? jobDetails?.additional_data?.employment_type : job.employment_type}
                </span>
              )}

              {/* Team size - only if enriched */}
              {isEnriched && jobDetails?.additional_data?.team_size && (
                <div className="flex items-center gap-1.5">
                  <Users className="h-4 w-4" />
                  <span>Team: {jobDetails.additional_data.team_size}</span>
                </div>
              )}
            </div>
          </div>

          {/* Enriched content section */}
          {isEnriched ? (
            <div className="space-y-4">
              {/* Skills */}
              {skills.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-foreground mb-2">Skills</h4>
                  <div className="flex flex-wrap gap-1.5">
                    {skills.map((skill, idx) => (
                      <Badge key={idx} variant="secondary" className="text-xs">
                        {skill}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}

              {/* Requirements */}
              {requirements.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-foreground mb-2">Requirements</h4>
                  <ul className="space-y-1.5">
                    {visibleRequirements.map((req, idx) => (
                      <li key={idx} className="flex items-start gap-2 text-sm text-muted-foreground">
                        <Check className="h-4 w-4 text-green-500 mt-0.5 shrink-0" />
                        <span>{req}</span>
                      </li>
                    ))}
                  </ul>
                  {requirements.length > 5 && (
                    <button
                      onClick={() => setShowAllRequirements(!showAllRequirements)}
                      className="mt-2 text-sm text-primary hover:underline flex items-center gap-1 cursor-pointer"
                    >
                      {showAllRequirements ? (
                        <>
                          <ChevronUp className="h-4 w-4" />
                          Show less
                        </>
                      ) : (
                        <>
                          <ChevronDown className="h-4 w-4" />
                          +{requirements.length - 5} more
                        </>
                      )}
                    </button>
                  )}
                </div>
              )}

              {/* Benefits */}
              {benefits.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-foreground mb-2">Benefits</h4>
                  <p className="text-sm text-muted-foreground">
                    {benefits.join(' · ')}
                  </p>
                </div>
              )}

              {/* Reports to */}
              {jobDetails?.additional_data?.reports_to && (
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Briefcase className="h-4 w-4" />
                  <span>Reports to: {jobDetails.additional_data.reports_to}</span>
                </div>
              )}
            </div>
          ) : (
            /* Non-enriched state - show CTA */
            <div className="p-4 bg-muted/30 rounded-lg border border-border">
              {isEnrichmentInProgress ? (
                <div className="flex items-center gap-3">
                  <Loader2 className="h-5 w-5 text-primary animate-spin" />
                  <div>
                    <p className="text-sm font-medium text-foreground">Loading job details...</p>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      Extracting salary, skills, and requirements
                    </p>
                  </div>
                </div>
              ) : (
                <div className="flex items-center justify-between gap-4">
                  <div className="flex items-start gap-3">
                    <Sparkles className="h-5 w-5 text-primary mt-0.5 shrink-0" />
                    <div>
                      <p className="text-sm font-medium text-foreground">
                        Load details for salary, skills, and more
                      </p>
                      <p className="text-xs text-muted-foreground mt-0.5">
                        Salary, skills, requirements, and benefits
                      </p>
                    </div>
                  </div>
                  <Button
                    size="sm"
                    onClick={handleEnrichJob}
                    disabled={isEnriching}
                  >
                    {isEnriching ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      'Load Job Details'
                    )}
                  </Button>
                </div>
              )}
            </div>
          )}

          {/* Match score - show if available */}
          {job.match_score && (
            <div className="p-3 bg-muted/50 rounded-lg">
              <div className="flex items-center gap-2 mb-2">
                <span className="text-sm font-medium text-foreground">Match Score</span>
                <span
                  className={cn(
                    'text-sm font-semibold',
                    job.match_score >= 80
                      ? 'text-green-600'
                      : job.match_score >= 60
                      ? 'text-amber-600'
                      : 'text-muted-foreground'
                  )}
                >
                  {job.match_score}%
                </span>
              </div>
              {job.match_reasons && job.match_reasons.length > 0 && (
                <ul className="text-xs text-muted-foreground space-y-1">
                  {job.match_reasons.map((reason, i) => (
                    <li key={i} className="flex items-start gap-1.5">
                      <span className="text-green-500 mt-0.5">✓</span>
                      {reason}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Key dates */}
          <div className="flex flex-wrap gap-4 text-sm">
            {job.applied_at && (
              <div className="flex items-center gap-1.5 text-muted-foreground">
                <Clock className="h-4 w-4" />
                <span>Applied: {formatDate(job.applied_at)}</span>
              </div>
            )}
            {job.interview_date && (
              <div className="flex items-center gap-1.5 text-primary">
                <Calendar className="h-4 w-4" />
                <span>Interview: {formatDate(job.interview_date)}</span>
              </div>
            )}
          </div>

          {/* Divider */}
          <div className="border-t border-border" />

          {/* Timeline */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <h4 className="text-sm font-medium text-foreground">Activity Timeline</h4>
              {!isAddingNote && (
                <Button variant="ghost" size="sm" onClick={() => setIsAddingNote(true)}>
                  <Plus className="h-4 w-4 mr-1" />
                  Add Note
                </Button>
              )}
            </div>

            {/* Inline note input */}
            {isAddingNote && (
              <div className="mb-4 p-3 bg-muted/30 rounded-lg border border-border">
                <p className="text-xs text-muted-foreground mb-2">
                  Add a timestamped note to the timeline
                </p>
                <textarea
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  placeholder="e.g., Had a great call with the hiring manager..."
                  className="w-full px-3 py-2 text-sm bg-card border border-border rounded-md resize-none focus:outline-none focus:ring-1 focus:ring-primary"
                  rows={3}
                  autoFocus
                />
                <div className="flex justify-end gap-2 mt-2">
                  <Button variant="ghost" size="sm" onClick={handleCancelNote}>
                    Cancel
                  </Button>
                  <Button size="sm" onClick={handleAddNote} disabled={!noteText.trim()}>
                    Add to Timeline
                  </Button>
                </div>
              </div>
            )}

            {isLoadingTimeline ? (
              <div className="text-sm text-muted-foreground py-4 text-center">
                Loading timeline...
              </div>
            ) : timeline.length === 0 ? (
              <div className="text-sm text-muted-foreground py-4 text-center">
                No activities yet
              </div>
            ) : (
              <div className="space-y-3 max-h-[200px] overflow-y-auto">
                {timeline.map((activity) => (
                  <TimelineItem key={activity.id} activity={activity} />
                ))}
              </div>
            )}
          </div>

          {/* Notes section - only show if there are static notes */}
          {job.notes && (
            <div>
              <h4 className="text-sm font-medium text-foreground mb-2">Notes</h4>
              <div className="p-3 bg-muted/30 rounded-lg text-sm text-muted-foreground whitespace-pre-wrap">
                {job.notes}
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-border shrink-0 flex items-center gap-2">
          <Button variant="outline" size="sm" className="flex-1" asChild>
            <a
              href={job.application_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center justify-center gap-2"
            >
              <ExternalLink className="h-4 w-4" />
              View Job Posting
            </a>
          </Button>
          {onRemove && (
            <Button
              variant="ghost"
              size="sm"
              onClick={handleRemoveJob}
              disabled={isRemoving}
              className="text-red-600 hover:text-red-700 hover:bg-red-50"
            >
              {isRemoving ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                'Remove'
              )}
            </Button>
          )}
        </div>

      </div>
    </div>

    {/* Priority dropdown - rendered OUTSIDE modal container to escape backdrop-blur containing block */}
    {priorityDropdownOpen && (
      <>
        <div
          className="fixed inset-0 z-[60]"
          onClick={() => setPriorityDropdownOpen(false)}
        />
        <div
          className="fixed z-[70] border border-border rounded-md shadow-lg py-1 min-w-[100px] bg-zinc-900"
          style={{ top: dropdownPosition.top, left: dropdownPosition.left }}
        >
          {PRIORITY_OPTIONS.map((option) => (
            <button
              key={option.value}
              onClick={() => handlePriorityChange(option.value)}
              className={cn(
                'w-full px-3 py-1.5 text-left text-sm hover:bg-muted transition-colors flex items-center gap-2 cursor-pointer',
                option.value === job.priority && 'bg-muted'
              )}
            >
              <Star
                className={cn(
                  'h-3.5 w-3.5',
                  option.color,
                  option.value === 'high' && 'fill-current'
                )}
              />
              {option.label}
            </button>
          ))}
        </div>
      </>
    )}
    </>
  );
}

function TimelineItem({ activity }: { activity: JobActivity }) {
  const activityLabel = formatActivityType(activity.activity_type);
  const details = activity.details;

  return (
    <div className="flex gap-3 text-sm">
      <div className="flex-shrink-0 w-2 h-2 mt-1.5 rounded-full bg-border" />
      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between gap-2">
          <span className="font-medium text-foreground">{activityLabel}</span>
          <span className="text-xs text-muted-foreground">
            {formatDate(activity.created_at)}
          </span>
        </div>
        {details && Object.keys(details).length > 0 && (
          <div className="mt-0.5 text-muted-foreground">
            {(details as Record<string, string>).note && (
              <p>{(details as Record<string, string>).note}</p>
            )}
            {(details as Record<string, string>).interviewer && (
              <p>Interviewer: {(details as Record<string, string>).interviewer}</p>
            )}
            {(details as Record<string, string>).interview_type && (
              <p>Type: {(details as Record<string, string>).interview_type}</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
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

function formatDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;

  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: date.getFullYear() !== now.getFullYear() ? 'numeric' : undefined,
  });
}

function formatSalary(salary: { min?: number; max?: number; currency?: string }): string {
  const currency = salary.currency || 'USD';
  const symbol = currency === 'USD' ? '$' : currency;

  const formatAmount = (amount: number) => {
    if (amount >= 1_000_000) return `${symbol}${(amount / 1_000_000).toFixed(1)}M`;
    if (amount >= 1_000) return `${symbol}${Math.round(amount / 1_000)}K`;
    return `${symbol}${amount.toLocaleString()}`;
  };

  const { min, max } = salary;
  if (min && max) return `${formatAmount(min)} - ${formatAmount(max)}`;
  if (min) return `From ${formatAmount(min)}`;
  if (max) return `Up to ${formatAmount(max)}`;
  return '';
}
