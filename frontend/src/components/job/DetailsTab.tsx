import {
  MapPin,
  DollarSign,
  Briefcase,
  Clock,
  GraduationCap,
  Users,
  Plane,
  Building2,
  Coins,
  FileCheck,
} from 'lucide-react';
import type { FullTrackedJob, Job } from '@/types';

interface DetailsTabProps {
  job: FullTrackedJob | Job;
}

export function DetailsTab({ job }: DetailsTabProps) {
  const formatSalary = (min?: number, max?: number) => {
    if (!min && !max) return null;
    const format = (n: number) => `$${(n / 1000).toFixed(0)}K`;
    if (min && max) return `${format(min)} - ${format(max)}`;
    if (min) return `${format(min)}+`;
    return `Up to ${format(max!)}`;
  };

  const salary = formatSalary(job.salary_min, job.salary_max);
  const enrichmentSalary =
    job.enrichment?.salary &&
    (job.enrichment.salary.min || job.enrichment.salary.max) &&
    !job.salary_min &&
    !job.salary_max
      ? formatSalary(
          job.enrichment.salary.min ?? undefined,
          job.enrichment.salary.max ?? undefined
        )
      : null;

  const hasEnrichment = job.enrichment_status === 'complete' && job.enrichment;

  return (
    <div className="space-y-6">
      {/* Basic Info Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
        {job.location && (
          <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
            <MapPin className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-xs text-muted mb-1">Location</p>
              <p className="text-sm text-primary">
                {job.location}
                {job.remote_policy === 'remote' && ' (Remote)'}
                {job.remote_policy === 'hybrid' && ' (Hybrid)'}
              </p>
            </div>
          </div>
        )}

        {(salary || enrichmentSalary) && (
          <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
            <DollarSign className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-xs text-muted mb-1">Salary</p>
              <p className="text-sm text-primary">{salary || enrichmentSalary}</p>
            </div>
          </div>
        )}

        {job.employment_type && (
          <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
            <Briefcase className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-xs text-muted mb-1">Type</p>
              <p className="text-sm text-primary">
                {job.employment_type.replace('_', ' ')}
              </p>
            </div>
          </div>
        )}

        {job.seniority && (
          <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
            <Users className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-xs text-muted mb-1">Level</p>
              <p className="text-sm text-primary">{job.seniority}</p>
            </div>
          </div>
        )}

        {job.department && (
          <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
            <Building2 className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-xs text-muted mb-1">Department</p>
              <p className="text-sm text-primary">{job.department}</p>
            </div>
          </div>
        )}

        {job.posted_at && (
          <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
            <Clock className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-xs text-muted mb-1">Posted</p>
              <p className="text-sm text-primary">
                {new Date(job.posted_at).toLocaleDateString('en-US', {
                  month: 'short',
                  day: 'numeric',
                  year: 'numeric',
                })}
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Enrichment Data */}
      {hasEnrichment && (
        <>
          {/* Description */}
          {job.enrichment?.description && (
            <div>
              <h3 className="text-sm font-medium text-primary mb-3">Description</h3>
              <div className="p-4 bg-surface rounded-lg border border-border">
                <p className="text-sm text-secondary whitespace-pre-wrap">
                  {job.enrichment.description}
                </p>
              </div>
            </div>
          )}

          {/* Requirements */}
          {job.enrichment?.requirements && job.enrichment.requirements.length > 0 && (
            <div>
              <h3 className="text-sm font-medium text-primary mb-3">Requirements</h3>
              <div className="p-4 bg-surface rounded-lg border border-border">
                <ul className="list-disc list-inside text-sm text-secondary space-y-1.5">
                  {job.enrichment.requirements.map((req, i) => (
                    <li key={i}>{req}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* Skills */}
          {job.enrichment?.additional_data?.skills &&
            job.enrichment.additional_data.skills.length > 0 && (
              <div>
                <h3 className="text-sm font-medium text-primary mb-3">Skills</h3>
                <div className="flex flex-wrap gap-2">
                  {job.enrichment.additional_data.skills.map((skill, i) => (
                    <span
                      key={i}
                      className="px-3 py-1 text-sm bg-accent/10 text-accent rounded-full"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>
            )}

          {/* Benefits */}
          {job.enrichment?.additional_data?.benefits &&
            job.enrichment.additional_data.benefits.length > 0 && (
              <div>
                <h3 className="text-sm font-medium text-primary mb-3">Benefits</h3>
                <div className="p-4 bg-surface rounded-lg border border-border">
                  <ul className="list-disc list-inside text-sm text-secondary space-y-1.5">
                    {job.enrichment.additional_data.benefits.map((benefit, i) => (
                      <li key={i}>{benefit}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

          {/* Additional Details Grid */}
          {(job.enrichment?.experience_years ||
            job.enrichment?.additional_data?.education ||
            job.enrichment?.additional_data?.equity ||
            job.enrichment?.additional_data?.visa_sponsorship !== undefined ||
            job.enrichment?.additional_data?.team_size ||
            job.enrichment?.additional_data?.travel ||
            job.enrichment?.additional_data?.reports_to) && (
            <div>
              <h3 className="text-sm font-medium text-primary mb-3">
                Additional Details
              </h3>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
                {job.enrichment?.experience_years && (
                  <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
                    <Clock className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs text-muted mb-1">Experience</p>
                      <p className="text-sm text-primary">
                        {job.enrichment.experience_years.min &&
                        job.enrichment.experience_years.max
                          ? `${job.enrichment.experience_years.min}-${job.enrichment.experience_years.max} years`
                          : job.enrichment.experience_years.min
                            ? `${job.enrichment.experience_years.min}+ years`
                            : `Up to ${job.enrichment.experience_years.max} years`}
                      </p>
                    </div>
                  </div>
                )}

                {job.enrichment?.additional_data?.education && (
                  <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
                    <GraduationCap className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs text-muted mb-1">Education</p>
                      <p className="text-sm text-primary">
                        {job.enrichment.additional_data.education}
                      </p>
                    </div>
                  </div>
                )}

                {job.enrichment?.additional_data?.equity !== undefined && (
                  <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
                    <Coins className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs text-muted mb-1">Equity</p>
                      <p className="text-sm text-primary">
                        {typeof job.enrichment.additional_data.equity === 'boolean'
                          ? job.enrichment.additional_data.equity
                            ? 'Yes'
                            : 'No'
                          : job.enrichment.additional_data.equity}
                      </p>
                    </div>
                  </div>
                )}

                {job.enrichment?.additional_data?.visa_sponsorship !== undefined && (
                  <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
                    <FileCheck className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs text-muted mb-1">Visa Sponsorship</p>
                      <p className="text-sm text-primary">
                        {job.enrichment.additional_data.visa_sponsorship ? 'Yes' : 'No'}
                      </p>
                    </div>
                  </div>
                )}

                {job.enrichment?.additional_data?.team_size && (
                  <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
                    <Users className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs text-muted mb-1">Team Size</p>
                      <p className="text-sm text-primary">
                        {job.enrichment.additional_data.team_size}
                      </p>
                    </div>
                  </div>
                )}

                {job.enrichment?.additional_data?.travel && (
                  <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
                    <Plane className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs text-muted mb-1">Travel</p>
                      <p className="text-sm text-primary">
                        {job.enrichment.additional_data.travel}
                      </p>
                    </div>
                  </div>
                )}

                {job.enrichment?.additional_data?.reports_to && (
                  <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
                    <Users className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs text-muted mb-1">Reports To</p>
                      <p className="text-sm text-primary">
                        {job.enrichment.additional_data.reports_to}
                      </p>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {/* No enrichment message */}
      {!hasEnrichment && job.enrichment_status !== 'processing' && (
        <div className="text-center py-8 bg-surface rounded-lg border border-border">
          <p className="text-secondary text-sm">
            No detailed job information available.
          </p>
          <p className="text-muted text-xs mt-1">
            Enrich this job from the company page to get more details.
          </p>
        </div>
      )}

      {job.enrichment_status === 'processing' && (
        <div className="text-center py-8 bg-surface rounded-lg border border-border">
          <p className="text-secondary text-sm">Fetching job details...</p>
        </div>
      )}
    </div>
  );
}
