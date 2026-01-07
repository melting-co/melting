import { Badge } from '@/components/ui/badge';

export type JobStatus = 'interested' | 'applied' | 'interviewing' | 'rejected' | 'offer' | 'withdrawn';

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
  withdrawn: { label: 'Withdrawn', variant: 'secondary' },
};

interface StatusBadgeProps {
  status: JobStatus;
  className?: string;
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const config = JOB_STATUS_CONFIG[status];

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
  { value: 'withdrawn', label: 'Withdrawn' },
];
