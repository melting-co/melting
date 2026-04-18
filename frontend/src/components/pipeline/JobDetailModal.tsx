/**
 * Job detail modal - shows full job details in a centered dialog
 * Used in Pipeline page when clicking on a job card
 */

import { useState, useEffect } from 'react';
import { Building2, MapPin, DollarSign, Clock, Briefcase, ChevronRight, ExternalLink, Send, Flame, Thermometer, Snowflake, X, Bot, Eye, FileText, Download, Loader2, CalendarPlus, CalendarX } from 'lucide-react';
import { Button, Badge, Dialog, Textarea } from '@/components/ui';
import { ApplyWorkflowModal, ScheduleInterviewModal } from '@/components/job/modals';
import { ApplicationSnapshotModal } from './ApplicationSnapshotModal';
import { COLUMN_COLORS, COLUMN_LABELS } from './KanbanComponents';
import { useJobDocuments, useJobNotes, useInterviews } from '@/hooks';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedJob, JobTrackingStatus, Interview } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface JobDetailModalProps {
  job: TrackedJob | null;
  open: boolean;
  onClose: () => void;
  onDataChanged?: () => void;
}

// =============================================================================
// Helpers
// =============================================================================

type Priority = 'hot' | 'warm' | 'cold';

function getPriorityFromStatus(status: JobTrackingStatus): Priority {
  switch (status) {
    case 'offer':
    case 'interviewing':
      return 'hot';
    case 'applied':
      return 'warm';
    default:
      return 'cold';
  }
}

function PriorityIcon({ priority }: { priority: Priority }) {
  if (priority === 'hot') return <Flame className="w-3.5 h-3.5 text-hot" />;
  if (priority === 'warm') return <Thermometer className="w-3.5 h-3.5 text-warning" />;
  return <Snowflake className="w-3.5 h-3.5 text-primary" />;
}

function formatSalary(min?: number | null, max?: number | null): string {
  if (!min && !max) return '—';
  const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
  if (min && max) return `${format(min)}–${format(max)}`;
  if (min) return `${format(min)}+`;
  return `Up to ${format(max!)}`;
}

function getDaysInStage(job: TrackedJob): number {
  const statusDate = job.tracking?.applied_at ?? job.tracking?.created_at;
  if (!statusDate) return 0;
  const ms = Date.now() - new Date(statusDate).getTime();
  return Math.floor(ms / (1000 * 60 * 60 * 24));
}

