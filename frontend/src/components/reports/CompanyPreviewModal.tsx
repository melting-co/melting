import { useState, useEffect, useCallback } from 'react';
import {
  Building2,
  Briefcase,
  MapPin,
  Users,
  DollarSign,
  Globe,
  ExternalLink,
  Plus,
  Check,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogContent,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Spinner } from '@/components/ui/spinner';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

interface Job {
  id: string;
  title: string;
  location?: string;
  employment_type?: string;
  seniority_level?: string;
  salary_min?: number;
  salary_max?: number;
  application_url?: string;
  posted_at?: string;
}

interface CompanyData {
  id: string;
  name: string;
  domain?: string;
  description?: string;
  industry?: string;
  company_size?: string;
  location?: string;
  logo_url?: string;
  revenue?: number;
  funding_stage?: string;
  funding_total?: number;
  technologies?: string[];
  jobs?: Job[];
}

interface CompanyPreviewModalProps {
  open: boolean;
  onClose: () => void;
  companyId: string;
  companyName: string;
  companyDomain: string;
  sources: string[];
  onTrack?: () => void;
  isTracked?: boolean;
}

function formatCurrency(amount: number): string {
  if (amount >= 1_000_000_000) {
    return `$${(amount / 1_000_000_000).toFixed(1)}B`;
  }
  if (amount >= 1_000_000) {
    return `$${(amount / 1_000_000).toFixed(1)}M`;
  }
  if (amount >= 1_000) {
    return `$${(amount / 1_000).toFixed(0)}K`;
  }
  return `$${amount}`;
}

function formatSalary(min?: number, max?: number): string {
  if (!min && !max) return '';
  if (min && max) return `${formatCurrency(min)} - ${formatCurrency(max)}`;
  if (min) return `From ${formatCurrency(min)}`;
  return `Up to ${formatCurrency(max!)}`;
}

