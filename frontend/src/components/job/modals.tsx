import { useState } from 'react';
import { Loader2, Bot, Puzzle, FileCheck, Send, ExternalLink, CheckCircle2 } from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  DialogFooter,
  Button,
  Input,
  Textarea,
} from '@/components/ui';
import type { Interview, InterviewType, InterviewOutcome, ApplicationState } from '@/types';

// =============================================================================
// Schedule Interview Modal
// =============================================================================

interface ScheduleInterviewModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (data: {
    scheduled_at: string;
    interview_type: InterviewType;
    interviewer_name?: string;
    notes?: string;
  }) => Promise<void>;
  isLoading: boolean;
}

const INTERVIEW_TYPES: { value: InterviewType; label: string }[] = [
  { value: 'phone_screen', label: 'Phone Screen' },
  { value: 'technical', label: 'Technical' },
  { value: 'behavioral', label: 'Behavioral' },
  { value: 'onsite', label: 'Onsite' },
  { value: 'final', label: 'Final Round' },
  { value: 'other', label: 'Other' },
];

export function ScheduleInterviewModal({
  open,
  onClose,
  onSubmit,
  isLoading,
}: ScheduleInterviewModalProps) {
  const [interviewType, setInterviewType] = useState<InterviewType>('phone_screen');
  const [date, setDate] = useState('');
  const [time, setTime] = useState('');
  const [interviewerName, setInterviewerName] = useState('');
  const [notes, setNotes] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!date || !time) return;

    const scheduled_at = new Date(`${date}T${time}`).toISOString();
    await onSubmit({
      scheduled_at,
      interview_type: interviewType,
      interviewer_name: interviewerName || undefined,
      notes: notes || undefined,
    });
  };

  const handleClose = () => {
    setInterviewType('phone_screen');
    setDate('');
    setTime('');
    setInterviewerName('');
    setNotes('');
    onClose();
  };

  return (
    <Dialog open={open} onClose={handleClose}>
      <form onSubmit={handleSubmit}>
        <DialogHeader onClose={handleClose}>
          <DialogTitle>Schedule Interview</DialogTitle>
        </DialogHeader>
        <DialogContent>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Interview Type
              </label>
              <div className="grid grid-cols-3 gap-2">
                {INTERVIEW_TYPES.map((type) => (
                  <button
                    key={type.value}
                    type="button"
                    onClick={() => setInterviewType(type.value)}
                    className={`px-3 py-2 text-sm rounded-lg border transition-colors ${
                      interviewType === type.value
                        ? 'bg-accent text-white border-accent'
                        : 'bg-surface border-border text-muted-foreground hover:border-accent/50'
                    }`}
                  >
                    {type.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-foreground mb-1.5">
                  Date <span className="text-error">*</span>
                </label>
                <Input
                  type="date"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-foreground mb-1.5">
                  Time <span className="text-error">*</span>
                </label>
                <Input
                  type="time"
                  value={time}
                  onChange={(e) => setTime(e.target.value)}
                  required
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Interviewer Name
              </label>
              <Input
                type="text"
                value={interviewerName}
                onChange={(e) => setInterviewerName(e.target.value)}
                placeholder="e.g., Sarah Chen"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Notes
              </label>
              <Textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Preparation notes, topics to review..."
                rows={3}
              />
            </div>
          </div>
        </DialogContent>
        <DialogFooter>
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={isLoading || !date || !time}>
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                Scheduling...
              </>
            ) : (
              'Schedule Interview'
            )}
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}

// =============================================================================
// Complete Interview Modal
// =============================================================================

interface CompleteInterviewModalProps {
  open: boolean;
  onClose: () => void;
  interview: Interview | null;
  onSubmit: (data: { outcome: InterviewOutcome; notes?: string }) => Promise<void>;
  isLoading: boolean;
}

const OUTCOMES: { value: InterviewOutcome; label: string; description: string }[] = [
  { value: 'positive', label: 'Positive', description: 'Went well, likely advancing' },
  { value: 'neutral', label: 'Neutral', description: 'Uncertain, waiting to hear back' },
  { value: 'negative', label: 'Negative', description: "Didn't go well" },
];

export function CompleteInterviewModal({
  open,
  onClose,
  interview,
  onSubmit,
  isLoading,
}: CompleteInterviewModalProps) {
  const [outcome, setOutcome] = useState<InterviewOutcome>('positive');
  const [notes, setNotes] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSubmit({
      outcome,
      notes: notes || undefined,
    });
  };

  const handleClose = () => {
    setOutcome('positive');
    setNotes('');
    onClose();
  };

  if (!interview) return null;

  return (
    <Dialog open={open} onClose={handleClose}>
      <form onSubmit={handleSubmit}>
        <DialogHeader onClose={handleClose}>
          <DialogTitle>Complete Interview</DialogTitle>
        </DialogHeader>
        <DialogContent>
          <div className="space-y-4">
            <div className="p-3 bg-surface rounded-lg border border-border">
              <p className="text-sm font-medium text-foreground">
                {interview.interview_type.replace('_', ' ')}
              </p>
              <p className="text-sm text-muted-foreground">
                {new Date(interview.scheduled_at).toLocaleDateString('en-US', {
                  weekday: 'long',
                  month: 'long',
                  day: 'numeric',
                })}
                {interview.interviewer_name && ` with ${interview.interviewer_name}`}
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                How did it go?
              </label>
              <div className="space-y-2">
                {OUTCOMES.map((o) => (
                  <button
                    key={o.value}
                    type="button"
                    onClick={() => setOutcome(o.value)}
                    className={`w-full flex items-center gap-3 p-3 rounded-lg border transition-colors text-left ${
                      outcome === o.value
                        ? 'bg-accent/10 border-accent'
                        : 'bg-surface border-border hover:border-accent/50'
                    }`}
                  >
                    <div
                      className={`w-4 h-4 rounded-full border-2 flex items-center justify-center ${
                        outcome === o.value
                          ? 'border-accent'
                          : 'border-muted'
                      }`}
                    >
                      {outcome === o.value && (
                        <div className="w-2 h-2 rounded-full bg-accent" />
                      )}
                    </div>
                    <div>
                      <p className="text-sm font-medium text-foreground">{o.label}</p>
                      <p className="text-xs text-muted-foreground">{o.description}</p>
                    </div>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Notes
              </label>
              <Textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Key takeaways, follow-up items..."
                rows={3}
              />
            </div>
          </div>
        </DialogContent>
        <DialogFooter>
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={isLoading}>
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                Saving...
              </>
            ) : (
              'Complete Interview'
            )}
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}

// =============================================================================
// Record Offer Modal
// =============================================================================

interface RecordOfferModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (data: {
    salary?: number;
    equity?: string;
    bonus?: number;
    deadline?: string;
  }) => Promise<void>;
  isLoading: boolean;
}

export function RecordOfferModal({
  open,
  onClose,
  onSubmit,
  isLoading,
}: RecordOfferModalProps) {
  const [salary, setSalary] = useState('');
  const [equity, setEquity] = useState('');
  const [bonus, setBonus] = useState('');
  const [deadline, setDeadline] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSubmit({
      salary: salary ? parseInt(salary, 10) : undefined,
      equity: equity || undefined,
      bonus: bonus ? parseInt(bonus, 10) : undefined,
      deadline: deadline || undefined,
    });
  };

  const handleClose = () => {
    setSalary('');
    setEquity('');
    setBonus('');
    setDeadline('');
    onClose();
  };

  return (
    <Dialog open={open} onClose={handleClose}>
      <form onSubmit={handleSubmit}>
        <DialogHeader onClose={handleClose}>
          <DialogTitle>Record Offer</DialogTitle>
        </DialogHeader>
        <DialogContent>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Base Salary
              </label>
              <div className="relative">
                <span className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground">
                  $
                </span>
                <Input
                  type="number"
                  value={salary}
                  onChange={(e) => setSalary(e.target.value)}
                  placeholder="150000"
                  className="pl-7"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Equity
              </label>
              <Input
                type="text"
                value={equity}
                onChange={(e) => setEquity(e.target.value)}
                placeholder="e.g., 0.05% (4-year vest, 1-year cliff)"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Signing Bonus
              </label>
              <div className="relative">
                <span className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground">
                  $
                </span>
                <Input
                  type="number"
                  value={bonus}
                  onChange={(e) => setBonus(e.target.value)}
                  placeholder="20000"
                  className="pl-7"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Decision Deadline
              </label>
              <Input
                type="date"
                value={deadline}
                onChange={(e) => setDeadline(e.target.value)}
              />
            </div>
          </div>
        </DialogContent>
        <DialogFooter>
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={isLoading}>
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                Recording...
              </>
            ) : (
              'Record Offer'
            )}
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}

