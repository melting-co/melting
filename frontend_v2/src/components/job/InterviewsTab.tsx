import { Calendar, User, CheckCircle2, Clock, Plus } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import type { Interview, InterviewOutcome } from '@/types';

interface InterviewsTabProps {
  interviews: Interview[];
  onSchedule: () => void;
  onComplete: (interview: Interview) => void;
}

function formatInterviewType(type: string): string {
  return type
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  });
}

function formatTime(dateStr: string): string {
  return new Date(dateStr).toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  });
}

function getOutcomeStyles(outcome: InterviewOutcome): string {
  switch (outcome) {
    case 'positive':
      return 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400';
    case 'negative':
      return 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400';
    case 'neutral':
      return 'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400';
  }
}

export function InterviewsTab({ interviews, onSchedule, onComplete }: InterviewsTabProps) {
  const now = new Date();

  const upcomingInterviews = interviews
    .filter((i) => !i.completed_at && new Date(i.scheduled_at) > now)
    .sort((a, b) => new Date(a.scheduled_at).getTime() - new Date(b.scheduled_at).getTime());

  const pastInterviews = interviews
    .filter((i) => i.completed_at || new Date(i.scheduled_at) <= now)
    .sort((a, b) => new Date(b.scheduled_at).getTime() - new Date(a.scheduled_at).getTime());

  if (interviews.length === 0) {
    return (
      <div className="text-center py-12">
        <Calendar className="h-12 w-12 text-muted mx-auto mb-4" />
        <h3 className="text-lg font-medium text-primary mb-2">No interviews scheduled</h3>
        <p className="text-secondary text-sm mb-6">
          Schedule your first interview to start tracking.
        </p>
        <Button onClick={onSchedule}>
          <Plus className="h-4 w-4 mr-2" />
          Schedule Interview
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Upcoming Interviews */}
      {upcomingInterviews.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-medium text-primary">Upcoming</h3>
            <Button variant="ghost" size="sm" onClick={onSchedule}>
              <Plus className="h-4 w-4 mr-1" />
              Schedule
            </Button>
          </div>
          <div className="space-y-3">
            {upcomingInterviews.map((interview) => (
              <div
                key={interview.id}
                className="p-4 bg-accent/5 rounded-lg border border-accent/20"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-2">
                      <span className="text-sm font-medium text-primary">
                        {formatInterviewType(interview.interview_type)}
                      </span>
                    </div>
                    <div className="flex items-center gap-4 text-sm text-secondary">
                      <span className="flex items-center gap-1.5">
                        <Calendar className="h-4 w-4" />
                        {formatDate(interview.scheduled_at)}
                      </span>
                      <span className="flex items-center gap-1.5">
                        <Clock className="h-4 w-4" />
                        {formatTime(interview.scheduled_at)}
                      </span>
                    </div>
                    {interview.interviewer_name && (
                      <div className="flex items-center gap-1.5 text-sm text-muted mt-2">
                        <User className="h-4 w-4" />
                        {interview.interviewer_name}
                      </div>
                    )}
                    {interview.notes && (
                      <p className="text-sm text-secondary mt-2 italic">
                        "{interview.notes}"
                      </p>
                    )}
                  </div>
                  <Button size="sm" onClick={() => onComplete(interview)}>
                    <CheckCircle2 className="h-4 w-4 mr-1" />
                    Complete
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Past Interviews */}
      {pastInterviews.length > 0 && (
        <div>
          <h3 className="text-sm font-medium text-primary mb-3">Completed</h3>
          <div className="space-y-3">
            {pastInterviews.map((interview) => (
              <div
                key={interview.id}
                className="p-4 bg-surface rounded-lg border border-border"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-2">
                      <span className="text-sm font-medium text-primary">
                        {formatInterviewType(interview.interview_type)}
                      </span>
                      {interview.outcome && (
                        <span
                          className={cn(
                            'px-2 py-0.5 text-xs rounded-full font-medium capitalize',
                            getOutcomeStyles(interview.outcome)
                          )}
                        >
                          {interview.outcome}
                        </span>
                      )}
                      {!interview.completed_at && (
                        <span className="px-2 py-0.5 text-xs rounded-full bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400">
                          Needs completion
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-4 text-sm text-muted">
                      <span className="flex items-center gap-1.5">
                        <Calendar className="h-4 w-4" />
                        {formatDate(interview.scheduled_at)}
                      </span>
                      {interview.interviewer_name && (
                        <span className="flex items-center gap-1.5">
                          <User className="h-4 w-4" />
                          {interview.interviewer_name}
                        </span>
                      )}
                    </div>
                    {interview.notes && (
                      <p className="text-sm text-secondary mt-2">{interview.notes}</p>
                    )}
                  </div>
                  {!interview.completed_at && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onComplete(interview)}
                    >
                      Complete
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Schedule more button if only past interviews */}
      {upcomingInterviews.length === 0 && pastInterviews.length > 0 && (
        <div className="text-center pt-4">
          <Button variant="ghost" onClick={onSchedule}>
            <Plus className="h-4 w-4 mr-2" />
            Schedule Another Interview
          </Button>
        </div>
      )}
    </div>
  );
}