function getNextAction(job: TrackedJob, nextInterview?: { date: string; type: string } | null): { action: string; date: string } | null {
  const status = job.tracking?.status;

  if (status === 'saved') {
    return { action: 'Submit application', date: 'ASAP' };
  }
  if (status === 'applied') {
    return { action: 'Follow up if no response', date: 'In 1 week' };
  }
  if (status === 'interviewing' && nextInterview) {
    return {
      action: `${nextInterview.type} scheduled`,
      date: new Date(nextInterview.date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
    };
  }
  if (status === 'offer') {
    return { action: 'Review and respond to offer', date: 'ASAP' };
  }

  return null;
}

// =============================================================================
// Component
// =============================================================================

export function JobDetailModal({ job, open, onClose, onDataChanged }: JobDetailModalProps) {
  const [showApplyModal, setShowApplyModal] = useState(false);
  const [showSnapshotModal, setShowSnapshotModal] = useState(false);
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  const { toast } = useToast();
  const { resume: tailoredResume, coverLetter: coverLetterDoc, isLoading: docsLoading, fetch: fetchDocs } = useJobDocuments(job?.id);

  // Notes state
  const [editingNotes, setEditingNotes] = useState(job?.tracking?.notes ?? '');
  const [notesHasChanges, setNotesHasChanges] = useState(false);
  const { updateNotes, isLoading: isSavingNotes } = useJobNotes(job?.id ?? '', () => {
    setNotesHasChanges(false);
    onDataChanged?.();
  });

  // Interview scheduling & cancellation
  const [interviewRefetchKey, setInterviewRefetchKey] = useState(0);
  const { scheduleInterview, cancelAllInterviews, isLoading: isScheduling } = useInterviews(() => {
    setShowScheduleModal(false);
    setInterviewRefetchKey((k) => k + 1);
    onDataChanged?.();
  });
  const [isCancellingInterview, setIsCancellingInterview] = useState(false);

  // Fetch interviews for this job to populate next_interview
  const authenticatedFetch = useAuthenticatedFetch();
  const [nextInterview, setNextInterview] = useState<{ date: string; type: string } | null>(null);
  useEffect(() => {
    if (!open || !job?.id) {
      setNextInterview(null);
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const response = await authenticatedFetch<{ status: string; data: { interviews: Interview[] } }>(
          API_ENDPOINTS.TRACKING_JOBS.GET(job.id)
        );
        if (cancelled) return;
        const interviews = response.data?.interviews ?? [];
        const scheduled = interviews
          .filter((i) => i.status === 'scheduled' || i.status === 'rescheduled')
          .sort((a, b) => new Date(a.scheduled_at).getTime() - new Date(b.scheduled_at).getTime());
        if (scheduled.length > 0) {
          setNextInterview({ date: scheduled[0]!.scheduled_at, type: scheduled[0]!.interview_type });
        } else {
          setNextInterview(null);
        }
      } catch {
        if (!cancelled) setNextInterview(null);
      }
    })();
    return () => { cancelled = true; };
  }, [open, job?.id, authenticatedFetch, interviewRefetchKey]);

  // Reset notes state when switching jobs
  useEffect(() => {
    setEditingNotes(job?.tracking?.notes ?? '');
    setNotesHasChanges(false);
  }, [job?.id]);

  // Only fetch documents for jobs that have been applied to (avoids 404s for saved jobs)
  const hasApplied = job?.tracking?.status && !['saved'].includes(job.tracking.status);
  useEffect(() => {
    if (open && job?.id && hasApplied) {
      fetchDocs();
    }
  }, [open, job?.id, hasApplied, fetchDocs]);

  if (!job) return null;

  const status = job.tracking?.status ?? 'saved';
  const priority = getPriorityFromStatus(status);
  const salary = formatSalary(job.salary_min, job.salary_max);
  const daysInStage = getDaysInStage(job);
  const nextAction = getNextAction(job, nextInterview);
  const dateAdded = job.tracking?.created_at
    ? new Date(job.tracking.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
    : null;

  // Get enrichment data
  const description = job.enrichment?.description;
  const requirements = job.enrichment?.requirements?.slice(0, 5) ?? [];
  const skills = job.enrichment?.additional_data?.skills ?? [];

  // Location formatting
  const location = job.location ?? '—';
  const locationType = job.remote_policy
    ? job.remote_policy.charAt(0).toUpperCase() + job.remote_policy.slice(1)
    : null;
  const locationDisplay = locationType ? `${location} · ${locationType}` : location;

  // Application state
  const applicationState = job.tracking?.application_state;
  const hasDraft = applicationState === 'draft';
  const applicationError = job.tracking?.application_error;

  return (
    <Dialog open={open} onClose={onClose} className="sm:max-w-2xl">
      <div className="p-6 space-y-5">
        {/* Close button */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 p-1 rounded-md hover:bg-secondary transition-colors cursor-pointer"
        >
          <X className="h-5 w-5 text-muted-foreground hover:text-foreground transition-colors" />
        </button>
          {/* Header */}
          <div>
            <div className="flex items-center gap-2 mb-2">
              <Badge className={COLUMN_COLORS[status]}>{COLUMN_LABELS[status]}</Badge>
              <PriorityIcon priority={priority} />
            </div>
            <h2 className="text-xl font-bold text-foreground">{job.title}</h2>
            <p className="text-sm text-muted-foreground mt-0.5 flex items-center gap-1">
              <Building2 className="w-3.5 h-3.5" /> {job.company?.name ?? 'Unknown Company'}
            </p>
          </div>

          {/* Quick stats */}
          <div className="grid grid-cols-3 gap-3">
            {[
              { icon: DollarSign, label: 'Salary', value: salary, color: 'text-emerald-600' },
              { icon: MapPin, label: 'Location', value: locationDisplay, color: 'text-amber-600' },
              { icon: Briefcase, label: 'Type', value: job.employment_type?.replace('_', ' ') ?? 'Full-time', color: 'text-primary' },
            ].map((s, i) => (
              <div key={i} className="flex items-center gap-2.5 p-2.5 rounded-lg bg-secondary/50">
                <s.icon className={`w-4 h-4 ${s.color}`} />
                <div>
                  <p className="text-sm font-medium text-foreground capitalize">{s.value}</p>
                  <p className="text-[10px] text-muted-foreground">{s.label}</p>
                </div>
              </div>
            ))}
          </div>

          {/* Description */}
          {description && (
            <div>
              <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-3">About this Role</h4>
              <div className="text-sm text-secondary-foreground leading-relaxed space-y-3 max-h-48 overflow-y-auto pr-2">
                {description.split(/\n\n|\n/).filter(Boolean).map((paragraph, i) => (
                  <p key={i}>{paragraph.trim()}</p>
                ))}
              </div>
            </div>
          )}

          {/* Requirements */}
          {requirements.length > 0 && (
            <div>
              <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-2">Requirements</h4>
              <ul className="space-y-1.5">
                {requirements.map((r, i) => (
                  <li key={i} className="text-sm text-secondary-foreground flex items-start gap-2">
                    <ChevronRight className="w-3.5 h-3.5 text-primary mt-0.5 shrink-0" />
                    {r}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Next action */}
          {nextAction && (
            <div className="rounded-lg border border-primary/30 bg-primary/10 p-3">
              <p className="text-[10px] text-muted-foreground uppercase tracking-wider mb-1">Next Action</p>
              <p className="text-sm text-primary font-medium">{nextAction.action}</p>
              <p className="text-xs text-muted-foreground mt-0.5">Due {nextAction.date}</p>
            </div>
          )}

          {/* No interview scheduled notice */}
          {status === 'interviewing' && !nextInterview && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-foreground">No interview scheduled</p>
                <p className="text-xs text-muted-foreground mt-0.5">This job is in the interviewing stage but has no upcoming interview.</p>
              </div>
              <Button
                size="sm"
                variant="outline"
                className="h-7 text-xs shrink-0 ml-3"
                onClick={() => setShowScheduleModal(true)}
              >
                <CalendarPlus className="w-3 h-3 mr-1" /> Schedule
              </Button>
            </div>
          )}

          {/* Notes */}
          <div>
            <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-2">Notes</h4>
            <Textarea
              value={editingNotes}
              onChange={(e) => {
                setEditingNotes(e.target.value);
                setNotesHasChanges(e.target.value !== (job.tracking?.notes ?? ''));
              }}
              placeholder="Add notes about this application..."
              rows={3}
              className="text-sm resize-none"
            />
            {notesHasChanges && (
              <div className="flex items-center justify-end gap-2 mt-2">
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-7 text-xs"
                  onClick={() => { setEditingNotes(job.tracking?.notes ?? ''); setNotesHasChanges(false); }}
                  disabled={isSavingNotes}
                >
                  Cancel
                </Button>
                <Button
                  size="sm"
                  className="h-7 text-xs"
                  onClick={() => updateNotes(editingNotes)}
                  disabled={isSavingNotes}
                >
                  {isSavingNotes ? (
                    <><Loader2 className="h-3 w-3 mr-1 animate-spin" /> Saving...</>
                  ) : (
                    'Save Notes'
                  )}
                </Button>
              </div>
            )}
          </div>

          {/* Tags */}
          {skills.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {skills.slice(0, 8).map((tag) => (
                <Badge key={tag} variant="secondary" className="text-[10px]">{tag}</Badge>
              ))}
            </div>
          )}

          {/* Documents */}
          {docsLoading ? (
            <div>
              <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-3">Documents</h4>
              <div className="flex items-center justify-center py-4">
                <Loader2 className="w-4 h-4 animate-spin text-muted-foreground" />
              </div>
            </div>
          ) : (tailoredResume || coverLetterDoc) && (
            <div>
              <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-3">Documents</h4>
              <div className="space-y-2">
                {tailoredResume && (
                  <a href={tailoredResume.url} download={tailoredResume.filename} className="flex items-center gap-3 p-3 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors">
                    <FileText className="w-4 h-4 text-primary shrink-0" />
                    <span className="text-sm text-foreground flex-1 truncate">{tailoredResume.filename}</span>
                    <Download className="w-3.5 h-3.5 text-muted-foreground" />
                  </a>
                )}
                {coverLetterDoc && (
                  <a href={coverLetterDoc.url} download={coverLetterDoc.filename} className="flex items-center gap-3 p-3 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors">
                    <FileText className="w-4 h-4 text-primary shrink-0" />
                    <span className="text-sm text-foreground flex-1 truncate">{coverLetterDoc.filename}</span>
                    <Download className="w-3.5 h-3.5 text-muted-foreground" />
                  </a>
                )}
              </div>
            </div>
          )}

          {/* Actions */}
          <div className="flex items-center gap-2 pt-1">
            {status === 'saved' && (
              <Button
                size="sm"
                className="h-8 text-xs"
                onClick={() => setShowApplyModal(true)}
              >
                {hasDraft ? (
                  <>
                    <Send className="w-3.5 h-3.5 mr-1.5" /> Submit Application
                  </>
                ) : (
                  <>
                    <Bot className="w-3.5 h-3.5 mr-1.5" /> Apply with AI
                  </>
                )}
              </Button>
            )}
            {(status === 'applied' || status === 'interviewing') && (
              <Button
                size="sm"
                variant="outline"
                className="h-8 text-xs"
                onClick={() => setShowScheduleModal(true)}
              >
                <CalendarPlus className="w-3.5 h-3.5 mr-1.5" /> Schedule Interview
              </Button>
            )}
            {status === 'interviewing' && nextInterview && (
              <Button
                size="sm"
                variant="outline"
                className="h-8 text-xs text-destructive hover:text-destructive"
                disabled={isCancellingInterview}
                onClick={async () => {
                  setIsCancellingInterview(true);
                  const success = await cancelAllInterviews(job.id);
                  setIsCancellingInterview(false);
                  if (success) {
                    toast({ title: 'Interview cancelled', description: 'All scheduled interviews for this job have been cleared.', variant: 'success' });
                    onClose();
                  }
                }}
              >
                {isCancellingInterview ? (
                  <><Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> Cancelling...</>
                ) : (
                  <><CalendarX className="w-3.5 h-3.5 mr-1.5" /> Cancel Interview</>
                )}
              </Button>
            )}
            {(applicationState === 'submitted' || applicationState === 'draft') && status !== 'saved' && (
              <Button
                size="sm"
                variant="outline"
                className="h-8 text-xs"
                onClick={() => setShowSnapshotModal(true)}
              >
                <Eye className="w-3.5 h-3.5 mr-1.5" /> View Application
              </Button>
            )}
            {job.application_url && (
              <a href={job.application_url} target="_blank" rel="noopener noreferrer">
                <Button size="sm" variant="ghost" className="h-8 text-xs text-muted-foreground">
                  <ExternalLink className="w-3.5 h-3.5 mr-1.5" /> View Posting
                </Button>
              </a>
            )}
          </div>

          <ApplyWorkflowModal
            open={showApplyModal}
            onClose={() => setShowApplyModal(false)}
            jobTitle={job.title}
            companyName={job.company?.name ?? 'Unknown Company'}
            applicationUrl={job.application_url}
            applicationState={applicationState}
            hasError={!!applicationError}
            errorMessage={applicationError ?? undefined}
          />

          <ApplicationSnapshotModal
            jobId={job.id}
            open={showSnapshotModal}
            onClose={() => setShowSnapshotModal(false)}
          />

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

          {/* Meta */}
          <div className="flex items-center gap-4 text-[11px] text-muted-foreground pt-2 border-t border-border">
            <span className="flex items-center gap-1">
              <Clock className="w-3 h-3" /> {daysInStage}d in {COLUMN_LABELS[status]}
            </span>
            {dateAdded && <span>Added {dateAdded}</span>}
          </div>
      </div>
    </Dialog>
  );
}
