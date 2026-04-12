import { useState, useMemo, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Briefcase, ExternalLink, Loader2, Check, Search, ChevronRight, MapPin, DollarSign, Clock, BarChart3, Send, Calendar, FileText, History, Circle, PlusCircle, ArrowRight, CheckCircle2, Award, XCircle, MessageSquare, Plus, Bot, MoreHorizontal, UserMinus, Copy, Link2 } from 'lucide-react';
import { Button, Input, Badge, Textarea } from '@/components/ui';
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem } from '@/components/ui/dropdown-menu';
import { CompanyJobsKanban } from './CompanyJobsKanban';
import { JobDetailModal } from '@/components/pipeline';
import { ScheduleInterviewModal, AddActivityModal, ApplyWorkflowModal } from '@/components/job/modals';
import { useTrackJob, useDiscoverJobs, useTrackedJobIds, useJobTimeline, useJobNotes, useInterviews, useJobActivity, useUpdateCareerPageUrl } from '@/hooks';
import { useProfile } from '@/hooks/useProfile';
import { cn } from '@/lib/utils';
import { scoreJobMatch, MAX_MATCH_CRITERIA } from '@/lib/jobMatching';
import type { Job, JobTrackingStatus, TrackedJob, JobActivity, ActivityType, ApplicationState } from '@/types';
import type { TrackedJobRecord } from '@/hooks';

// 24 hours in milliseconds
const COOLDOWN_MS = 24 * 60 * 60 * 1000;

/** Check if the last scrape was within the cooldown period */
function isWithinCooldown(lastScrapeAt?: string): boolean {
  if (!lastScrapeAt) return false;
  const lastScrape = new Date(lastScrapeAt).getTime();
  const now = Date.now();
  return now - lastScrape < COOLDOWN_MS;
}

/** Format time since last scrape */
function formatTimeSinceScrape(lastScrapeAt: string): string {
  const lastScrape = new Date(lastScrapeAt).getTime();
  const now = Date.now();
  const hoursAgo = Math.floor((now - lastScrape) / (1000 * 60 * 60));

  if (hoursAgo < 1) return 'less than an hour ago';
  if (hoursAgo === 1) return '1 hour ago';
  if (hoursAgo < 24) return `${hoursAgo} hours ago`;
  return new Date(lastScrapeAt).toLocaleDateString();
}


interface JobsTabProps {
  companyId: string;
  companyName?: string;
  jobs?: Job[];
  isLoading?: boolean;
  onRefresh?: () => void;
  /** When jobs were last scraped (for 24-hour cooldown) */
  lastJobsScrapeAt?: string;
  /** Company's career page URL - discovery requires this */
  careersPageUrl?: string;
  /** Callback when career page URL is updated */
  onCareerPageUpdated?: () => void;
}

type JobViewMode = 'all' | 'saved';