export function CompanyPreviewModal({
  open,
  onClose,
  companyId,
  companyName,
  companyDomain,
  sources,
  onTrack,
  isTracked = false,
}: CompanyPreviewModalProps) {
  const [company, setCompany] = useState<CompanyData | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedJobs, setExpandedJobs] = useState(false);
  const [isTracking, setIsTracking] = useState(false);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchCompanyDetails = useCallback(async () => {
    if (!companyId) return;

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.COMPANIES.GET(companyId)
      );
      const data = await response.json();

      if (data.status === 'success' && data.data) {
        setCompany(data.data);
      } else {
        setError(data.message || 'Failed to load company details');
      }
    } catch {
      setError('Failed to load company details');
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  useEffect(() => {
    if (open && companyId) {
      fetchCompanyDetails();
    }
  }, [open, companyId, fetchCompanyDetails]);

  const handleTrack = async () => {
    if (!companyId || isTracking) return;

    setIsTracking(true);
    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.COMPANIES.TRACK(companyId),
        {
          method: 'POST',
          body: JSON.stringify({ status: 'researching' }),
        }
      );
      const data = await response.json();

      if (data.status === 'success') {
        onTrack?.();
      }
    } catch {
      // Error handling
    } finally {
      setIsTracking(false);
    }
  };

  const jobs = company?.jobs || [];
  const visibleJobs = expandedJobs ? jobs : jobs.slice(0, 5);

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <div className="flex items-start gap-4">
          {company?.logo_url ? (
            <img
              src={company.logo_url}
              alt={companyName}
              className="w-12 h-12 rounded-lg object-contain bg-muted"
            />
          ) : (
            <div className="w-12 h-12 rounded-lg bg-primary/10 flex items-center justify-center">
              <Building2 className="h-6 w-6 text-primary" />
            </div>
          )}
          <div className="flex-1 min-w-0">
            <DialogTitle>{companyName}</DialogTitle>
            <DialogDescription>
              <a
                href={`https://${companyDomain}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 hover:text-primary transition-colors"
              >
                {companyDomain}
                <ExternalLink className="h-3 w-3" />
              </a>
            </DialogDescription>
            <div className="flex gap-1.5 mt-2">
              {sources.map((source) => (
                <Badge key={source} variant="secondary" className="text-xs">
                  {source.replace('startups_gallery_', '')}
                </Badge>
              ))}
            </div>
          </div>
          <Button
            onClick={handleTrack}
            disabled={isTracked || isTracking}
            variant={isTracked ? 'secondary' : 'default'}
            size="sm"
          >
            {isTracking ? (
              <Spinner size="sm" className="mr-2" />
            ) : isTracked ? (
              <Check className="h-4 w-4 mr-2" />
            ) : (
              <Plus className="h-4 w-4 mr-2" />
            )}
            {isTracked ? 'Tracked' : 'Track'}
          </Button>
        </div>
      </DialogHeader>

      <DialogContent>
        {isLoading ? (
          <div className="flex justify-center py-12">
            <Spinner size="lg" />
          </div>
        ) : error ? (
          <div className="text-center py-8 text-destructive">{error}</div>
        ) : company ? (
          <div className="space-y-6">
            {/* Company Info Grid */}
            <div className="grid grid-cols-2 gap-4">
              {company.industry && (
                <div className="flex items-center gap-2 text-sm">
                  <Building2 className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Industry:</span>
                  <span className="font-medium">{company.industry}</span>
                </div>
              )}
              {company.company_size && (
                <div className="flex items-center gap-2 text-sm">
                  <Users className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Size:</span>
                  <span className="font-medium">{company.company_size}</span>
                </div>
              )}
              {company.location && (
                <div className="flex items-center gap-2 text-sm">
                  <MapPin className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Location:</span>
                  <span className="font-medium">{company.location}</span>
                </div>
              )}
              {company.funding_stage && (
                <div className="flex items-center gap-2 text-sm">
                  <DollarSign className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Stage:</span>
                  <span className="font-medium">{company.funding_stage}</span>
                </div>
              )}
              {company.funding_total && (
                <div className="flex items-center gap-2 text-sm">
                  <DollarSign className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Funding:</span>
                  <span className="font-medium">
                    {formatCurrency(company.funding_total)}
                  </span>
                </div>
              )}
              {company.revenue && (
                <div className="flex items-center gap-2 text-sm">
                  <DollarSign className="h-4 w-4 text-muted-foreground" />
                  <span className="text-muted-foreground">Revenue:</span>
                  <span className="font-medium">
                    {formatCurrency(company.revenue)}
                  </span>
                </div>
              )}
            </div>

            {/* Description */}
            {company.description && (
              <div>
                <h4 className="text-sm font-medium mb-2">About</h4>
                <p className="text-sm text-muted-foreground leading-relaxed">
                  {company.description}
                </p>
              </div>
            )}

            {/* Technologies */}
            {company.technologies && company.technologies.length > 0 && (
              <div>
                <h4 className="text-sm font-medium mb-2">Technologies</h4>
                <div className="flex flex-wrap gap-1.5">
                  {company.technologies.slice(0, 12).map((tech) => (
                    <Badge key={tech} variant="outline" className="text-xs">
                      {tech}
                    </Badge>
                  ))}
                  {company.technologies.length > 12 && (
                    <Badge variant="outline" className="text-xs">
                      +{company.technologies.length - 12} more
                    </Badge>
                  )}
                </div>
              </div>
            )}

            {/* Jobs Section */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <h4 className="text-sm font-medium flex items-center gap-2">
                  <Briefcase className="h-4 w-4" />
                  Open Positions
                  {jobs.length > 0 && (
                    <Badge variant="secondary" className="ml-1">
                      {jobs.length}
                    </Badge>
                  )}
                </h4>
              </div>

              {jobs.length === 0 ? (
                <p className="text-sm text-muted-foreground py-4 text-center bg-muted/30 rounded-lg">
                  No jobs discovered yet
                </p>
              ) : (
                <div className="space-y-2">
                  {visibleJobs.map((job) => (
                    <a
                      key={job.id}
                      href={job.application_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="block p-3 rounded-lg bg-muted/30 hover:bg-muted/50 transition-colors group"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex-1 min-w-0">
                          <div className="font-medium text-sm group-hover:text-primary transition-colors flex items-center gap-1">
                            {job.title}
                            <ExternalLink className="h-3 w-3 opacity-0 group-hover:opacity-100 transition-opacity" />
                          </div>
                          <div className="flex flex-wrap items-center gap-2 mt-1 text-xs text-muted-foreground">
                            {job.location && (
                              <span className="flex items-center gap-1">
                                <MapPin className="h-3 w-3" />
                                {job.location}
                              </span>
                            )}
                            {job.seniority_level && (
                              <Badge variant="outline" className="text-xs">
                                {job.seniority_level}
                              </Badge>
                            )}
                            {(job.salary_min || job.salary_max) && (
                              <span className="flex items-center gap-1">
                                <DollarSign className="h-3 w-3" />
                                {formatSalary(job.salary_min, job.salary_max)}
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    </a>
                  ))}

                  {jobs.length > 5 && (
                    <button
                      onClick={() => setExpandedJobs(!expandedJobs)}
                      className="w-full py-2 text-sm text-muted-foreground hover:text-foreground flex items-center justify-center gap-1 transition-colors"
                    >
                      {expandedJobs ? (
                        <>
                          Show less <ChevronUp className="h-4 w-4" />
                        </>
                      ) : (
                        <>
                          Show {jobs.length - 5} more jobs{' '}
                          <ChevronDown className="h-4 w-4" />
                        </>
                      )}
                    </button>
                  )}
                </div>
              )}
            </div>

            {/* View Full Profile Link */}
            <div className="pt-2 border-t border-border">
              <a
                href={`https://${companyDomain}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 text-sm text-primary hover:underline"
              >
                <Globe className="h-4 w-4" />
                Visit company website
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}
