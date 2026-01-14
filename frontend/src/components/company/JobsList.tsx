import { useState, useEffect, useRef } from 'react';
import {
  Briefcase,
  MapPin,
  Calendar,
  ExternalLink,
  Search,
  Clock,
  ChevronDown,
  ChevronUp,
  DollarSign,
  GraduationCap,
  Home,
  CheckCircle,
  Sparkles,
  AlertCircle,
  Plus,
  Loader2,
} from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { MeltingSpinner } from '@/components/shared/MeltingSpinner';
import { EmptyState } from '@/components/shared/EmptyState';
import { FilterBar } from '@/components/shared/FilterBar';
import { FilterDropdown } from '@/components/shared/FilterDropdown';
import { useJobTracking } from '@/hooks/useJobTracking';
import { useJobEnrichment } from '@/hooks/useJobEnrichment';
import { useFilter } from '@/hooks/useFilter';
import { cn } from '@/lib/utils';
import type { Job } from '@/types/company';

interface JobsListProps {
  jobs: Job[];
  companyId: string;
  isLoading: boolean;
  onFindJobs: () => void;
  onRefetch?: () => void;
  lastJobScrapeAt?: string;
  highlightJobId?: string | null;
}

type ViewTab = 'all' | 'my';

export function JobsList({ jobs, companyId, isLoading, onFindJobs, onRefetch, lastJobScrapeAt, highlightJobId }: JobsListProps) {
  const [activeTab, setActiveTab] = useState<ViewTab>('all');
  const [expandedJobId, setExpandedJobId] = useState<string | null>(null);
  const [expandedRequirements, setExpandedRequirements] = useState<Set<string>>(new Set());
  const [localJobs, setLocalJobs] = useState<Job[]>(jobs);
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const [addingJobId, setAddingJobId] = useState<string | null>(null);
  const jobRefs = useRef<Map<string, HTMLDivElement>>(new Map());
  const { trackJob } = useJobTracking(companyId);
  const { enrichJob, isEnriching, getError } = useJobEnrichment();

  // Sync local jobs with props
  useEffect(() => {
    setLocalJobs(jobs);
  }, [jobs]);

  // Scroll to and highlight the specified job
  useEffect(() => {
    if (highlightJobId && localJobs.length > 0) {
      const targetJob = localJobs.find(j => j.id === highlightJobId);
      if (targetJob) {
        // Small delay to ensure DOM is rendered
        setTimeout(() => {
          const element = jobRefs.current.get(highlightJobId);
          if (element) {
            element.scrollIntoView({ behavior: 'smooth', block: 'center' });
            setHighlightedId(highlightJobId);

            // Remove highlight after animation
            setTimeout(() => {
              setHighlightedId(null);
            }, 2500);
          }
        }, 100);
      }
    }
  }, [highlightJobId, localJobs]);

  const handleJobUpdated = (updatedJob: Job) => {
    setLocalJobs((prev) =>
      prev.map((job) => (job.id === updatedJob.id ? updatedJob : job))
    );
  };

  const handleEnrich = async (e: React.MouseEvent, jobId: string) => {
    e.stopPropagation();
    await enrichJob(jobId, handleJobUpdated);
  };

  const toggleExpand = (jobId: string) => {
    // Only allow expanding if job is enriched
    const job = localJobs.find((j) => j.id === jobId);
    if (job?.enrichment_status === 'completed') {
      setExpandedJobId((prev) => (prev === jobId ? null : jobId));
    }
  };

  const toggleRequirements = (e: React.MouseEvent, jobId: string) => {
    e.stopPropagation();
    setExpandedRequirements((prev) => {
      const next = new Set(prev);
      if (next.has(jobId)) {
        next.delete(jobId);
      } else {
        next.add(jobId);
      }
      return next;
    });
  };

  // Add job to pipeline with default "interested" status
  const handleAddToPipeline = async (e: React.MouseEvent, jobId: string) => {
    e.stopPropagation();
    setAddingJobId(jobId);
    try {
      await trackJob(jobId, 'interested');
      onRefetch?.();
    } catch (error) {
      console.error('Failed to add job to pipeline:', error);
    } finally {
      setAddingJobId(null);
    }
  };

  const myJobs = localJobs.filter((job) => job.is_tracked);
  const baseJobs = activeTab === 'all' ? localJobs : myJobs;

  // Filtering
  const {
    filteredItems: filteredJobs,
    searchValue,
    setSearchValue,
    filters,
    setFilter,
    clearFilters,
    hasActiveFilters,
    getUniqueValues,
  } = useFilter({
    items: baseJobs,
    searchFields: ['title'],
    filterableFields: ['location', 'department'],
  });

  // Clear filters when tab changes
  useEffect(() => {
    clearFilters();
  }, [activeTab, clearFilters]);

  const locations = getUniqueValues('location');
  const departments = getUniqueValues('department');

  const displayJobs = filteredJobs;

  if (isLoading) {
    return (
      <div className="space-y-3">
        {[1, 2, 3].map((i) => (
          <Card key={i} className="animate-pulse">
            <CardContent className="p-4">
              <div className="h-5 bg-elevated rounded w-2/3 mb-2" />
              <div className="h-4 bg-elevated rounded w-1/3" />
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Sub-tabs */}
      <div className="flex gap-1 border-b border-border">
        <button
          onClick={() => setActiveTab('all')}
          className={cn(
            'px-3 py-2 text-sm font-medium transition-colors relative cursor-pointer',
            activeTab === 'all'
              ? 'text-accent'
              : 'text-secondary hover:text-primary'
          )}
        >
          All Jobs {localJobs.length > 0 && `(${localJobs.length})`}
          {activeTab === 'all' && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
          )}
        </button>
        <button
          onClick={() => setActiveTab('my')}
          className={cn(
            'px-3 py-2 text-sm font-medium transition-colors relative cursor-pointer',
            activeTab === 'my'
              ? 'text-accent'
              : 'text-secondary hover:text-primary'
          )}
        >
          My Jobs {myJobs.length > 0 && `(${myJobs.length})`}
          {activeTab === 'my' && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
          )}
        </button>
      </div>

      {/* Last searched info */}
      {lastJobScrapeAt && (
        <div className="flex items-center text-xs text-muted">
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            Last searched: {formatDate(lastJobScrapeAt)}
          </span>
        </div>
      )}

      {/* Filter bar */}
      {baseJobs.length > 0 && (
        <FilterBar
          searchPlaceholder="Search jobs..."
          searchValue={searchValue}
          onSearchChange={setSearchValue}
          onClear={clearFilters}
          hasActiveFilters={hasActiveFilters}
        >
          <FilterDropdown
            label="Location"
            options={locations}
            selectedValue={filters.location ?? null}
            onSelect={(value) => setFilter('location', value)}
            placeholder="All locations"
          />
          <FilterDropdown
            label="Department"
            options={departments}
            selectedValue={filters.department ?? null}
            onSelect={(value) => setFilter('department', value)}
            placeholder="All departments"
          />
        </FilterBar>
      )}

      {/* Job list */}
      {displayJobs.length === 0 ? (
        hasActiveFilters ? (
          <EmptyState
            icon={Search}
            title="No jobs match your filters"
            description="Try adjusting your search or filter criteria."
            action={{
              label: 'Clear filters',
              onClick: clearFilters,
            }}
          />
        ) : activeTab === 'all' ? (
          <EmptyState
            icon={Briefcase}
            title="No jobs found"
            description="Ask the Company Expert to find open positions at this company."
            action={{
              label: 'Find Jobs',
              onClick: onFindJobs,
            }}
          />
        ) : (
          <EmptyState
            icon={Briefcase}
            title="No tracked jobs"
            description="Track jobs you're interested in to see them here."
          />
        )
      ) : (
        <div className="space-y-3">
          {displayJobs.map((job) => {
            const enriching = isEnriching(job.id) || job.enrichment_status === 'in_progress';
            const enriched = job.enrichment_status === 'completed';
            const enrichError = getError(job.id) || (job.enrichment_status === 'failed' ? job.enrichment_error : undefined);
            const isExpanded = expandedJobId === job.id;

            return (
              <Card
                key={job.id}
                ref={(el) => {
                  if (el) jobRefs.current.set(job.id, el);
                  else jobRefs.current.delete(job.id);
                }}
                className={cn(
                  'transition-colors',
                  enriched && 'cursor-pointer hover:bg-elevated/50',
                  highlightedId === job.id && 'ring-2 ring-accent animate-pulse'
                )}
                onClick={() => enriched && toggleExpand(job.id)}
              >
                <CardContent className="p-4">
                  {/* Main row */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="font-medium text-primary">{job.title}</h3>
                        {enriched && (
                          <Badge variant="secondary" className="text-xs gap-1">
                            <CheckCircle className="h-3 w-3" />
                            Enriched
                          </Badge>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-3 mt-1.5 text-sm text-secondary">
                        {job.department && (
                          <span className="flex items-center gap-1">
                            <Briefcase className="h-3.5 w-3.5" />
                            {job.department}
                          </span>
                        )}
                        {job.location && (
                          <span className="flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5" />
                            {job.location}
                          </span>
                        )}
                        {job.posted_at && (
                          <span className="flex items-center gap-1">
                            <Calendar className="h-3.5 w-3.5" />
                            {formatDate(job.posted_at)}
                          </span>
                        )}
                      </div>
                      {enrichError && (
                        <div className="flex items-center gap-1 mt-2 text-xs text-destructive">
                          <AlertCircle className="h-3 w-3" />
                          {enrichError}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      {/* Enrich button */}
                      {!enriched && (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={(e) => handleEnrich(e, job.id)}
                          disabled={enriching}
                          className="gap-1"
                        >
                          {enriching ? (
                            <>
                              <MeltingSpinner status="loading" />
                              Loading...
                            </>
                          ) : (
                            <>
                              <Sparkles className="h-3.5 w-3.5" />
                              Load Details
                            </>
                          )}
                        </Button>
                      )}
                      {/* Add to Pipeline button */}
                      {job.is_tracked ? (
                        <Badge variant="secondary" className="text-xs gap-1">
                          <CheckCircle className="h-3 w-3" />
                          In Pipeline
                        </Badge>
                      ) : (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={(e) => handleAddToPipeline(e, job.id)}
                          disabled={addingJobId === job.id}
                          className="gap-1"
                        >
                          {addingJobId === job.id ? (
                            <>
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              Adding...
                            </>
                          ) : (
                            <>
                              <Plus className="h-3.5 w-3.5" />
                              Add to Pipeline
                            </>
                          )}
                        </Button>
                      )}
                      {job.application_url && (
                        <a
                          href={job.application_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-accent hover:text-accent-hover transition-colors p-1"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <ExternalLink className="h-4 w-4" />
                        </a>
                      )}
                      {enriched && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            toggleExpand(job.id);
                          }}
                          className="p-1 text-secondary hover:text-primary transition-colors cursor-pointer"
                        >
                          {isExpanded ? (
                            <ChevronUp className="h-4 w-4" />
                          ) : (
                            <ChevronDown className="h-4 w-4" />
                          )}
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Expanded details */}
                  {isExpanded && job.job_details && (
                    <div className="mt-4 pt-4 border-t border-border space-y-4">
                      {/* Key highlights - salary, experience, etc */}
                      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                        {job.job_details.salary && (job.job_details.salary.min || job.job_details.salary.max) && (
                          <div className="flex items-center gap-2 p-2 rounded-lg bg-green-500/10">
                            <DollarSign className="h-4 w-4 text-green-500 shrink-0" />
                            <div>
                              <div className="text-xs text-muted">Salary</div>
                              <div className="text-sm font-medium">{formatSalary(job.job_details.salary)}</div>
                            </div>
                          </div>
                        )}
                        {job.job_details.experience_years && (job.job_details.experience_years.min || job.job_details.experience_years.max) && (
                          <div className="flex items-center gap-2 p-2 rounded-lg bg-blue-500/10">
                            <Briefcase className="h-4 w-4 text-blue-500 shrink-0" />
                            <div>
                              <div className="text-xs text-muted">Experience</div>
                              <div className="text-sm font-medium">{formatExperience(job.job_details.experience_years)}</div>
                            </div>
                          </div>
                        )}
                        {job.job_details.additional_data?.remote_policy && (
                          <div className="flex items-center gap-2 p-2 rounded-lg bg-purple-500/10">
                            <Home className="h-4 w-4 text-purple-500 shrink-0" />
                            <div>
                              <div className="text-xs text-muted">Work Style</div>
                              <div className="text-sm font-medium">{job.job_details.additional_data.remote_policy}</div>
                            </div>
                          </div>
                        )}
                        {job.job_details.additional_data?.education && (
                          <div className="flex items-center gap-2 p-2 rounded-lg bg-orange-500/10">
                            <GraduationCap className="h-4 w-4 text-orange-500 shrink-0" />
                            <div>
                              <div className="text-xs text-muted">Education</div>
                              <div className="text-sm font-medium">{job.job_details.additional_data.education}</div>
                            </div>
                          </div>
                        )}
                        {job.job_details.additional_data?.team_size && (
                          <div className="flex items-center gap-2 p-2 rounded-lg bg-cyan-500/10">
                            <Briefcase className="h-4 w-4 text-cyan-500 shrink-0" />
                            <div>
                              <div className="text-xs text-muted">Team Size</div>
                              <div className="text-sm font-medium">{job.job_details.additional_data.team_size}</div>
                            </div>
                          </div>
                        )}
                      </div>

                      {/* Perks badges */}
                      {(job.job_details.additional_data?.visa_sponsorship || job.job_details.additional_data?.equity) && (
                        <div className="flex flex-wrap gap-2">
                          {job.job_details.additional_data?.visa_sponsorship && (
                            <Badge variant="secondary" className="text-xs bg-green-500/20 text-green-400">
                              Visa Sponsorship
                            </Badge>
                          )}
                          {job.job_details.additional_data?.equity && (
                            <Badge variant="secondary" className="text-xs bg-yellow-500/20 text-yellow-400">
                              Equity
                            </Badge>
                          )}
                        </div>
                      )}

                      {/* Requirements */}
                      {job.job_details.requirements && job.job_details.requirements.length > 0 && (
                        <div>
                          <h4 className="text-sm font-medium mb-2">Requirements</h4>
                          <ul className="text-sm text-secondary space-y-1.5">
                            {(expandedRequirements.has(job.id)
                              ? job.job_details.requirements
                              : job.job_details.requirements.slice(0, 5)
                            ).map((req, idx) => (
                              <li key={idx} className="flex items-start gap-2">
                                <span className="text-accent mt-0.5">•</span>
                                <span>{req}</span>
                              </li>
                            ))}
                          </ul>
                          {job.job_details.requirements.length > 5 && (
                            <button
                              onClick={(e) => toggleRequirements(e, job.id)}
                              className="mt-2 text-xs text-accent hover:text-accent-hover transition-colors flex items-center gap-1"
                            >
                              {expandedRequirements.has(job.id) ? (
                                <>
                                  <ChevronUp className="h-3 w-3" />
                                  Show less
                                </>
                              ) : (
                                <>
                                  <ChevronDown className="h-3 w-3" />
                                  +{job.job_details.requirements.length - 5} more requirements
                                </>
                              )}
                            </button>
                          )}
                        </div>
                      )}

                      {/* Skills */}
                      {job.job_details.additional_data?.skills && job.job_details.additional_data.skills.length > 0 && (
                        <div>
                          <h4 className="text-sm font-medium mb-2">Skills</h4>
                          <div className="flex flex-wrap gap-1.5">
                            {job.job_details.additional_data.skills.map((skill, idx) => (
                              <Badge key={idx} variant="secondary" className="text-xs">
                                {skill}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Benefits */}
                      {job.job_details.additional_data?.benefits && job.job_details.additional_data.benefits.length > 0 && (
                        <div>
                          <h4 className="text-sm font-medium mb-2">Benefits</h4>
                          <div className="flex flex-wrap gap-1.5">
                            {job.job_details.additional_data.benefits.map((benefit, idx) => (
                              <Badge key={idx} variant="outline" className="text-xs">
                                {benefit}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

function formatDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;
  return date.toLocaleDateString();
}

function formatCurrency(amount: number): string {
  if (amount >= 1_000_000) {
    return `$${(amount / 1_000_000).toFixed(1)}M`;
  }
  if (amount >= 1_000) {
    return `$${Math.round(amount / 1_000)}K`;
  }
  return `$${amount}`;
}

function formatSalary(salary: { min?: number; max?: number; currency?: string }): string {
  const { min, max } = salary;
  if (min && max) {
    return `${formatCurrency(min)} - ${formatCurrency(max)}`;
  }
  if (min) {
    return `From ${formatCurrency(min)}`;
  }
  if (max) {
    return `Up to ${formatCurrency(max)}`;
  }
  return '';
}

function formatExperience(exp: { min?: number; max?: number }): string {
  const { min, max } = exp;
  if (min && max) {
    return `${min}-${max} years exp`;
  }
  if (min) {
    return `${min}+ years exp`;
  }
  if (max) {
    return `Up to ${max} years exp`;
  }
  return '';
}