// =============================================================================
// Accept Offer Modal
// =============================================================================

interface AcceptOfferModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (data: { start_date?: string }) => Promise<void>;
  isLoading: boolean;
}

export function AcceptOfferModal({
  open,
  onClose,
  onSubmit,
  isLoading,
}: AcceptOfferModalProps) {
  const [startDate, setStartDate] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSubmit({
      start_date: startDate || undefined,
    });
  };

  const handleClose = () => {
    setStartDate('');
    onClose();
  };

  return (
    <Dialog open={open} onClose={handleClose}>
      <form onSubmit={handleSubmit}>
        <DialogHeader onClose={handleClose}>
          <DialogTitle>Accept Offer</DialogTitle>
        </DialogHeader>
        <DialogContent>
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              Congratulations! You're about to accept this offer.
            </p>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Start Date (optional)
              </label>
              <Input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
              />
            </div>
          </div>
        </DialogContent>
        <DialogFooter>
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={isLoading}>
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                Accepting...
              </>
            ) : (
              'Accept Offer'
            )}
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}

// =============================================================================
// Decline Offer Modal
// =============================================================================

interface DeclineOfferModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (data: { reason?: string }) => Promise<void>;
  isLoading: boolean;
}

export function DeclineOfferModal({
  open,
  onClose,
  onSubmit,
  isLoading,
}: DeclineOfferModalProps) {
  const [reason, setReason] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await onSubmit({
      reason: reason || undefined,
    });
  };

  const handleClose = () => {
    setReason('');
    onClose();
  };

  return (
    <Dialog open={open} onClose={handleClose}>
      <form onSubmit={handleSubmit}>
        <DialogHeader onClose={handleClose}>
          <DialogTitle>Decline Offer</DialogTitle>
        </DialogHeader>
        <DialogContent>
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              Are you sure you want to decline this offer?
            </p>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Reason (optional)
              </label>
              <Textarea
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Accepted another offer, compensation, location..."
                rows={3}
              />
              <p className="text-xs text-muted-foreground mt-1">
                This is for your records only.
              </p>
            </div>
          </div>
        </DialogContent>
        <DialogFooter>
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" variant="destructive" disabled={isLoading}>
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                Declining...
              </>
            ) : (
              'Decline Offer'
            )}
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}

