import { useState, useRef, useEffect } from 'react';
import { Briefcase, Loader2, Sparkles, Check, Plus, ChevronDown } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import type { Job } from '@/types/company';
import type { JobMatch } from '@/types/hunt';
import type { JobStatus } from '@/types/pursuit';
import { JOB_STATUSES } from '@/components/shared/StatusBadge';

interface HuntJobCardProps {
  match: JobMatch;
  job?: Job;
  isInPipeline: boolean;
  pipelineStatus?: JobStatus;
  isEnriching?: boolean;
  isAddingToPipeline?: boolean;
  onAddToPipeline: (jobId: string) => Promise<void>;
  onUpdateStatus: (jobId: string, status: JobStatus) => Promise<void>;
  onEnrich?: (jobId: string) => Promise<void>;
  onClick?: (jobId: string) => void;
}

export function HuntJobCard({
  match,
  job,
  isInPipeline,
  pipelineStatus,
  isEnriching,
  isAddingToPipeline,
  onAddToPipeline,
  onUpdateStatus,
  onEnrich,
  onClick,
}: HuntJobCardProps) {
  const [isStatusDropdownOpen, setIsStatusDropdownOpen] = useState(false);
  const [isUpdatingStatus, setIsUpdatingStatus] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Close dropdown on outside click
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsStatusDropdownOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Job is enriched if it has job_details or enrichment_status is 'completed'
  const isEnriched = job?.enrichment_status === 'completed' || !!job?.job_details;
  const isEnrichmentInProgress = isEnriching || job?.enrichment_status === 'in_progress';
  const showEnrichButton = job && !isEnriched && !isEnrichmentInProgress && onEnrich;

  const handleEnrichClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    onEnrich?.(match.job_id);
  };

  const handleAddToPipeline = async (e: React.MouseEvent) => {
    e.stopPropagation();
    await onAddToPipeline(match.job_id);
  };

  const handleStatusSelect = async (status: JobStatus) => {
    setIsUpdatingStatus(true);
    try {
      await onUpdateStatus(match.job_id, status);
      setIsStatusDropdownOpen(false);
    } finally {
      setIsUpdatingStatus(false);
    }
  };

  const currentStatusLabel = pipelineStatus
    ? JOB_STATUSES.find((s) => s.value === pipelineStatus)?.label || pipelineStatus
    : '';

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
                  Load Details
                </Button>
              )}
              {isEnrichmentInProgress && (
                <span className="inline-flex items-center text-xs text-muted">
                  <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                  Loading...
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

        {/* Pipeline action button */}
        <div className="relative shrink-0" ref={dropdownRef} onClick={(e) => e.stopPropagation()}>
          {!isInPipeline ? (
            <Button
              size="sm"
              variant="default"
              onClick={handleAddToPipeline}
              disabled={isAddingToPipeline}
              className="gap-1"
            >
              {isAddingToPipeline ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <Plus className="h-3 w-3" />
              )}
              Add to Pipeline
            </Button>
          ) : (
            <>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setIsStatusDropdownOpen(!isStatusDropdownOpen)}
                disabled={isUpdatingStatus}
                className="gap-1 min-w-[120px]"
              >
                {isUpdatingStatus ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : (
                  <>
                    <Check className="h-3 w-3" />
                    {currentStatusLabel}
                    <ChevronDown className="h-3 w-3 ml-1" />
                  </>
                )}
              </Button>

              {isStatusDropdownOpen && (
                <div className="absolute right-0 top-full mt-1 z-50 min-w-[140px] rounded-md border border-border bg-surface shadow-lg">
                  <div className="py-1">
                    {JOB_STATUSES.map((status) => (
                      <button
                        key={status.value}
                        onClick={() => handleStatusSelect(status.value)}
                        className={cn(
                          'w-full px-3 py-1.5 text-left text-sm hover:bg-elevated transition-colors',
                          pipelineStatus === status.value && 'bg-elevated text-accent'
                        )}
                      >
                        {status.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </Card>
  );
}
