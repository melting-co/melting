import { Link } from 'react-router-dom';
import { Briefcase, Users, FileEdit, Sparkles } from 'lucide-react';
import type { Company, Job, Contact, PendingDraft } from '@/types';

interface OverviewTabProps {
  company: Company;
  companyId: string;
  jobs?: Job[];
  contacts?: Contact[];
  pendingDrafts?: PendingDraft[];
  onRefreshJobs?: () => void;
  onRefreshContacts?: () => void;
}

export function OverviewTab({ company, companyId, jobs = [], contacts = [], pendingDrafts = [] }: OverviewTabProps) {
  const jobCount = jobs.length;
  const contactCount = contacts.length;
  const draftCount = pendingDrafts.length;

  // Count saved/tracked jobs
  const savedJobCount = jobs.filter(j => j.is_active).length;

  return (
    <div className="space-y-6">
      {/* Activity Summary */}
      <div className="glass-card p-5">
        <h3 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-4">
          Your Activity
        </h3>
        <div className="grid grid-cols-3 gap-3">
          {/* Jobs */}
          <Link
            to={`/companies/${companyId}?tab=jobs`}
            className="group p-3 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors"
          >
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-accent/20 flex items-center justify-center">
                <Briefcase className="w-4 h-4 text-foreground" />
              </div>
              <div>
                <p className="text-lg font-bold text-foreground">{jobCount}</p>
                <p className="text-[11px] text-muted-foreground">jobs found</p>
              </div>
            </div>
          </Link>

          {/* Contacts */}
          <Link
            to={`/companies/${companyId}?tab=contacts`}
            className="group p-3 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors"
          >
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-lg bg-emerald-500/20 flex items-center justify-center">
                <Users className="w-4 h-4 text-emerald-500" />
              </div>
              <div>
                <p className="text-lg font-bold text-foreground">{contactCount}</p>
                <p className="text-[11px] text-muted-foreground">contacts</p>
              </div>
            </div>
          </Link>

          {/* Drafts */}
          <Link
            to={`/companies/${companyId}?tab=outreach`}
            className="group p-3 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors"
          >
            <div className="flex items-center gap-3">
              <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${
                draftCount > 0 ? 'bg-amber-500/20' : 'bg-secondary/50'
              }`}>
                <FileEdit className={`w-4 h-4 ${draftCount > 0 ? 'text-amber-500' : 'text-muted-foreground'}`} />
              </div>
              <div>
                <p className={`text-lg font-bold ${draftCount > 0 ? 'text-amber-500' : 'text-foreground'}`}>
                  {draftCount}
                </p>
                <p className="text-[11px] text-muted-foreground">drafts ready</p>
              </div>
            </div>
          </Link>
        </div>
      </div>

      {/* Quick Stats */}
      {(jobCount > 0 || contactCount > 0) && (
        <div className="glass-card p-5">
          <h3 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-4">
            Quick Stats
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="p-3 rounded-lg bg-secondary/50">
              <p className="text-[11px] text-muted-foreground uppercase tracking-wider">Open Positions</p>
              <p className="text-sm font-bold text-foreground mt-1">{savedJobCount}</p>
            </div>
            <div className="p-3 rounded-lg bg-secondary/50">
              <p className="text-[11px] text-muted-foreground uppercase tracking-wider">Contacts Found</p>
              <p className="text-sm font-bold text-foreground mt-1">{contactCount}</p>
            </div>
            {company.employee_count && (
              <div className="p-3 rounded-lg bg-secondary/50">
                <p className="text-[11px] text-muted-foreground uppercase tracking-wider">Company Size</p>
                <p className="text-sm font-bold text-foreground mt-1">{company.employee_count.toLocaleString()}</p>
              </div>
            )}
            {company.funding_stage && (
              <div className="p-3 rounded-lg bg-secondary/50">
                <p className="text-[11px] text-muted-foreground uppercase tracking-wider">Stage</p>
                <p className="text-sm font-bold text-foreground mt-1">{company.funding_stage}</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* AI Tip */}
      <div className="rounded-lg border border-primary/20 bg-primary/10 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Get the full picture</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            Tell your AI assistant: <span className="text-primary">"Research {company.name} and find people I should reach out to"</span>
            — Melting will generate a research report and identify relevant contacts.
          </p>
        </div>
      </div>
    </div>
  );
}
