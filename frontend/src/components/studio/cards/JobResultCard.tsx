import { Briefcase, ArrowRight } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { useTrackJob } from '@/hooks/useTrackJob';
import type { JobSummary } from '@/types/studio';
import { EntityListCard } from './EntityListCard';

interface JobResultCardProps {
  label: string;
  items: JobSummary[];
}

export function JobResultCard({ label, items }: JobResultCardProps) {
  const navigate = useNavigate();
  const { trackJob } = useTrackJob();

  return (
    <EntityListCard<JobSummary>
      label={label}
      items={items}
      icon={Briefcase}
      renderCompact={(job) => job.title}
      renderExpanded={(job) => (
        <div className="space-y-1">
          <p className="text-sm font-medium">{job.title}</p>
          <p className="text-xs text-muted-foreground">{job.company}</p>
          {job.location && (
            <p className="text-xs text-muted-foreground">{job.location}</p>
          )}
          {job.salary_range && (
            <p className="text-xs text-muted-foreground">{job.salary_range}</p>
          )}
          <div className="flex items-center gap-2 pt-1">
            <Button
              variant="outline"
              size="sm"
              onClick={() => trackJob({ jobId: job.job_id })}
            >
              Track
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => navigate(`/companies/${job.company_id}`)}
            >
              View <ArrowRight className="h-3 w-3" />
            </Button>
          </div>
        </div>
      )}
    />
  );
}
