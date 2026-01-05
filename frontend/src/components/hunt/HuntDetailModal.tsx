import { X, Briefcase, User, MapPin, Calendar, ExternalLink, Mail, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { TrackButton } from '@/components/shared/TrackButton';
import type { Job } from '@/types/company';
import type { JobStatus, ContactStatus } from '@/components/shared/StatusBadge';

interface Contact {
  id: string;
  name: string;
  title?: string;
  email?: string;
  linkedin_url?: string;
}

interface HuntDetailModalProps {
  type: 'job' | 'contact';
  matchReason: string;
  // Job props
  job?: Job;
  jobStatus?: JobStatus | null;
  onTrackJob?: (status: JobStatus) => Promise<void>;
  onUpdateJobStatus?: (status: JobStatus) => Promise<void>;
  onUntrackJob?: () => Promise<void>;
  // Contact props
  contact?: Contact;
  contactStatus?: ContactStatus | null;
  onTrackContact?: (status: ContactStatus) => Promise<void>;
  onUpdateContactStatus?: (status: ContactStatus) => Promise<void>;
  onUntrackContact?: () => Promise<void>;
  // Common
  onClose: () => void;
}

export function HuntDetailModal({
  type,
  matchReason,
  job,
  jobStatus,
  onTrackJob,
  onUpdateJobStatus,
  onUntrackJob,
  contact,
  contactStatus,
  onTrackContact,
  onUpdateContactStatus,
  onUntrackContact,
  onClose,
}: HuntDetailModalProps) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/50"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative bg-surface border border-border rounded-lg shadow-xl max-w-lg w-full mx-4 max-h-[80vh] flex flex-col overflow-visible">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-border shrink-0">
          <div className="flex items-center gap-2">
            {type === 'job' ? (
              <Briefcase className="h-5 w-5 text-accent" />
            ) : (
              <User className="h-5 w-5 text-accent" />
            )}
            <h2 className="text-lg font-medium text-primary">
              {type === 'job' ? 'Job Details' : 'Contact Details'}
            </h2>
          </div>
          <Button variant="ghost" size="icon" onClick={onClose}>
            <X className="h-4 w-4" />
          </Button>
        </div>

        {/* Content - scrollable */}
        <div className="p-4 space-y-4 overflow-y-auto flex-1">
          {/* AI Match Reason */}
          <Card className="p-3 bg-accent/5 border-accent/20">
            <div className="flex items-start gap-2">
              <Sparkles className="h-4 w-4 text-accent mt-0.5 shrink-0" />
              <div>
                <p className="text-xs font-medium text-accent mb-1">Why this match</p>
                <p className="text-sm text-primary">{matchReason}</p>
              </div>
            </div>
          </Card>

          {/* Job Details */}
          {type === 'job' && job && (
            <div className="space-y-4">
              <div>
                <h3 className="text-lg font-medium text-primary">{job.title}</h3>
                <div className="flex flex-wrap items-center gap-3 mt-2 text-sm text-secondary">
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
              </div>

              {/* Enriched job details */}
              {job.job_details && (
                <>
                  {/* Salary */}
                  {job.job_details.salary && (job.job_details.salary.min || job.job_details.salary.max) && (
                    <div className="flex items-center gap-2 p-2 rounded-lg bg-green-500/10">
                      <span className="text-xs text-muted">Salary:</span>
                      <span className="text-sm font-medium text-primary">
                        {formatSalary(job.job_details.salary)}
                      </span>
                    </div>
                  )}

                  {/* Requirements */}
                  {job.job_details.requirements && job.job_details.requirements.length > 0 && (
                    <div>
                      <h4 className="text-sm font-medium mb-2">Requirements</h4>
                      <ul className="text-sm text-secondary space-y-1">
                        {job.job_details.requirements.slice(0, 5).map((req, idx) => (
                          <li key={idx} className="flex items-start gap-2">
                            <span className="text-accent mt-0.5">•</span>
                            <span>{req}</span>
                          </li>
                        ))}
                        {job.job_details.requirements.length > 5 && (
                          <li className="text-muted">
                            +{job.job_details.requirements.length - 5} more
                          </li>
                        )}
                      </ul>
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
                </>
              )}

            </div>
          )}

          {/* Contact Details */}
          {type === 'contact' && contact && (
            <div className="space-y-4">
              <div>
                <h3 className="text-lg font-medium text-primary">{contact.name}</h3>
                {contact.title && (
                  <p className="text-sm text-secondary mt-1">{contact.title}</p>
                )}
              </div>

              {/* Contact info */}
              <div className="space-y-2">
                {contact.email && (
                  <a
                    href={`mailto:${contact.email}`}
                    className="flex items-center gap-2 text-sm text-accent hover:text-accent-hover transition-colors"
                  >
                    <Mail className="h-4 w-4" />
                    {contact.email}
                  </a>
                )}
                {contact.linkedin_url && (
                  <a
                    href={contact.linkedin_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-2 text-sm text-accent hover:text-accent-hover transition-colors"
                  >
                    <ExternalLink className="h-4 w-4" />
                    View LinkedIn Profile
                  </a>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Footer - fixed, not scrollable, with overflow visible for dropdown */}
        <div className="p-4 border-t border-border shrink-0 overflow-visible">
          <div className="flex items-center gap-3 relative">
            {type === 'job' && onTrackJob && onUpdateJobStatus && onUntrackJob && (
              <TrackButton
                currentStatus={jobStatus ?? null}
                type="job"
                onTrack={(s) => onTrackJob(s as JobStatus)}
                onUpdateStatus={(s) => onUpdateJobStatus(s as JobStatus)}
                onUntrack={onUntrackJob}
                openUpward
              />
            )}
            {type === 'contact' && onTrackContact && onUpdateContactStatus && onUntrackContact && (
              <TrackButton
                currentStatus={contactStatus ?? null}
                type="contact"
                onTrack={(s) => onTrackContact(s as ContactStatus)}
                onUpdateStatus={(s) => onUpdateContactStatus(s as ContactStatus)}
                onUntrack={onUntrackContact}
                openUpward
              />
            )}
            {type === 'job' && job?.application_url && (
              <a
                href={job.application_url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1 text-sm text-accent hover:text-accent-hover transition-colors"
              >
                <ExternalLink className="h-4 w-4" />
                View Job Posting
              </a>
            )}
          </div>
        </div>
      </div>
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
  return date.toLocaleDateString();
}

function formatSalary(salary: { min?: number; max?: number }): string {
  const formatCurrency = (amount: number) => {
    if (amount >= 1_000_000) return `$${(amount / 1_000_000).toFixed(1)}M`;
    if (amount >= 1_000) return `$${Math.round(amount / 1_000)}K`;
    return `$${amount}`;
  };

  const { min, max } = salary;
  if (min && max) return `${formatCurrency(min)} - ${formatCurrency(max)}`;
  if (min) return `From ${formatCurrency(min)}`;
  if (max) return `Up to ${formatCurrency(max)}`;
  return '';
}
