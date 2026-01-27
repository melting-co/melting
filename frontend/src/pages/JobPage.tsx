import { useParams, Link, useSearchParams } from 'react-router-dom';
import { useState } from 'react';
import {
  ArrowLeft,
  Building2,
  ExternalLink,
  MapPin,
  DollarSign,
  Loader2,
  AlertCircle,
  ChevronRight,
  Calendar,
  Clock,
  Plus,
  Bookmark,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent, Button, Badge } from '@/components/ui';
import { cn } from '@/lib/utils';
import {
  useJobTrackingData,
  useJobTimeline,
  useJobInterviews,
  useJobOffer,
  useJobActivity,
  useJobStatus,
  useJobNotes,
} from '@/hooks/useJobTracking';
import { useTrackJob } from '@/hooks/useTrackJob';
import {
  TimelineTab,
  DetailsTab,
  InterviewsTab,
  OfferTab,
  NotesTab,
  ScheduleInterviewModal,
  CompleteInterviewModal,
  RecordOfferModal,
  AcceptOfferModal,
  DeclineOfferModal,
  AddActivityModal,
} from '@/components/job';
import type { JobTrackingStatus, Interview, FullTrackedJob } from '@/types';

// =============================================================================
// Pipeline Stepper
// =============================================================================

const PIPELINE_STAGES: { key: JobTrackingStatus; label: string }[] = [
  { key: 'saved', label: 'Saved' },
  { key: 'applied', label: 'Applied' },
  { key: 'interviewing', label: 'Interview' },
  { key: 'offer', label: 'Offer' },
];

function PipelineStepper({
  status,
  onStatusChange,
  isUpdating,
}: {
  status: JobTrackingStatus;
  onStatusChange?: (status: JobTrackingStatus) => void;
  isUpdating?: boolean;
}) {
  const currentIndex = PIPELINE_STAGES.findIndex((s) => s.key === status);
  const isTerminal = status === 'rejected' || status === 'withdrawn';

  return (
    <div className="flex items-center gap-2">
      {PIPELINE_STAGES.map((stage, i) => {
        const isComplete = i < currentIndex;
        const isCurrent = i === currentIndex && !isTerminal;
        const isPending = i > currentIndex || isTerminal;
        const canClick = onStatusChange && i === currentIndex + 1 && !isTerminal;

        return (
          <div key={stage.key} className="flex items-center">
            <button
              onClick={() => canClick && onStatusChange(stage.key)}
              disabled={!canClick || isUpdating}
              className={cn(
                'flex flex-col items-center gap-1 px-3 py-2 rounded-lg transition-colors',
                canClick && 'hover:bg-elevated cursor-pointer',
                !canClick && 'cursor-default'
              )}
            >
              <div
                className={cn(
                  'flex items-center justify-center w-8 h-8 rounded-full text-sm font-medium transition-colors',
                  isComplete && 'bg-accent text-white',
                  isCurrent && 'border-2 border-accent text-accent',
                  isPending && 'border border-border text-muted'
                )}
              >
                {isComplete ? '✓' : i + 1}
              </div>
              <span
                className={cn(
                  'text-xs',
                  isCurrent ? 'text-accent font-medium' : 'text-muted'
                )}
              >
                {stage.label}
              </span>
            </button>
            {i < PIPELINE_STAGES.length - 1 && (
              <ChevronRight
                className={cn(
                  'w-4 h-4',
                  isComplete ? 'text-accent' : 'text-muted'
                )}
              />
            )}
          </div>
        );
      })}

      {/* Terminal states */}
      {isTerminal && (
        <>
          <ChevronRight className="w-4 h-4 text-muted" />
          <div className="flex flex-col items-center gap-1 px-3 py-2">
            <div className="flex items-center justify-center w-8 h-8 rounded-full bg-error/20 text-error text-sm font-medium">
              ✕
            </div>
            <span className="text-xs text-error font-medium">
              {status === 'rejected' ? 'Rejected' : 'Withdrawn'}
            </span>
          </div>
        </>
      )}
    </div>
  );
}

// =============================================================================
// Job Page
// =============================================================================