export function JobsTab({ companyId, companyName, jobs = [], isLoading = false, onRefresh, lastJobsScrapeAt, careersPageUrl, onCareerPageUpdated }: JobsTabProps) {
  const [filter, setFilter] = useState('');
  const [viewMode, setViewMode] = useState<JobViewMode>('all');
  const [expandedJobId, setExpandedJobId] = useState<string | null>(null);
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);

  // Fetch user profile for job matching
  const { userContext } = useProfile();
  const profile = userContext?.profile;

  // Fetch tracked job IDs and tracking data from API
  const { trackedJobIds, trackingData, refetch: refetchTrackedJobs } = useTrackedJobIds(companyId);
  // Local state to optimistically update UI before API confirms
  const [optimisticSavedIds, setOptimisticSavedIds] = useState<Set<string>>(new Set());

  const { trackJob, untrackJob, updateStatus, isLoading: isSaving } = useTrackJob();
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);
  // Pass onRefresh to hook - it will be called when SSE receives job_scrape completion
  const { discoverJobs, isDiscovering, error: discoveryError } = useDiscoverJobs(onRefresh);

  // Career page URL state (for when it's missing)
  const [careerPageInput, setCareerPageInput] = useState('');
  const [copied, setCopied] = useState(false);
  const { updateCareerPageUrl, isLoading: isUpdatingCareerPage, error: careerPageError } = useUpdateCareerPageUrl();

  const handleSaveCareerPageUrl = async () => {
    if (!careerPageInput.trim()) return;
    const result = await updateCareerPageUrl(companyId, careerPageInput.trim());
    if (result) {
      setCareerPageInput('');
      onCareerPageUpdated?.();
    }
  };

  const handleCopyPrompt = () => {
    const prompt = `discover jobs for ${companyName}`;
    navigator.clipboard.writeText(prompt);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Combine tracked IDs from API with optimistic updates
  const savedJobIds = useMemo(() => {
    const combined = new Set(trackedJobIds);
    optimisticSavedIds.forEach((id) => combined.add(id));
    return combined;
  }, [trackedJobIds, optimisticSavedIds]);

  const handleSaveJob = useCallback(async (jobId: string) => {
    // Optimistic update
    setOptimisticSavedIds((prev) => new Set(prev).add(jobId));

    const result = await trackJob({ jobId });
    if (!result) {
      // Rollback on failure
      setOptimisticSavedIds((prev) => {
        const next = new Set(prev);
        next.delete(jobId);
        return next;
      });
    } else {
      // Refetch to sync with server
      refetchTrackedJobs();
    }
  }, [trackJob, refetchTrackedJobs]);

  const handleUntrackJob = useCallback(async (jobId: string) => {
    const success = await untrackJob(jobId);
    if (success) {
      // Remove from optimistic set and refetch
      setOptimisticSavedIds((prev) => {
        const next = new Set(prev);
        next.delete(jobId);
        return next;
      });
      refetchTrackedJobs();
    }
  }, [untrackJob, refetchTrackedJobs]);

  const handleDiscoverJobs = async () => {
    await discoverJobs(companyId);
    // SSE subscription will trigger onRefresh when jobs are ready
  };

  const handleUpdateStatus = useCallback(async (jobId: string, status: JobTrackingStatus) => {
    setIsUpdatingStatus(true);
    try {
      const result = await updateStatus({ jobId, status });
      if (result) {
        // Refetch tracking data to update kanban view
        refetchTrackedJobs();
      }
    } finally {
      setIsUpdatingStatus(false);
    }
  }, [updateStatus, refetchTrackedJobs]);

  // Compute match scores for all jobs
  const jobMatchScores = useMemo(() => {
    const scores = new Map<string, number>();
    for (const job of jobs) {
      scores.set(job.id, scoreJobMatch(job, profile));
    }
    return scores;
  }, [jobs, profile]);

  // Filter jobs by search term and view mode, then sort by match score
  const filteredJobs = useMemo(() => {
    let result = jobs;

    // Filter by view mode
    if (viewMode === 'saved') {
      result = result.filter((j) => savedJobIds.has(j.id));
    }

    // Filter by search term
    if (filter) {
      const lowerFilter = filter.toLowerCase();
      result = result.filter(
        (j) =>
          j.title.toLowerCase().includes(lowerFilter) ||
          j.department?.toLowerCase().includes(lowerFilter)
      );
    }

    // Sort: matched jobs first (by score desc), then by posted date
    result = [...result].sort((a, b) => {
      const scoreA = jobMatchScores.get(a.id) ?? 0;
      const scoreB = jobMatchScores.get(b.id) ?? 0;
      if (scoreA !== scoreB) return scoreB - scoreA;
      // Secondary sort by posted date (newest first)
      const dateA = a.posted_at ? new Date(a.posted_at).getTime() : 0;
      const dateB = b.posted_at ? new Date(b.posted_at).getTime() : 0;
      return dateB - dateA;
    });

    return result;
  }, [jobs, filter, viewMode, savedJobIds, jobMatchScores]);

  // Count of saved jobs for badge
  const savedJobCount = useMemo(() => {
    return jobs.filter((j) => savedJobIds.has(j.id)).length;
  }, [jobs, savedJobIds]);

  // Loading state
  if (isLoading) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 flex items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Check cooldown status
  const inCooldown = isWithinCooldown(lastJobsScrapeAt);

  // Empty state - differentiate between "no career page", "never searched" and "searched but empty"
  if (jobs.length === 0) {
    const hasSearchedBefore = !!lastJobsScrapeAt;

    // No career page URL configured - show setup UI
    if (!careersPageUrl) {
      return (
        <div className="rounded-lg border border-border bg-surface p-8">
          <div className="text-center mb-6">
            <Link2 className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
            <p className="text-foreground font-medium mb-2">Career page URL needed</p>
            <p className="text-muted-foreground text-sm">
              To discover jobs, we need the company's careers page URL.
            </p>
          </div>

          <div className="max-w-md mx-auto space-y-4">
            {/* Option 1: Enter URL manually */}
            <div className="space-y-2">
              <label className="text-xs font-medium text-muted-foreground">Enter career page URL</label>
              <div className="flex gap-2">
                <Input
                  placeholder="https://company.com/careers"
                  value={careerPageInput}
                  onChange={(e) => setCareerPageInput(e.target.value)}
                  className="flex-1"
                />
                <Button
                  onClick={handleSaveCareerPageUrl}
                  disabled={!careerPageInput.trim() || isUpdatingCareerPage}
                >
                  {isUpdatingCareerPage ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    'Save'
                  )}
                </Button>
              </div>
              {careerPageError && (
                <p className="text-red-500 text-xs">{careerPageError}</p>
              )}
            </div>

            {/* Divider */}
            <div className="flex items-center gap-3">
              <div className="flex-1 border-t border-border" />
              <span className="text-xs text-muted-foreground">or</span>
              <div className="flex-1 border-t border-border" />
            </div>

            {/* Option 2: Use Claude */}
            <div className="text-center">
              <p className="text-xs text-muted-foreground mb-2">
                Ask Claude to find and set it for you
              </p>
              <Button
                variant="outline"
                size="sm"
                onClick={handleCopyPrompt}
                className="gap-2"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5" />
                    Copied!
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    Copy: "discover jobs for {companyName}"
                  </>
                )}
              </Button>
            </div>

            {/* Coming soon banner */}
            <div className="mt-6 px-4 py-3 rounded-lg bg-accent/15 border border-accent/30">
              <p className="text-xs text-center text-accent font-medium">
                Coming soon: Auto-detect career pages with Google Search
              </p>
            </div>
          </div>
        </div>
      );
    }

    // Has career page but no jobs found
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <Briefcase className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
        {hasSearchedBefore ? (
          <>
            <p className="text-foreground font-medium mb-2">No jobs found</p>
            <p className="text-muted-foreground text-sm mb-4">
              This company doesn't appear to have any open positions right now.
            </p>
            {lastJobsScrapeAt && (
              <p className="text-xs text-muted-foreground mb-4">
                Last checked {formatTimeSinceScrape(lastJobsScrapeAt)}
              </p>
            )}
          </>
        ) : (
          <>
            <p className="text-foreground font-medium mb-2">No jobs found yet</p>
            <p className="text-muted-foreground text-sm mb-4">
              Click "Find Jobs" to discover open positions.
            </p>
          </>
        )}
        {discoveryError && (
          <p className="text-red-500 text-sm mb-4">{discoveryError}</p>
        )}
        <Button onClick={handleDiscoverJobs} disabled={isDiscovering || inCooldown}>
          {isDiscovering ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Discovering...
            </>
          ) : (
            <>
              <Search className="h-4 w-4 mr-2" />
              {hasSearchedBefore ? 'Scan for New' : 'Find Jobs'}
            </>
          )}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* View mode toggle and last scanned */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Button
            variant={viewMode === 'all' ? 'secondary' : 'ghost'}
            size="sm"
            onClick={() => setViewMode('all')}
          >
            All Jobs {jobs.length}
          </Button>
          <Button
            variant={viewMode === 'saved' ? 'secondary' : 'ghost'}
            size="sm"
            onClick={() => setViewMode('saved')}
          >
            My Jobs {savedJobCount}
          </Button>
        </div>
        {lastJobsScrapeAt && (
          <p className="text-xs text-muted-foreground flex items-center gap-1" title={new Date(lastJobsScrapeAt).toLocaleString()}>
            <Clock className="w-3 h-3" />
            Last scanned {formatTimeSinceScrape(lastJobsScrapeAt)}
            {inCooldown && <span className="ml-1">(24h cooldown)</span>}
          </p>
        )}
      </div>

      {/* Filter and actions */}
      <div className="flex gap-3">
        <Input
          placeholder="Filter jobs..."
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="bg-secondary border-border flex-1"
        />
        <Button
          variant="secondary"
          onClick={handleDiscoverJobs}
          disabled={isDiscovering || inCooldown}
          title={inCooldown ? 'Job discovery available after 24 hours' : 'Find new jobs'}
        >
          {isDiscovering ? (
            <>
              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              Discovering...
            </>
          ) : (
            <>
              <Search className="w-4 h-4 mr-2" />
              {lastJobsScrapeAt ? 'Scan for New' : 'Find Jobs'}
            </>
          )}
        </Button>
      </div>

      {/* Jobs content - Kanban for My Jobs, List for All Jobs */}
      {viewMode === 'saved' ? (
        <CompanyJobsKanban
          jobs={jobs}
          trackedJobIds={savedJobIds}
          trackingData={trackingData}
          onUpdateStatus={handleUpdateStatus}
          isUpdatingStatus={isUpdatingStatus}
          onSelectJob={setSelectedJob}
        />
      ) : filteredJobs.length > 0 ? (
        <div className="space-y-2">
          {filteredJobs.map((job) => (
            <ExpandableJobCard
              key={job.id}
              job={job}
              isExpanded={expandedJobId === job.id}
              onToggle={() => setExpandedJobId(expandedJobId === job.id ? null : job.id)}
              isSaved={savedJobIds.has(job.id)}
              isSaving={isSaving}
              onSave={() => handleSaveJob(job.id)}
              onUntrack={handleUntrackJob}
              trackingRecord={trackingData.get(job.id)}
              onRefreshTracking={refetchTrackedJobs}
              companyName={companyName}
              matchScore={jobMatchScores.get(job.id) ?? 0}
            />
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground py-4">No jobs match your filter.</p>
      )}

      {/* Job Detail Modal */}
      <JobDetailModal
        job={selectedJob}
        open={selectedJob !== null}
        onClose={() => setSelectedJob(null)}
        onDataChanged={refetchTrackedJobs}
      />
    </div>
  );
}

type JobCardTab = 'overview' | 'timeline' | 'notes';

interface ExpandableJobCardProps {
  job: Job;
  isExpanded: boolean;
  onToggle: () => void;
  isSaved: boolean;
  isSaving: boolean;
  onSave: () => void;
  onUntrack?: (jobId: string) => void;
  trackingRecord?: TrackedJobRecord;
  onRefreshTracking?: () => void;
  companyName?: string;
  matchScore?: number;
}

function ExpandableJobCard({ job, isExpanded, onToggle, isSaved, isSaving, onSave, onUntrack, trackingRecord, onRefreshTracking, companyName, matchScore = 0 }: ExpandableJobCardProps) {
  const [activeTab, setActiveTab] = useState<JobCardTab>('overview');
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  const [showActivityModal, setShowActivityModal] = useState(false);
  // Hooks for tracked jobs (only active when job is tracked)
  const { scheduleInterview, isLoading: isScheduling } = useInterviews(() => {
    setShowScheduleModal(false);
    onRefreshTracking?.();
  });
  const { addActivity, isLoading: isAddingActivity } = useJobActivity(job.id, () => {
    setShowActivityModal(false);
    onRefreshTracking?.();
  });

  const locationCity = job.location?.split(',')[0];
  const locationParts: string[] = [];
  if (locationCity) locationParts.push(locationCity);
  if (job.remote_policy === 'remote') locationParts.push('Remote');
  else if (job.remote_policy === 'hybrid') locationParts.push('Hybrid');
  const formattedLocation = locationParts.join(' · ') || 'Location not specified';

  const formatJobSalary = () => {
    const min = job.salary_min;
    const max = job.salary_max;
    if (!min && !max) return null;
    const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
    if (min && max) return `${format(min)}-${format(max)}`;
    if (min) return `${format(min)}+`;
    return `Up to ${format(max!)}`;
  };

  const salary = formatJobSalary();

  const formatPostedDate = () => {
    if (!job.posted_at) return null;
    const posted = new Date(job.posted_at);
    const now = new Date();
    const diffDays = Math.floor((now.getTime() - posted.getTime()) / (1000 * 60 * 60 * 24));
    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;
    return posted.toLocaleDateString();
  };

  const postedDate = formatPostedDate();

  // Get requirements from enrichment
  const requirements = job.enrichment?.requirements?.slice(0, 5) || [];

  // Get description from enrichment
  const description = job.enrichment?.description;

  // Get skills/tags from enrichment
  const skills = job.enrichment?.additional_data?.skills || [];

  return (
    <div className={`glass-card transition-all ${isExpanded ? 'border-primary/30' : 'hover:border-primary/30'}`}>
      {/* Collapsed header - always visible */}
      <div
        onClick={onToggle}
        className="flex items-center justify-between p-4 cursor-pointer group"
      >
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-secondary flex items-center justify-center">
            <Briefcase className="w-4 h-4 text-muted-foreground" />
          </div>
          <div>
            <p className="text-sm font-medium text-foreground group-hover:text-primary transition-colors">{job.title}</p>
            <p className="text-xs text-muted-foreground">
              {job.department && <span>{job.department}</span>}
              {job.department && ' · '}
              {formattedLocation}
              {postedDate && ` · Posted ${postedDate}`}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          {matchScore > 0 && (
            <Badge className="bg-violet-500/15 text-violet-600 border-violet-500/30 text-xs">
              <BarChart3 className="w-3 h-3 mr-1" />
              {matchScore}/{MAX_MATCH_CRITERIA}
            </Badge>
          )}
          {isSaved ? (
            <Badge className="bg-success/25 text-success border-success/30 text-xs">
              <Check className="w-3 h-3 mr-1" />
              Saved
            </Badge>
          ) : (
            <Button
              variant="secondary"
              size="sm"
              onClick={(e) => {
                e.stopPropagation();
                onSave();
              }}
              disabled={isSaving}
            >
              {isSaving ? <Loader2 className="h-3 w-3 animate-spin" /> : 'Save'}
            </Button>
          )}
          {isSaved && onUntrack && (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  className={cn(
                    'p-1.5 rounded-md text-muted-foreground hover:text-foreground hover:bg-elevated transition-all cursor-pointer'
                  )}
                  onClick={(e) => {
                    e.stopPropagation();
                  }}
                >
                  <MoreHorizontal className="h-4 w-4" />
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-36">
                <DropdownMenuItem
                  className="text-hot focus:text-hot cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    onUntrack(job.id);
                  }}
                >
                  <UserMinus className="h-4 w-4 mr-2" />
                  Untrack
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
          <ChevronRight
            className={`w-4 h-4 text-muted-foreground transition-transform ${
              isExpanded ? 'rotate-90' : ''
            }`}
          />
        </div>
      </div>

      {/* Expanded content */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="border-t border-border/50">
              {/* Tabs - only show for tracked jobs */}
              {isSaved && (
                <div className="flex items-center gap-1 px-4 pt-3 border-b border-border/30">
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('overview'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'overview'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <Briefcase className="w-3 h-3 inline mr-1.5" />
                    Overview
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('timeline'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'timeline'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <History className="w-3 h-3 inline mr-1.5" />
                    Timeline
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('notes'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'notes'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <FileText className="w-3 h-3 inline mr-1.5" />
                    Notes
                  </button>
                </div>
              )}

              {/* Tab content */}
              <div className="p-5 space-y-4">
                {/* Overview tab (or default for untracked) */}
                {(activeTab === 'overview' || !isSaved) && (
                  <JobOverviewContent
                    job={job}
                    salary={salary}
                    locationCity={locationCity}
                    description={description}
                    requirements={requirements}
                    skills={skills}
                    isSaved={isSaved}
                    onScheduleInterview={() => setShowScheduleModal(true)}
                    trackingRecord={trackingRecord}
                    companyName={companyName}
                    matchScore={matchScore}
                  />
                )}

                {/* Timeline tab */}
                {activeTab === 'timeline' && isSaved && (
                  <JobTimelineContent jobId={job.id} onAddActivity={() => setShowActivityModal(true)} />
                )}

                {/* Notes tab */}
                {activeTab === 'notes' && isSaved && (
                  <JobNotesContent
                    jobId={job.id}
                    initialNotes={trackingRecord?.notes || ''}
                    onSaved={onRefreshTracking}
                  />
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Modals (only for tracked jobs) */}
      {isSaved && (
        <>
          <ScheduleInterviewModal
            open={showScheduleModal}
            onClose={() => setShowScheduleModal(false)}
            onSubmit={async (data) => {
              await scheduleInterview({
                company_id: job.company_id,
                job_id: job.id,
                ...data,
              });
            }}
            isLoading={isScheduling}
          />
          <AddActivityModal
            open={showActivityModal}
            onClose={() => setShowActivityModal(false)}
            onSubmit={async (data) => {
              await addActivity(data);
            }}
            isLoading={isAddingActivity}
          />
        </>
      )}
    </div>
  );
}

// =============================================================================
// Job Overview Content (extracted from original expanded content)
// =============================================================================

interface JobOverviewContentProps {
  job: Job;
  salary: string | null;
  locationCity: string | undefined;
  description: string | undefined;
  requirements: string[];
  skills: string[];
  isSaved?: boolean;
  onScheduleInterview?: () => void;
  trackingRecord?: TrackedJobRecord;
  companyName?: string;
  matchScore?: number;
}

function JobOverviewContent({ job, salary, locationCity, description, requirements, skills, isSaved, onScheduleInterview, trackingRecord, companyName, matchScore = 0 }: JobOverviewContentProps) {
  const [showApplyModal, setShowApplyModal] = useState(false);

  // Application state from tracking record
  const applicationState = trackingRecord?.application_state as ApplicationState | undefined;
  const hasDraft = applicationState === 'draft';
  const applicationError = trackingRecord?.application_error;

  return (
    <>
      {/* Quick stats row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="flex items-center gap-2.5 p-2.5 rounded-lg bg-secondary/50">
          <Briefcase className="w-3.5 h-3.5 text-primary" />
          <div>
            <p className="text-xs font-medium text-foreground capitalize">
              {job.employment_type?.replace('_', ' ') || 'Full-time'}
            </p>
            <p className="text-[10px] text-muted-foreground">Type</p>
          </div>
        </div>
        <div className="flex items-center gap-2.5 p-2.5 rounded-lg bg-secondary/50">
          <DollarSign className="w-3.5 h-3.5 text-emerald-600" />
          <div>
            <p className="text-xs font-medium text-foreground">{salary || '—'}</p>
            <p className="text-[10px] text-muted-foreground">Salary</p>
          </div>
        </div>
        <div className="flex items-center gap-2.5 p-2.5 rounded-lg bg-secondary/50">
          <MapPin className="w-3.5 h-3.5 text-amber-600" />
          <div>
            <p className="text-xs font-medium text-foreground">
              {locationCity || job.location || '—'}
              {job.remote_policy && ` · ${job.remote_policy.charAt(0).toUpperCase() + job.remote_policy.slice(1)}`}
            </p>
            <p className="text-[10px] text-muted-foreground">Location</p>
          </div>
        </div>
        <div className={cn(
          "flex items-center gap-2.5 p-2.5 rounded-lg",
          matchScore > 0 ? "bg-violet-500/10" : "bg-secondary/50"
        )}>
          <BarChart3 className={cn("w-3.5 h-3.5", matchScore > 0 ? "text-violet-600" : "text-muted-foreground")} />
          <div>
            <p className={cn("text-xs font-medium", matchScore > 0 ? "text-violet-600" : "text-foreground")}>
              {matchScore > 0 ? `${matchScore}/${MAX_MATCH_CRITERIA}` : '—'}
            </p>
            <p className="text-[10px] text-muted-foreground">Match</p>
          </div>
        </div>
      </div>

      {/* Description */}
      {description && (
        <div>
          <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-2">About this Role</h4>
          <p className="text-sm text-secondary-foreground leading-relaxed">{description}</p>
        </div>
      )}

      {/* Requirements */}
      {requirements.length > 0 && (
        <div>
          <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-2">Requirements</h4>
          <ul className="space-y-1.5">
            {requirements.map((req, idx) => (
              <li key={idx} className="text-sm text-secondary-foreground flex items-start gap-2">
                <ChevronRight className="w-3.5 h-3.5 text-primary mt-0.5 shrink-0" />
                {req}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Tags */}
      {skills.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {skills.slice(0, 6).map((skill, idx) => (
            <Badge key={idx} variant="secondary" className="text-[10px]">
              {skill}
            </Badge>
          ))}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 pt-1">
        <Button
          size="sm"
          className="h-8 text-xs"
          onClick={(e) => {
            e.stopPropagation();
            setShowApplyModal(true);
          }}
        >
          {hasDraft ? (
            <>
              <Send className="w-3.5 h-3.5 mr-1.5" />
              Submit Application
            </>
          ) : (
            <>
              <Bot className="w-3.5 h-3.5 mr-1.5" />
              Apply with AI
            </>
          )}
        </Button>
        {isSaved && onScheduleInterview && (
          <Button
            size="sm"
            variant="secondary"
            className="h-8 text-xs"
            onClick={(e) => {
              e.stopPropagation();
              onScheduleInterview();
            }}
          >
            <Calendar className="w-3.5 h-3.5 mr-1.5" />
            Schedule Interview
          </Button>
        )}
        {job.application_url && (
          <a
            href={job.application_url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}
          >
            <Button size="sm" variant="ghost" className="h-8 text-xs text-muted-foreground">
              <ExternalLink className="w-3.5 h-3.5 mr-1.5" />
              View Posting
            </Button>
          </a>
        )}
      </div>

      {/* Apply Workflow Modal */}
      <ApplyWorkflowModal
        open={showApplyModal}
        onClose={() => setShowApplyModal(false)}
        jobTitle={job.title}
        companyName={companyName ?? 'Unknown Company'}
        applicationUrl={job.application_url}
        applicationState={applicationState}
        hasError={!!applicationError}
        errorMessage={applicationError ?? undefined}
      />
    </>
  );
}

// =============================================================================
// Job Timeline Content (compact inline timeline)
// =============================================================================

const ACTIVITY_CONFIG: Record<
  ActivityType,
  { icon: typeof Circle; color: string; bgColor: string }
> = {
  tracked: {
    icon: PlusCircle,
    color: 'text-blue-600',
    bgColor: 'bg-blue-500/20',
  },
  status_change: {
    icon: ArrowRight,
    color: 'text-purple-600',
    bgColor: 'bg-purple-500/20',
  },
  interview_scheduled: {
    icon: Calendar,
    color: 'text-accent',
    bgColor: 'bg-accent/20',
  },
  interview_completed: {
    icon: CheckCircle2,
    color: 'text-green-600',
    bgColor: 'bg-green-500/20',
  },
  offer_received: {
    icon: Award,
    color: 'text-amber-600',
    bgColor: 'bg-amber-500/20',
  },
  offer_accepted: {
    icon: CheckCircle2,
    color: 'text-green-600',
    bgColor: 'bg-green-500/20',
  },
  offer_declined: {
    icon: XCircle,
    color: 'text-red-600',
    bgColor: 'bg-red-500/20',
  },
  note_added: {
    icon: MessageSquare,
    color: 'text-gray-600',
    bgColor: 'bg-gray-500/20',
  },
  custom: {
    icon: Circle,
    color: 'text-gray-600',
    bgColor: 'bg-gray-500/20',
  },
};

function formatActivityDate(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  // Future dates
  if (diffDays < 0) {
    const futureDays = Math.abs(diffDays);
    if (futureDays === 0) return 'Today';
    if (futureDays === 1) return 'Tomorrow';
    if (futureDays < 7) return `In ${futureDays} days`;
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  }

  // Past dates
  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function formatActivityTime(dateStr: string): string {
  return new Date(dateStr).toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  });
}

function JobTimelineContent({ jobId, onAddActivity }: { jobId: string; onAddActivity?: () => void }) {
  const { activities, isLoading, error } = useJobTimeline(jobId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-6 text-sm text-muted-foreground">
        Failed to load timeline
      </div>
    );
  }

  if (activities.length === 0) {
    return (
      <div className="text-center py-8">
        <History className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
        <p className="text-sm text-muted-foreground">No activity yet</p>
        <p className="text-xs text-muted-foreground mt-1">
          Activity will appear here as you progress through your application.
        </p>
        {onAddActivity && (
          <Button size="sm" variant="secondary" className="mt-3" onClick={onAddActivity}>
            <Plus className="h-3.5 w-3.5 mr-1.5" />
            Log Activity
          </Button>
        )}
      </div>
    );
  }

  // Group activities by date
  const groupedActivities = activities.reduce<Record<string, JobActivity[]>>(
    (groups, activity) => {
      const date = formatActivityDate(activity.occurred_at);
      if (!groups[date]) {
        groups[date] = [];
      }
      groups[date].push(activity);
      return groups;
    },
    {}
  );

  return (
    <div className="space-y-4">
      {/* Header with Add Activity button */}
      {onAddActivity && (
        <div className="flex items-center justify-between">
          <h4 className="text-xs font-medium text-muted-foreground">Timeline</h4>
          <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={onAddActivity}>
            <Plus className="h-3 w-3 mr-1" />
            Log Activity
          </Button>
        </div>
      )}

      <div className="space-y-4 max-h-64 overflow-y-auto">
        {Object.entries(groupedActivities).map(([date, dayActivities]) => (
        <div key={date}>
          <h4 className="text-xs font-medium text-muted-foreground mb-2">{date}</h4>
          <div className="space-y-2">
            {dayActivities.map((activity) => {
              const config = ACTIVITY_CONFIG[activity.activity_type] || ACTIVITY_CONFIG.custom;
              const Icon = config.icon;

              return (
                <div
                  key={activity.id}
                  className="flex gap-2 p-2.5 bg-secondary/30 rounded-lg"
                >
                  <div
                    className={cn(
                      'flex-shrink-0 w-6 h-6 rounded-full flex items-center justify-center',
                      config.bgColor
                    )}
                  >
                    <Icon className={cn('h-3 w-3', config.color)} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-medium text-foreground truncate">
                        {activity.title}
                      </p>
                      <span className="text-[10px] text-muted-foreground flex-shrink-0">
                        {formatActivityTime(activity.occurred_at)}
                      </span>
                    </div>
                    {activity.notes && (
                      <p className="text-xs text-muted-foreground mt-0.5 line-clamp-2">{activity.notes}</p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
      </div>
    </div>
  );
}

// =============================================================================
// Job Notes Content (compact inline notes editor)
// =============================================================================

interface JobNotesContentProps {
  jobId: string;
  initialNotes: string;
  onSaved?: () => void;
}

function JobNotesContent({ jobId, initialNotes, onSaved }: JobNotesContentProps) {
  const [notes, setNotes] = useState(initialNotes);
  const [hasChanges, setHasChanges] = useState(false);
  const { updateNotes, isLoading: isSaving } = useJobNotes(jobId, () => {
    setHasChanges(false);
    onSaved?.();
  });

  const handleChange = (value: string) => {
    setNotes(value);
    setHasChanges(value !== initialNotes);
  };

  const handleSave = async () => {
    await updateNotes(notes);
  };

  const handleCancel = () => {
    setNotes(initialNotes);
    setHasChanges(false);
  };

  return (
    <div className="space-y-3" onClick={(e) => e.stopPropagation()}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FileText className="h-3.5 w-3.5 text-muted-foreground" />
          <h4 className="text-xs font-medium text-foreground">Your Notes</h4>
        </div>
        {hasChanges && (
          <span className="text-[10px] text-muted-foreground">Unsaved changes</span>
        )}
      </div>

      <Textarea
        value={notes}
        onChange={(e) => handleChange(e.target.value)}
        placeholder="Add notes about this job application...

• Key points from the job description
• Questions to ask in interviews
• Why you're interested in this role"
        rows={6}
        className="text-sm resize-none"
        onClick={(e) => e.stopPropagation()}
      />

      {hasChanges && (
        <div className="flex items-center justify-end gap-2">
          <Button variant="ghost" size="sm" onClick={handleCancel} disabled={isSaving} className="h-7 text-xs">
            Cancel
          </Button>
          <Button size="sm" onClick={handleSave} disabled={isSaving} className="h-7 text-xs">
            {isSaving ? (
              <>
                <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                Saving...
              </>
            ) : (
              'Save Notes'
            )}
          </Button>
        </div>
      )}

      {!notes && !hasChanges && (
        <p className="text-xs text-muted-foreground text-center py-2">
          Click above to add notes.
        </p>
      )}
    </div>
  );
}
