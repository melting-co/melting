import { Badge } from '@/components/ui/badge';

export type JobStatus = 'interested' | 'applied' | 'interviewing' | 'rejected' | 'offer' | 'not_interested';
export type ContactStatus = 'researching' | 'outreach_sent' | 'responded' | 'lead' | 'not_interested';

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
  outreach_sent: { label: 'Outreach Sent', variant: 'warning' },
  responded: { label: 'Responded', variant: 'success' },
  lead: { label: 'Lead', variant: 'success' },
  not_interested: { label: 'Not Interested', variant: 'secondary' },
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
  { value: 'outreach_sent', label: 'Outreach Sent' },
  { value: 'responded', label: 'Responded' },
  { value: 'lead', label: 'Lead' },
  { value: 'not_interested', label: 'Not Interested' },
];
