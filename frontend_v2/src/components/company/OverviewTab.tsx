import { Link } from 'react-router-dom';
import { Briefcase, MessageSquare, Search, TrendingUp, Newspaper, ChevronRight, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui';
import { mockTrackedJobs } from '@/mocks/jobs';
import { mockTrackedContacts, mockResearch } from '@/mocks/contacts';
import { mockSignals, mockCompanyNews } from '@/mocks';
import type { TrackedCompany } from '@/types';

interface OverviewTabProps {
  company: TrackedCompany;
  companyId: string;
}

export function OverviewTab({ company, companyId }: OverviewTabProps) {
  // Get saved jobs for this company
  const savedJobs = mockTrackedJobs.filter(
    (j) => j.company_id === companyId && j.tracking?.status === 'saved'
  ).slice(0, 3);

  // Get enrolled contacts for this company
  const enrolledContacts = mockTrackedContacts.filter(
    (c) => c.company_id === companyId && c.tracking?.is_enrolled
  ).slice(0, 2);

  // Get recent signals for this company
  const companySignals = mockSignals.filter(
    (s) => s.company_id === companyId
  ).slice(0, 3);

  // Get research data
  const research = mockResearch[companyId];

  // Get company news
  const companyNews = mockCompanyNews[companyId] || [];

  return (
    <div className="space-y-6">
      {/* Company Description */}
      {company.description && (
        <div className="rounded-lg border border-border bg-surface p-5">
          <p className="text-sm text-secondary leading-relaxed">
            {company.description}
          </p>
        </div>
      )}

      {/* Activity Summary with details */}
      <div className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Your Activity
        </h3>
        <div className="grid grid-cols-3 gap-4">
          {/* Jobs Saved */}
          <Link
            to={`/company/${companyId}?tab=jobs`}
            className="group text-center p-4 rounded-lg bg-elevated hover:bg-elevated-hover transition-colors"
          >
            <p className="text-2xl font-semibold text-primary">
              {company.stats.jobs_saved}
            </p>
            <p className="text-sm text-secondary">jobs saved</p>
            {savedJobs.length > 0 && (
              <div className="mt-3 pt-3 border-t border-border text-left">
                {savedJobs.map((job) => (
                  <p key={job.id} className="text-xs text-muted truncate">
                    {job.title}
                  </p>
                ))}
              </div>
            )}
          </Link>

          {/* Contacts Enrolled */}
          <Link
            to={`/company/${companyId}?tab=contacts`}
            className="group text-center p-4 rounded-lg bg-elevated hover:bg-elevated-hover transition-colors"
          >
            <p className="text-2xl font-semibold text-primary">
              {company.stats.contacts_enrolled}
            </p>
            <p className="text-sm text-secondary">enrolled</p>
            {enrolledContacts.length > 0 && (
              <div className="mt-3 pt-3 border-t border-border text-left">
                {enrolledContacts.map((contact) => (
                  <p key={contact.id} className="text-xs text-muted truncate">
                    {contact.first_name} {contact.last_name}
                  </p>
                ))}
              </div>
            )}
          </Link>

          {/* Drafts Ready */}
          <Link
            to={`/company/${companyId}?tab=outreach`}
            className="group text-center p-4 rounded-lg bg-elevated hover:bg-elevated-hover transition-colors"
          >
            <p className="text-2xl font-semibold text-primary">
              {company.stats.drafts_pending}
            </p>
            <p className="text-sm text-secondary">drafts ready</p>
            {company.stats.drafts_pending > 0 && (
              <div className="mt-3 pt-3 border-t border-border">
                <span className="text-xs text-accent">Review now</span>
              </div>
            )}
          </Link>
        </div>
      </div>

      {/* Recent News / Signals */}
      {companySignals.length > 0 && (
        <div className="rounded-lg border border-border bg-surface p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium text-secondary uppercase tracking-wide">
              Recent Signals
            </h3>
          </div>
          <div className="space-y-3">
            {companySignals.map((signal) => (
              <div key={signal.id} className="flex items-start gap-3">
                <div className="mt-0.5">
                  {signal.type === 'funding' && (
                    <TrendingUp className="h-4 w-4 text-green-500" />
                  )}
                  {signal.type === 'hiring' && (
                    <Briefcase className="h-4 w-4 text-blue-500" />
                  )}
                  {signal.type === 'news' && (
                    <Newspaper className="h-4 w-4 text-amber-500" />
                  )}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-primary">{signal.title}</p>
                  {signal.description && (
                    <p className="text-xs text-muted mt-0.5">{signal.description}</p>
                  )}
                  {signal.insight && (
                    <p className="text-xs text-accent mt-1">{signal.insight}</p>
                  )}
                </div>
                <span className="text-xs text-muted shrink-0">
                  {new Date(signal.date).toLocaleDateString('en-US', {
                    month: 'short',
                    day: 'numeric',
                  })}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Company News */}
      {companyNews.length > 0 && (
        <div className="rounded-lg border border-border bg-surface p-5">
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
            Recent News
          </h3>
          <div className="space-y-4">
            {companyNews.map((article) => (
              <div key={article.id} className="group">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex-1 min-w-0">
                    <a
                      href={article.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-sm text-primary font-medium hover:text-accent transition-colors inline-flex items-center gap-1.5"
                    >
                      {article.title}
                      <ExternalLink className="h-3 w-3 opacity-0 group-hover:opacity-100 transition-opacity" />
                    </a>
                    <p className="text-xs text-muted mt-1">
                      {article.source} · {new Date(article.published_at).toLocaleDateString('en-US', {
                        month: 'short',
                        day: 'numeric',
                        year: 'numeric',
                      })}
                    </p>
                  </div>
                </div>
                <p className="text-sm text-secondary mt-2 leading-relaxed">
                  {article.tldr}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Research Preview */}
      {research && (
        <div className="rounded-lg border border-accent/20 bg-accent/5 p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-medium text-primary">Research Highlights</h3>
            <Link
              to={`/company/${companyId}?tab=research`}
              className="text-xs text-accent hover:text-accent-hover flex items-center gap-1"
            >
              View full report
              <ChevronRight className="h-3 w-3" />
            </Link>
          </div>
          <p className="text-sm text-secondary mb-3">{research.executive_summary}</p>
          {research.key_facts.key_customers.length > 0 && (
            <div className="flex items-center gap-2 text-xs text-muted">
              <span>Key customers:</span>
              <span className="text-secondary">
                {research.key_facts.key_customers.slice(0, 3).join(', ')}
              </span>
            </div>
          )}
        </div>
      )}

      {/* Quick Actions */}
      <div className="flex items-center gap-3">
        <Button variant="secondary">
          <Briefcase className="h-4 w-4 mr-2" />
          Find Jobs
        </Button>
        <Button variant="secondary">
          <MessageSquare className="h-4 w-4 mr-2" />
          Find Contacts
        </Button>
        <Button variant="secondary">
          <Search className="h-4 w-4 mr-2" />
          Research with Claude
        </Button>
      </div>
    </div>
  );
}