// =============================================================================
// Add Activity Modal
// =============================================================================

interface AddActivityModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (data: {
    activity_type: string;
    title: string;
    notes?: string;
  }) => Promise<void>;
  isLoading: boolean;
}

export function AddActivityModal({
  open,
  onClose,
  onSubmit,
  isLoading,
}: AddActivityModalProps) {
  const [title, setTitle] = useState('');
  const [notes, setNotes] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;

    await onSubmit({
      activity_type: 'custom',
      title: title.trim(),
      notes: notes || undefined,
    });
  };

  const handleClose = () => {
    setTitle('');
    setNotes('');
    onClose();
  };

  return (
    <Dialog open={open} onClose={handleClose}>
      <form onSubmit={handleSubmit}>
        <DialogHeader onClose={handleClose}>
          <DialogTitle>Add Activity</DialogTitle>
        </DialogHeader>
        <DialogContent>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                What happened? <span className="text-error">*</span>
              </label>
              <Input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Sent follow-up email, Had coffee chat with team member"
                required
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-foreground mb-1.5">
                Notes
              </label>
              <Textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Additional details..."
                rows={3}
              />
            </div>
          </div>
        </DialogContent>
        <DialogFooter>
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={isLoading || !title.trim()}>
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                Adding...
              </>
            ) : (
              'Add Activity'
            )}
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}

// =============================================================================
// Apply Workflow Modal - explains AI-assisted application process
// =============================================================================

interface ApplyWorkflowModalProps {
  open: boolean;
  onClose: () => void;
  jobTitle: string;
  companyName: string;
  applicationUrl?: string;
  applicationState?: ApplicationState;
  hasError?: boolean;
  errorMessage?: string;
}

const WORKFLOW_STEPS = [
  {
    icon: Puzzle,
    title: 'Install Extension',
    description: 'Install the Melting Chrome extension to enable auto-fill.',
    link: '/docs/extension',
    linkText: 'Get Extension',
  },
  {
    icon: Bot,
    title: 'Use AI Assistant to Fill Form',
    description: 'Ask your AI assistant: "Help me apply to [job title] at [company]"',
    code: '> Help me apply to this job',
  },
  {
    icon: FileCheck,
    title: 'Review & Edit',
    description: 'The AI assistant will fill the form. Review your answers and make any edits.',
  },
  {
    icon: Send,
    title: 'Submit Application',
    description: 'Once the form is filled, click "Submit Application" to apply.',
  },
];

