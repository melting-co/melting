import { useState, useRef, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { MoreHorizontal, Briefcase, Users, FileEdit, Flame, UserMinus } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { TrackedCompany } from '@/types';

interface CompanyCardProps {
  company: TrackedCompany;
  onUntrack?: (companyId: string) => void;
}

/** Generate a consistent color for a company based on its name */
function getAvatarColor(name: string): string {
  const colors = [
    'bg-emerald-500/20 text-emerald-400',
    'bg-orange-500/20 text-orange-400',
    'bg-violet-500/20 text-violet-400',
    'bg-sky-500/20 text-sky-400',
    'bg-rose-500/20 text-rose-400',
    'bg-amber-500/20 text-amber-400',
    'bg-teal-500/20 text-teal-400',
    'bg-indigo-500/20 text-indigo-400',
  ];

  // Simple hash based on name
  let hash = 0;
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash);
  }

  return colors[Math.abs(hash) % colors.length] ?? 'bg-slate-500/20 text-slate-400';
}

export function CompanyCard({ company, onUntrack }: CompanyCardProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const isHot = company.activityScore >= 4;
  const avatarColor = getAvatarColor(company.name);
  const initial = company.name.charAt(0).toUpperCase();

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
      className="block glass-card p-4 hover:border-accent/30 transition-all duration-200 group"
    >
      <div className="flex items-start gap-3">
        {/* Logo or colored letter avatar */}
        {company.logo_url ? (
          <div className="flex-shrink-0 w-10 h-10 rounded-lg bg-elevated flex items-center justify-center overflow-hidden">
            <img
              src={company.logo_url}
              alt={company.name}
              className="w-8 h-8 rounded object-contain"
            />
          </div>
        ) : (
          <div className={cn(
            'flex-shrink-0 w-10 h-10 rounded-lg flex items-center justify-center text-sm font-bold',
            avatarColor
          )}>
            {initial}
          </div>
        )}

        <div className="flex-1 min-w-0">
          {/* Header row with name and Hot badge */}
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-medium text-foreground group-hover:text-accent truncate transition-colors">
              {company.name}
            </h3>
            {isHot && (
              <span className="flex items-center gap-0.5 text-[11px] text-hot font-medium">
                <Flame className="w-3 h-3" />
                Hot
              </span>
            )}
          </div>

          {/* Meta info */}
          <p className="text-xs text-muted-foreground mt-0.5">
            {company.industry}
            {company.location && ` · ${company.location.split(',')[0]}`}
          </p>

          {/* Stats with icons */}
          <div className="flex items-center gap-4 mt-3 ml-0">
            <span className="text-xs text-muted-foreground flex items-center gap-1">
              <Briefcase className="w-3 h-3" />
              {company.stats.jobs_saved} {company.stats.jobs_saved === 1 ? 'job' : 'jobs'}
            </span>
            <span className="text-xs text-muted-foreground flex items-center gap-1">
              <Users className="w-3 h-3" />
              {company.stats.contacts_enrolled} {company.stats.contacts_enrolled === 1 ? 'contact' : 'contacts'}
            </span>
            {company.stats.drafts_pending > 0 && (
              <span className="text-xs text-accent flex items-center gap-1">
                <FileEdit className="w-3 h-3" />
                {company.stats.drafts_pending} {company.stats.drafts_pending === 1 ? 'draft' : 'drafts'}
              </span>
            )}
          </div>
        </div>

        {/* Right side: menu */}
        <div className="relative" ref={menuRef}>
          <button
            className={cn(
              'p-1.5 rounded-md text-muted-foreground hover:text-foreground hover:bg-elevated transition-all cursor-pointer',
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
            <div className="absolute right-0 top-full mt-1 w-36 rounded-md border border-border bg-card shadow-lg z-50">
              <button
                className="flex w-full items-center gap-2 px-3 py-2 text-sm text-hot hover:bg-elevated transition-colors rounded-md cursor-pointer"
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
    </Link>
  );
}

export function CompanyCardSkeleton() {
  return (
    <div className="glass-card p-4">
      <div className="flex items-start gap-3">
        {/* Avatar placeholder */}
        <div className="flex-shrink-0 w-10 h-10 bg-elevated rounded-lg animate-pulse" />
        <div className="flex-1">
          <div className="h-5 w-32 bg-elevated rounded animate-pulse" />
          <div className="h-4 w-48 bg-elevated rounded animate-pulse mt-2" />
          <div className="h-3 w-40 bg-elevated rounded animate-pulse mt-3" />
        </div>
      </div>
    </div>
  );
}
