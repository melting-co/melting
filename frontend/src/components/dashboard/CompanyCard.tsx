import { useState, useRef, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { MoreHorizontal, Building2, UserMinus } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { TrackedCompany } from '@/types';

interface CompanyCardProps {
  company: TrackedCompany;
  onUntrack?: (companyId: string) => void;
}

/** Activity indicator - only shows fire emoji for hot companies */
function ActivityIndicator({ score }: { score: number }) {
  // Only show indicator for high-activity companies
  if (score < 4) return null;

  return (
    <div className="flex items-center gap-1 text-sm font-medium text-error">
      <span>🔥</span>
      <span>Hot</span>
    </div>
  );
}

/** Stats row showing jobs and contacts as labeled values */
function StatsRow({ stats }: { stats: TrackedCompany['stats'] }) {
  const hasStats = stats.jobs_saved > 0 || stats.contacts_enrolled > 0;

  if (!hasStats) {
    return <p className="text-xs text-muted">No activity yet</p>;
  }

  return (
    <div className="flex items-center gap-4 text-xs">
      {stats.jobs_saved > 0 && (
        <div className="flex items-center gap-1.5">
          <span className="text-muted">Jobs</span>
          <span className="text-secondary font-medium">{stats.jobs_saved}</span>
        </div>
      )}
      {stats.contacts_enrolled > 0 && (
        <div className="flex items-center gap-1.5">
          <span className="text-muted">Contacts</span>
          <span className="text-secondary font-medium">{stats.contacts_enrolled}</span>
        </div>
      )}
    </div>
  );
}

/** Drafts indicator - shown when there are pending drafts */
function DraftsIndicator({ count }: { count: number }) {
  if (count === 0) return null;

  return (
    <div className="flex items-center gap-1.5 text-xs text-accent">
      <div className="flex gap-0.5">
        {Array.from({ length: Math.min(count, 3) }).map((_, i) => (
          <div key={i} className="w-1.5 h-1.5 rounded-full bg-accent" />
        ))}
      </div>
      <span>{count} {count === 1 ? 'draft' : 'drafts'} ready</span>
    </div>
  );
}

export function CompanyCard({ company, onUntrack }: CompanyCardProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  // Close menu on click outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    }

    if (menuOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [menuOpen]);

  return (
    <Link
      to={`/companies/${company.id}`}
      className="block rounded-lg border border-border bg-surface p-4 hover:bg-elevated hover:border-border/80 transition-all duration-200 group"
    >
      <div className="flex items-start gap-3">
        {/* Logo */}
        <div className="flex-shrink-0 w-10 h-10 rounded-lg bg-elevated flex items-center justify-center">
          {company.logo_url ? (
            <img
              src={company.logo_url}
              alt={company.name}
              className="w-8 h-8 rounded object-contain"
            />
          ) : (
            <Building2 className="w-5 h-5 text-secondary" />
          )}
        </div>

        <div className="flex-1 min-w-0">
          {/* Header row */}
          <div className="flex items-center gap-2">
            <h3 className="text-base font-medium text-primary truncate">
              {company.name}
            </h3>
            {company.tracking.priority === 'high' && (
              <span className="text-warning text-sm">★</span>
            )}
          </div>

          {/* Meta info */}
          <p className="text-sm text-secondary mt-0.5">
            {company.industry}
            {company.location && ` · ${company.location.split(',')[0]}`}
          </p>

          {/* Stats row */}
          <div className="mt-2 pt-2 border-t border-border/50 space-y-1.5">
            <StatsRow stats={company.stats} />
            <DraftsIndicator count={company.stats.drafts_pending} />
          </div>
        </div>

        {/* Right side: Activity score and menu */}
        <div className="flex flex-col items-end gap-2">
          <ActivityIndicator score={company.activityScore} />
          <div className="relative" ref={menuRef}>
            <button
              className={cn(
                'p-1.5 rounded-md text-secondary hover:text-primary hover:bg-background transition-all',
                'opacity-0 group-hover:opacity-100',
                menuOpen && 'opacity-100'
              )}
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                setMenuOpen(!menuOpen);
              }}
            >
              <MoreHorizontal className="h-4 w-4" />
            </button>

            {/* Dropdown menu */}
            {menuOpen && (
              <div className="absolute right-0 top-full mt-1 w-36 rounded-md border border-border bg-surface shadow-lg z-50">
                <button
                  className="flex w-full items-center gap-2 px-3 py-2 text-sm text-error hover:bg-elevated transition-colors rounded-md"
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    setMenuOpen(false);
                    onUntrack?.(company.id);
                  }}
                >
                  <UserMinus className="h-4 w-4" />
                  Untrack
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </Link>
  );
}

export function CompanyCardSkeleton() {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start gap-3">
        {/* Logo placeholder */}
        <div className="flex-shrink-0 w-10 h-10 bg-elevated rounded-lg animate-pulse" />
        <div className="flex-1">
          <div className="h-5 w-32 bg-elevated rounded animate-pulse" />
          <div className="h-4 w-48 bg-elevated rounded animate-pulse mt-2" />
          <div className="h-3 w-40 bg-elevated rounded animate-pulse mt-3" />
          <div className="h-6 w-36 bg-elevated rounded animate-pulse mt-3" />
        </div>
        <div className="h-5 w-8 bg-elevated rounded animate-pulse" />
      </div>
    </div>
  );
}