export function ApplyWorkflowModal({
  open,
  onClose,
  jobTitle,
  companyName,
  applicationUrl,
  applicationState,
  hasError,
  errorMessage,
}: ApplyWorkflowModalProps) {
  const hasDraft = applicationState === 'draft';
  const wasSubmitted = applicationState === 'submitted';
  const hasFailed = applicationState === 'failed' || hasError;

  return (
    <Dialog open={open} onClose={onClose} className="sm:max-w-lg">
      <DialogHeader onClose={onClose}>
        <DialogTitle>
          {wasSubmitted ? 'Application Submitted' : hasDraft ? 'Ready to Submit' : 'Apply with AI Assistant'}
        </DialogTitle>
      </DialogHeader>
      <DialogContent>
        <div className="space-y-4">
          {/* Job info */}
          <div className="p-3 bg-surface rounded-lg border border-border">
            <p className="text-sm font-medium text-foreground">{jobTitle}</p>
            <p className="text-sm text-muted-foreground">{companyName}</p>
          </div>

          {/* Already submitted */}
          {wasSubmitted && (
            <div className="flex items-start gap-3 p-4 bg-success/10 border border-success/20 rounded-lg">
              <CheckCircle2 className="w-5 h-5 text-success shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-medium text-foreground">Application submitted</p>
                <p className="text-sm text-muted-foreground mt-1">
                  Your application has been submitted. Good luck!
                </p>
              </div>
            </div>
          )}

          {/* Draft ready - can submit */}
          {hasDraft && !wasSubmitted && (
            <div className="flex items-start gap-3 p-4 bg-accent/10 border border-accent/20 rounded-lg">
              <FileCheck className="w-5 h-5 text-accent shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-medium text-foreground">Form filled - ready to submit</p>
                <p className="text-sm text-muted-foreground mt-1">
                  Your application form has been filled by the AI assistant.
                  Click below to open the form and submit.
                </p>
              </div>
            </div>
          )}

          {/* Error state */}
          {hasFailed && (
            <div className="flex items-start gap-3 p-4 bg-error/10 border border-error/20 rounded-lg">
              <div className="w-5 h-5 rounded-full bg-error/20 flex items-center justify-center shrink-0 mt-0.5">
                <span className="text-error text-xs">!</span>
              </div>
              <div>
                <p className="text-sm font-medium text-foreground">Previous attempt failed</p>
                <p className="text-sm text-muted-foreground mt-1">
                  {errorMessage || 'The previous submission encountered an error. Please try again.'}
                </p>
              </div>
            </div>
          )}

          {/* Workflow steps - show when no draft */}
          {!hasDraft && !wasSubmitted && (
            <>
              <p className="text-sm text-muted-foreground">
                Use the AI assistant to automatically fill out your application form. Here's how:
              </p>

              <div className="space-y-3">
                {WORKFLOW_STEPS.map((step, index) => (
                  <div
                    key={index}
                    className="flex items-start gap-3 p-3 bg-secondary/30 rounded-lg"
                  >
                    <div className="w-8 h-8 rounded-full bg-accent/10 flex items-center justify-center shrink-0">
                      <step.icon className="w-4 h-4 text-accent" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-medium text-muted-foreground">Step {index + 1}</span>
                      </div>
                      <p className="text-sm font-medium text-foreground mt-0.5">{step.title}</p>
                      <p className="text-xs text-muted-foreground mt-0.5">{step.description}</p>
                      {step.code && (
                        <code className="mt-2 block text-xs bg-background px-2 py-1.5 rounded border border-border text-muted-foreground font-mono">
                          {step.code}
                        </code>
                      )}
                      {step.link && (
                        <a
                          href={step.link}
                          className="mt-2 inline-flex items-center gap-1 text-xs text-accent hover:underline"
                        >
                          {step.linkText}
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </DialogContent>
      <DialogFooter>
        <Button variant="ghost" onClick={onClose}>
          {wasSubmitted ? 'Close' : 'Cancel'}
        </Button>
        {applicationUrl && !wasSubmitted && (
          <a href={applicationUrl} target="_blank" rel="noopener noreferrer">
            <Button>
              <ExternalLink className="w-4 h-4 mr-1.5" />
              {hasDraft ? 'Open Form & Submit' : 'View Posting'}
            </Button>
          </a>
        )}
      </DialogFooter>
    </Dialog>
  );
}
