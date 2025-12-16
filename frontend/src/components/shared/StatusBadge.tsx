import { Badge } from '@/components/ui/badge';

export type JobStatus = 'interested' | 'applied' | 'interviewing' | 'rejected' | 'offer' | 'not_interested';
export type ContactStatus = 'researching' | 'waiting_for_response' | 'needs_reply' | 'dead_lead';

type StatusType = JobStatus | ContactStatus;

interface StatusConfig {
  label: string;
  variant: 'default' | 'secondary' | 'success' | 'warning' | 'error';
}

const JOB_STATUS_CONFIG: Record<JobStatus, StatusConfig> = {
  interested: { label: 'Interested', variant: 'default' },
  applied: { label: 'Applied', variant: 'warning' },
  interviewing: { label: 'Interviewing', variant: 'default' },
  rejected: { label: 'Rejected', variant: 'error' },
  offer: { label: 'Offer', variant: 'success' },
  not_interested: { label: 'Not Interested', variant: 'secondary' },
};

const CONTACT_STATUS_CONFIG: Record<ContactStatus, StatusConfig> = {
  researching: { label: 'Researching', variant: 'default' },
  waiting_for_response: { label: 'Waiting for Response', variant: 'warning' },
  needs_reply: { label: 'Needs Reply', variant: 'success' },
  dead_lead: { label: 'Dead Lead', variant: 'error' },
};

interface StatusBadgeProps {
  status: StatusType;
  type: 'job' | 'contact';
  className?: string;
}

export function StatusBadge({ status, type, className }: StatusBadgeProps) {
  const config = type === 'job'
    ? JOB_STATUS_CONFIG[status as JobStatus]
    : CONTACT_STATUS_CONFIG[status as ContactStatus];

  if (!config) return null;

  return (
    <Badge variant={config.variant} className={className}>
      {config.label}
    </Badge>
  );
}

export const JOB_STATUSES: { value: JobStatus; label: string }[] = [
  { value: 'interested', label: 'Interested' },
  { value: 'applied', label: 'Applied' },
  { value: 'interviewing', label: 'Interviewing' },
  { value: 'offer', label: 'Offer' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'not_interested', label: 'Not Interested' },
];

export const CONTACT_STATUSES: { value: ContactStatus; label: string }[] = [
  { value: 'researching', label: 'Researching' },
  { value: 'waiting_for_response', label: 'Waiting for Response' },
  { value: 'needs_reply', label: 'Needs Reply' },
  { value: 'dead_lead', label: 'Dead Lead' },
];
