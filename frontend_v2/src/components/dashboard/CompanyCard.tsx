import { useState, useRef, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { MoreHorizontal, Briefcase, Rocket, Newspaper, Building2, UserMinus } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { TrackedCompany, Signal } from '@/types';

interface CompanyCardProps {
  company: TrackedCompany;
  onUntrack?: (companyId: string) => void;
}

/** Activity score badge with fire indicator */
function ActivityScore({ score }: { score: number }) {
  const getScoreDisplay = () => {
    if (score >= 4) return { label: 'Hot', color: 'text-error' };
    if (score >= 2) return { label: score.toString(), color: 'text-warning' };
    return { label: score.toString(), color: 'text-muted' };
  };

  const { label, color } = getScoreDisplay();

  return (
    <div className={cn('flex items-center gap-1 text-sm font-medium', color)}>
      {score >= 4 && <span>🔥</span>}
      <span>{label}</span>
    </div>
  );
}

/** Signal badge showing latest activity */
function SignalBadge({ signal }: { signal: Signal }) {
  const config = {
    hiring: { icon: Briefcase, color: 'bg-success/20 text-success' },
    funding: { icon: Rocket, color: 'bg-warning/20 text-warning' },
    news: { icon: Newspaper, color: 'bg-accent/20 text-accent' },
  };

  const { icon: Icon, color } = config[signal.type];

  return (
    <div className={cn('flex items-center gap-1.5 px-2 py-1 rounded text-xs', color)}>
      <Icon className="h-3 w-3" />
      <span className="truncate max-w-[180px]">{signal.title}</span>
    </div>
  );
}

function formatStats(stats: TrackedCompany['stats']): string {
  const parts: string[] = [];

  if (stats.jobs_saved > 0) {
    parts.push(`${stats.jobs_saved} job${stats.jobs_saved === 1 ? '' : 's'}`);
  }
  if (stats.contacts_enrolled > 0) {
    parts.push(`${stats.contacts_enrolled} contact${stats.contacts_enrolled === 1 ? '' : 's'}`);
  }
  if (stats.drafts_pending > 0) {
    parts.push(`${stats.drafts_pending} draft${stats.drafts_pending === 1 ? '' : 's'}`);
  }

  if (parts.length === 0) {
    return 'No activity yet';
  }

  return parts.join(' · ');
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

          {/* Stats */}
          <p className="text-xs text-muted mt-2">
            {formatStats(company.stats)}
          </p>

          {/* Latest signal badge */}
          {company.latestSignal && (
            <div className="mt-3">
              <SignalBadge signal={company.latestSignal} />
            </div>
          )}
        </div>

        {/* Right side: Activity score and menu */}
        <div className="flex flex-col items-end gap-2">
          <ActivityScore score={company.activityScore} />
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