// Type guard to check if job is a FullTrackedJob
function isFullTrackedJob(job: unknown): job is FullTrackedJob {
  return job !== null && typeof job === 'object' && 'tracking' in job;
}

export function JobPage() {
  const { jobId } = useParams();
  const [searchParams] = useSearchParams();
  const defaultTab = searchParams.get('tab') || 'timeline';

  // Modal states
  const [showScheduleInterview, setShowScheduleInterview] = useState(false);
  const [showCompleteInterview, setShowCompleteInterview] = useState(false);
  const [completingInterview, setCompletingInterview] = useState<Interview | null>(null);
  const [showRecordOffer, setShowRecordOffer] = useState(false);
  const [showAcceptOffer, setShowAcceptOffer] = useState(false);
  const [showDeclineOffer, setShowDeclineOffer] = useState(false);
  const [showAddActivity, setShowAddActivity] = useState(false);

  // Data fetching - now supports both tracked and untracked jobs
  const { job, isTracked, isLoading, error, refetch } = useJobTrackingData(jobId);
  const { activities, refetch: refetchTimeline } = useJobTimeline(isTracked ? jobId : undefined);

  // Track job mutation (for untracked jobs)
  const { trackJob, isLoading: isTracking } = useTrackJob();

  // Mutation hooks
  const { updateStatus, isLoading: isUpdatingStatus } = useJobStatus(jobId ?? '', refetch);
  const { scheduleInterview, completeInterview, isLoading: isInterviewLoading } = useJobInterviews(
    jobId ?? '',
    () => {
      refetch();
      refetchTimeline();
    }
  );
  const { recordOffer, acceptOffer, declineOffer, isLoading: isOfferLoading } = useJobOffer(
    jobId ?? '',
    () => {
      refetch();
      refetchTimeline();
    }
  );
  const { addActivity, isLoading: isActivityLoading } = useJobActivity(jobId ?? '', () => {
    refetch();
    refetchTimeline();
  });
  const { updateNotes, isLoading: isNotesLoading } = useJobNotes(jobId ?? '', refetch);

  // Loading state
  if (isLoading) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8 flex items-center justify-center min-h-[400px]">
        <Loader2 className="h-6 w-6 animate-spin text-muted" />
      </div>
    );
  }

  // Error state
  if (error || !job) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-center gap-2 text-error mb-4">
          <AlertCircle className="h-5 w-5" />
          <p className="text-secondary">{error || 'Job not found'}</p>
        </div>
        <Link to="/" className="text-accent hover:text-accent-hover text-sm">
          Back to Dashboard
        </Link>
      </div>
    );
  }

  const formatSalary = () => {
    const min = job.salary_min;
    const max = job.salary_max;
    if (!min && !max) return null;
    const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
    if (min && max) return `${format(min)} - ${format(max)}`;
    if (min) return `${format(min)}+`;
    return `Up to ${format(max!)}`;
  };

  const salary = formatSalary();

  // For tracked jobs, get tracking-specific data
  const trackedJob = isFullTrackedJob(job) ? job : null;
  const upcomingInterviews = trackedJob?.interviews?.filter(
    (i) => !i.completed_at && new Date(i.scheduled_at) > new Date()
  ) || [];
  const hasOffer = trackedJob?.tracking?.offer_details;

  // Handle saving untracked job
  const handleSaveJob = async () => {
    if (!jobId) return;
    await trackJob({ jobId });
    refetch(); // Refresh to get tracking data
  };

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

  const handleCompleteInterview = (interview: Interview) => {
    setCompletingInterview(interview);
    setShowCompleteInterview(true);
  };

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      {/* Breadcrumb */}
      <Link
        to={`/companies/${job.company_id}?tab=jobs`}
        className="inline-flex items-center gap-1 text-sm text-secondary hover:text-primary transition-colors mb-6"
      >
        <ArrowLeft className="h-4 w-4" />
        {job.company?.name || 'Back to Company'}
      </Link>

      {/* Job Header */}
      <div className="mb-6">
        <div className="flex items-start gap-4">
          {/* Company Logo */}
          <div className="flex-shrink-0 w-14 h-14 rounded-lg bg-elevated flex items-center justify-center">
            {(trackedJob?.company?.logo_url || (job.company as { logo_url?: string })?.logo_url) ? (
              <img
                src={trackedJob?.company?.logo_url || (job.company as { logo_url?: string })?.logo_url}
                alt={job.company?.name || 'Company'}
                className="w-10 h-10 rounded object-contain"
              />
            ) : (
              <Building2 className="w-6 h-6 text-secondary" />
            )}
          </div>

          {/* Job info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 flex-wrap">
              <h1 className="text-2xl font-semibold text-primary">{job.title}</h1>
              {trackedJob && (
                <Badge variant={getStatusBadgeVariant(trackedJob.tracking.status)}>
                  {trackedJob.tracking.status.charAt(0).toUpperCase() + trackedJob.tracking.status.slice(1)}
                </Badge>
              )}
              {!trackedJob && (
                <Button
                  size="sm"
                  onClick={handleSaveJob}
                  disabled={isTracking}
                >
                  {isTracking ? (
                    <Loader2 className="h-4 w-4 animate-spin mr-1.5" />
                  ) : (
                    <Bookmark className="h-4 w-4 mr-1.5" />
                  )}
                  Save Job
                </Button>
              )}
              {job.application_url && (
                <a
                  href={job.application_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-sm text-accent hover:text-accent-hover"
                >
                  View Posting
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              )}
            </div>
            <div className="flex items-center gap-4 mt-1 text-sm text-secondary flex-wrap">
              <span>{job.company?.name}</span>
              {job.location && (
                <span className="flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5" />
                  {job.location.split(',')[0]}
                </span>
              )}
              {salary && (
                <span className="flex items-center gap-1">
                  <DollarSign className="h-3.5 w-3.5" />
                  {salary}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Pipeline Stepper - only for tracked jobs */}
        {trackedJob && (
          <div className="mt-6 p-4 bg-surface rounded-lg border border-border">
            <PipelineStepper
              status={trackedJob.tracking.status}
              onStatusChange={updateStatus}
              isUpdating={isUpdatingStatus}
            />
          </div>
        )}

        {/* Quick Info Cards - only for tracked jobs */}
        {trackedJob && (
          <div className="grid grid-cols-2 gap-4 mt-4">
            {/* Next Interview */}
            {upcomingInterviews[0] && (
              <div className="p-4 bg-accent/10 rounded-lg border border-accent/20">
                <div className="flex items-center gap-2 mb-2">
                  <Calendar className="h-4 w-4 text-accent" />
                  <span className="text-sm font-medium text-accent">Next Interview</span>
                </div>
                <p className="text-sm text-primary font-medium">
                  {upcomingInterviews[0].interview_type.replace('_', ' ')}
                </p>
                <p className="text-sm text-secondary">
                  {new Date(upcomingInterviews[0].scheduled_at).toLocaleDateString('en-US', {
                    weekday: 'short',
                    month: 'short',
                    day: 'numeric',
                    hour: 'numeric',
                    minute: '2-digit',
                  })}
                </p>
                {upcomingInterviews[0].interviewer_name && (
                  <p className="text-xs text-muted mt-1">
                    With: {upcomingInterviews[0].interviewer_name}
                  </p>
                )}
              </div>
            )}

            {/* Application Date */}
            {trackedJob.tracking.applied_at && (
              <div className="p-4 bg-surface rounded-lg border border-border">
                <div className="flex items-center gap-2 mb-2">
                  <Clock className="h-4 w-4 text-muted" />
                  <span className="text-sm font-medium text-secondary">Applied</span>
                </div>
                <p className="text-sm text-primary">
                  {new Date(trackedJob.tracking.applied_at).toLocaleDateString('en-US', {
                    month: 'long',
                    day: 'numeric',
                    year: 'numeric',
                  })}
                </p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Tabs */}
      <Tabs defaultValue={trackedJob ? defaultTab : 'details'}>
        {/* Only show tab list for tracked jobs (untracked only has Details) */}
        {trackedJob && (
          <div className="flex items-center justify-between mb-4">
            <TabsList>
              <TabsTrigger value="timeline">Timeline</TabsTrigger>
              <TabsTrigger value="details">Details</TabsTrigger>
              <TabsTrigger value="interviews">
                Interviews
                {upcomingInterviews.length > 0 && (
                  <span className="ml-1.5 px-1.5 py-0.5 text-xs bg-accent/20 text-accent rounded-full">
                    {upcomingInterviews.length}
                  </span>
                )}
              </TabsTrigger>
              <TabsTrigger value="offer">
                Offer
                {hasOffer && (
                  <span className="ml-1.5 w-2 h-2 bg-success rounded-full" />
                )}
              </TabsTrigger>
              <TabsTrigger value="notes">Notes</TabsTrigger>
            </TabsList>

            {/* Quick Actions */}
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowScheduleInterview(true)}
              >
                <Plus className="h-4 w-4 mr-1" />
                Interview
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowAddActivity(true)}
              >
                <Plus className="h-4 w-4 mr-1" />
                Activity
              </Button>
            </div>
          </div>
        )}

        {trackedJob && (
          <TabsContent value="timeline">
            <TimelineTab activities={activities} />
          </TabsContent>
        )}

        <TabsContent value="details">
          <DetailsTab job={job} />
        </TabsContent>

        {trackedJob && (
          <>
            <TabsContent value="interviews">
              <InterviewsTab
                interviews={trackedJob.interviews || []}
                onSchedule={() => setShowScheduleInterview(true)}
                onComplete={handleCompleteInterview}
              />
            </TabsContent>

            <TabsContent value="offer">
              <OfferTab
                offer={trackedJob.tracking.offer_details || null}
                onRecordOffer={() => setShowRecordOffer(true)}
                onAcceptOffer={() => setShowAcceptOffer(true)}
                onDeclineOffer={() => setShowDeclineOffer(true)}
              />
            </TabsContent>

            <TabsContent value="notes">
              <NotesTab
                notes={trackedJob.tracking.notes || ''}
                onSave={updateNotes}
                isSaving={isNotesLoading}
              />
            </TabsContent>
          </>
        )}
      </Tabs>

      {/* Modals */}
      <ScheduleInterviewModal
        open={showScheduleInterview}
        onClose={() => setShowScheduleInterview(false)}
        onSubmit={async (data) => {
          const result = await scheduleInterview(data);
          if (result) setShowScheduleInterview(false);
        }}
        isLoading={isInterviewLoading}
      />

      <CompleteInterviewModal
        open={showCompleteInterview}
        onClose={() => {
          setShowCompleteInterview(false);
          setCompletingInterview(null);
        }}
        interview={completingInterview}
        onSubmit={async (data) => {
          const result = await completeInterview(data);
          if (result) {
            setShowCompleteInterview(false);
            setCompletingInterview(null);
          }
        }}
        isLoading={isInterviewLoading}
      />

      <RecordOfferModal
        open={showRecordOffer}
        onClose={() => setShowRecordOffer(false)}
        onSubmit={async (data) => {
          const result = await recordOffer(data);
          if (result) setShowRecordOffer(false);
        }}
        isLoading={isOfferLoading}
      />

      <AcceptOfferModal
        open={showAcceptOffer}
        onClose={() => setShowAcceptOffer(false)}
        onSubmit={async (data) => {
          const result = await acceptOffer(data);
          if (result) setShowAcceptOffer(false);
        }}
        isLoading={isOfferLoading}
      />

      <DeclineOfferModal
        open={showDeclineOffer}
        onClose={() => setShowDeclineOffer(false)}
        onSubmit={async (data) => {
          const result = await declineOffer(data);
          if (result) setShowDeclineOffer(false);
        }}
        isLoading={isOfferLoading}
      />

      <AddActivityModal
        open={showAddActivity}
        onClose={() => setShowAddActivity(false)}
        onSubmit={async (data) => {
          const result = await addActivity(data);
          if (result) setShowAddActivity(false);
        }}
        isLoading={isActivityLoading}
      />
    </div>
  );
}
