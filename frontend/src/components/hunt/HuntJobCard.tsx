import { Briefcase, Loader2, Sparkles, Check } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { TrackButton } from '@/components/shared/TrackButton';
import type { Job } from '@/types/company';
import type { JobMatch } from '@/types/hunt';
import type { JobStatus } from '@/components/shared/StatusBadge';

interface HuntJobCardProps {
  match: JobMatch;
  job?: Job;
  currentStatus: JobStatus | null;
  isEnriching?: boolean;
  onTrack: (jobId: string, status: JobStatus) => Promise<void>;
  onUpdateStatus: (jobId: string, status: JobStatus) => Promise<void>;
  onUntrack: (jobId: string) => Promise<void>;
  onEnrich?: (jobId: string) => Promise<void>;
  onClick?: (jobId: string) => void;
}

export function HuntJobCard({
  match,
  job,
  currentStatus,
  isEnriching,
  onTrack,
  onUpdateStatus,
  onUntrack,
  onEnrich,
  onClick,
}: HuntJobCardProps) {
  // Job is enriched if it has job_details or enrichment_status is 'completed'
  const isEnriched = job?.enrichment_status === 'completed' || !!job?.job_details;
  const isEnrichmentInProgress = isEnriching || job?.enrichment_status === 'in_progress';
  const showEnrichButton = job && !isEnriched && !isEnrichmentInProgress && onEnrich;

  const handleEnrichClick = (e: React.MouseEvent) => {
    e.stopPropagation(); // Prevent card click
    onEnrich?.(match.job_id);
  };

  return (
    <Card
      className="p-4 hover:border-accent/50 transition-colors cursor-pointer"
      onClick={() => onClick?.(match.job_id)}
    >
      <div className="flex items-start gap-3">
        <div className="h-10 w-10 rounded-lg bg-elevated flex items-center justify-center shrink-0">
          <Briefcase className="h-5 w-5 text-muted" />
        </div>
        <div className="flex-1 min-w-0">
          <h4 className="text-sm font-medium text-primary truncate">
            {job?.title || 'Loading...'}
          </h4>
          {job?.location && (
            <p className="text-xs text-muted mt-0.5">{job.location}</p>
          )}
          <p className="text-xs text-secondary mt-1 italic">"{match.reason}"</p>
          {/* Enrich button row */}
          {(showEnrichButton || isEnrichmentInProgress || isEnriched) && (
            <div className="mt-2" onClick={(e) => e.stopPropagation()}>
              {showEnrichButton && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleEnrichClick}
                  className="h-7 text-xs"
                >
                  <Sparkles className="h-3 w-3 mr-1" />
                  Enrich Job
                </Button>
              )}
              {isEnrichmentInProgress && (
                <span className="inline-flex items-center text-xs text-muted">
                  <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                  Enriching...
                </span>
              )}
              {isEnriched && !isEnrichmentInProgress && (
                <span className="inline-flex items-center text-xs text-success">
                  <Check className="h-3 w-3 mr-1" />
                  Enriched
                </span>
              )}
            </div>
          )}
        </div>
        <TrackButton
          currentStatus={currentStatus}
          type="job"
          onTrack={(status) => onTrack(match.job_id, status as JobStatus)}
          onUpdateStatus={(status) => onUpdateStatus(match.job_id, status as JobStatus)}
          onUntrack={() => onUntrack(match.job_id)}
          className="shrink-0"
        />
      </div>
    </Card>
  );
}
