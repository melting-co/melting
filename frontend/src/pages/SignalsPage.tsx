import { useState, useCallback, useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  Rocket,
  Briefcase,
  Newspaper,
  ChevronDown,
  ChevronUp,
  Lightbulb,
  User,
  Plus,
  Search,
  Loader2,
  AlertCircle,
  ExternalLink,
  Eye,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { useSignals, useTrackCompany, type SignalTypeFilter } from '@/hooks';
import type { Signal } from '@/types';

const signalConfig = {
  hiring: {
    icon: Briefcase,
    label: 'HIRING',
    bgColor: 'bg-success/10',
    textColor: 'text-success',
    badgeColor: 'bg-success/20 text-success',
  },
  funding: {
    icon: Rocket,
    label: 'FUNDING',
    bgColor: 'bg-warning/10',
    textColor: 'text-warning',
    badgeColor: 'bg-warning/20 text-warning',
  },
  news: {
    icon: Newspaper,
    label: 'NEWS',
    bgColor: 'bg-accent/10',
    textColor: 'text-accent',
    badgeColor: 'bg-accent/20 text-accent',
  },
};

const SOURCES = [
  { key: 'all', label: 'All Sources' },
  { key: 'techcrunch', label: 'TechCrunch' },
  { key: 'yc', label: 'Y Combinator' },
  { key: 'builtin_nyc', label: 'BuiltIn NYC' },
  { key: 'builtin_sf', label: 'BuiltIn SF' },
  { key: 'builtin_chicago', label: 'BuiltIn Chicago' },
  { key: 'builtin_boston', label: 'BuiltIn Boston' },
  { key: 'builtin_la', label: 'BuiltIn LA' },
  { key: 'builtin_austin', label: 'BuiltIn Austin' },
  { key: 'builtin_seattle', label: 'BuiltIn Seattle' },
  { key: 'builtin_colorado', label: 'BuiltIn Colorado' },
  { key: 'a16z', label: 'A16Z' },
  { key: 'venturefizz', label: 'VentureFizz' },
  { key: 'startups_gallery', label: 'Startups Gallery' },
  { key: 'welcometothejungle', label: 'Welcome to the Jungle' },
];

function formatSignalDate(dateStr: string): string {
  // Parse date string as local date (not UTC) to avoid timezone shift
  // "2026-01-18" should be Jan 18 in local time, not Jan 17
  const parts = dateStr.split('-').map(Number);
  const year = parts[0] ?? 0;
  const month = parts[1] ?? 1;
  const day = parts[2] ?? 1;
  const date = new Date(year, month - 1, day); // month is 0-indexed

  const today = new Date();
  today.setHours(0, 0, 0, 0); // normalize to start of day

  const yesterday = new Date(today);
  yesterday.setDate(yesterday.getDate() - 1);

  if (date.toDateString() === today.toDateString()) {
    return 'Today';
  } else if (date.toDateString() === yesterday.toDateString()) {
    return 'Yesterday';
  } else {
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  }
}

function groupSignalsByDate(signals: Signal[]): Record<string, Signal[]> {
  const grouped: Record<string, Signal[]> = {};

  signals.forEach((signal) => {
    const dateKey = formatSignalDate(signal.date);
    if (!grouped[dateKey]) {
      grouped[dateKey] = [];
    }
    grouped[dateKey].push(signal);
  });

  return grouped;
}

interface SignalCardProps {
  signal: Signal;
  isExpanded: boolean;
  onToggle: () => void;
  onTrackCompany?: (companyId: string) => void;
}

function SignalCard({ signal, isExpanded, onToggle, onTrackCompany }: SignalCardProps) {
  const config = signalConfig[signal.type];
  const Icon = config.icon;

  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-surface transition-all duration-200',
        isExpanded && 'bg-elevated'
      )}
    >
      <button
        onClick={onToggle}
        className="w-full p-3 text-left flex items-start gap-3 hover:bg-elevated/50 transition-colors rounded-lg"
      >
        <div className={cn('p-2 rounded-md shrink-0', config.bgColor, config.textColor)}>
          <Icon className="h-4 w-4" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className={cn('text-xs font-medium px-1.5 py-0.5 rounded', config.badgeColor)}>
              {config.label}
            </span>
            {signal.logo_url ? (
              <img
                src={signal.logo_url}
                alt={signal.company_name}
                className="w-6 h-6 rounded object-contain bg-white"
              />
            ) : (
              <div className="w-6 h-6 rounded bg-accent/20 flex items-center justify-center">
                <span className="text-[10px] font-medium text-accent">
                  {signal.company_name.slice(0, 2).toUpperCase()}
                </span>
              </div>
            )}
            <p className="text-sm text-foreground font-medium">{signal.company_name}</p>
            {signal.isTracked && (
              <span className="text-xs text-muted-foreground">Tracked</span>
            )}
            <span className="text-xs text-muted-foreground ml-auto">{formatSignalDate(signal.date)}</span>
          </div>
          <p className="text-sm text-muted-foreground mt-0.5">{signal.title}</p>

          {/* Funding extras */}
          {signal.type === 'funding' && signal.data && (
            <div className="flex items-center gap-2 mt-1 flex-wrap">
              {signal.data.amount && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-warning/20 text-warning font-medium">
                  ${signal.data.amount}
                </span>
              )}
              {signal.data.round && (
                <span className="text-xs text-muted-foreground">{signal.data.round}</span>
              )}
              {signal.data.lead_investor && (
                <span className="text-xs text-muted-foreground">led by {signal.data.lead_investor}</span>
              )}
            </div>
          )}

          {/* Hiring extras */}
          {signal.type === 'hiring' && signal.data && (
            <div className="flex items-center gap-2 mt-1 flex-wrap">
              {signal.data.job_count && signal.data.job_count > 0 && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-success/20 text-success font-medium">
                  {signal.data.job_count} open {signal.data.job_count === 1 ? 'role' : 'roles'}
                </span>
              )}
              {signal.data.yc_batch && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-orange-500/20 text-orange-500 font-medium">
                  YC {signal.data.yc_batch}
                </span>
              )}
              {signal.data.job_titles && signal.data.job_titles.length > 0 && (
                <span className="text-xs text-muted-foreground">
                  {signal.data.job_titles.slice(0, 2).join(', ')}
                  {signal.data.job_titles.length > 2 && ` +${signal.data.job_titles.length - 2} more`}
                </span>
              )}
            </div>
          )}

          {signal.description && (
            <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{signal.description}</p>
          )}
        </div>
        <div className="shrink-0 text-muted-foreground">
          {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </div>
      </button>

      {isExpanded && (
        <div className="px-3 pb-3 space-y-3">
          {(signal.insight || signal.matchingRoles) && (
            <div className="ml-11 space-y-2">
              {signal.matchingRoles && signal.matchingRoles > 0 && (
                <div className="flex items-center gap-2 text-sm">
                  <User className="h-3.5 w-3.5 text-success" />
                  <span className="text-success">{signal.matchingRoles} roles match your profile</span>
                </div>
              )}
              {signal.insight && (
                <div className="flex items-start gap-2 text-sm">
                  <Lightbulb className="h-3.5 w-3.5 text-warning mt-0.5" />
                  <span className="text-muted-foreground">{signal.insight}</span>
                </div>
              )}
            </div>
          )}

          <div className="ml-11 flex items-center gap-3">
            {signal.company_id && (
              signal.isTracked ? (
                <Link
                  to={`/companies/${signal.company_id}`}
                  className="text-sm text-accent hover:text-accent-hover flex items-center gap-1 transition-colors"
                  onClick={(e) => e.stopPropagation()}
                >
                  <Eye className="h-3.5 w-3.5" />
                  View company
                </Link>
              ) : (
                <button
                  className="text-sm text-accent hover:text-accent-hover flex items-center gap-1 transition-colors"
                  onClick={(e) => {
                    e.stopPropagation();
                    onTrackCompany?.(signal.company_id!);
                  }}
                >
                  <Plus className="h-3.5 w-3.5" />
                  Track company
                </button>
              )
            )}
            {signal.url && (
              <a
                href={signal.url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs px-3 py-1.5 rounded-md bg-secondary border border-border text-muted-foreground hover:text-foreground hover:bg-elevated transition-colors inline-flex items-center gap-1.5"
                onClick={(e) => e.stopPropagation()}
              >
                Read more
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

const FILTER_TABS: { key: SignalTypeFilter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'hiring', label: 'Hiring' },
  { key: 'funding', label: 'Funding' },
  { key: 'news', label: 'News' },
];

export function SignalsPage() {
  const { trackCompany } = useTrackCompany();

  const [activeFilter, setActiveFilter] = useState<SignalTypeFilter>('all');
  const [sourceFilter, setSourceFilter] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [displayLimit, setDisplayLimit] = useState(50);

  // Fetch all signals once
  const { signals: allSignals, isLoading, error, refetch } = useSignals({ days: 30, limit: 500 });

  // Calculate counts for each filter tab
  const counts = useMemo(() => {
    const result = { all: 0, hiring: 0, funding: 0, news: 0 };
    allSignals.forEach((signal) => {
      result.all++;
      result[signal.type]++;
    });
    return result;
  }, [allSignals]);

  // Filter signals by type, source, and search query (client-side filtering)
  const filteredSignals = useMemo(() => {
    let filtered = allSignals;

    // Filter by signal type
    if (activeFilter !== 'all') {
      filtered = filtered.filter((signal) => signal.type === activeFilter);
    }

    // Filter by source
    if (sourceFilter !== 'all') {
      filtered = filtered.filter((signal) => signal.source === sourceFilter);
    }

    // Filter by search query
    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      filtered = filtered.filter(
        (signal) =>
          signal.company_name.toLowerCase().includes(query) ||
          signal.title.toLowerCase().includes(query)
      );
    }

    return filtered;
  }, [allSignals, activeFilter, sourceFilter, searchQuery]);

  // Apply display limit for pagination
  const displayedSignals = useMemo(() => {
    return filteredSignals.slice(0, displayLimit);
  }, [filteredSignals, displayLimit]);

  // Group displayed signals by date
  const groupedSignals = useMemo(() => groupSignalsByDate(displayedSignals), [displayedSignals]);

  const handleToggle = useCallback((id: string) => {
    setExpandedId((prev) => (prev === id ? null : id));
  }, []);

  const handleTrackCompany = useCallback(
    async (companyId: string) => {
      try {
        await trackCompany({ companyId });
        await refetch();
      } catch (err) {
        console.error('Failed to track company:', err);
      }
    },
    [trackCompany, refetch]
  );


  const handleLoadMore = useCallback(() => {
    setDisplayLimit((prev) => prev + 50);
  }, []);

  return (
    <div className="min-h-[calc(100vh-64px)] max-w-4xl mx-auto px-6 py-6">
      {/* Header */}
      <div className="flex items-center gap-4 mb-6">
        <h1 className="text-xl font-semibold text-foreground">Hiring & Funding News</h1>
      </div>

      {/* Filters */}
      <div className="flex flex-col gap-4 mb-6">
        {/* Type filter pills */}
        <div className="flex items-center gap-2">
          {FILTER_TABS.map((tab) => {
            const isActive = activeFilter === tab.key;
            return (
              <button
                key={tab.key}
                onClick={() => setActiveFilter(tab.key)}
                className={cn(
                  'px-3 py-1.5 text-sm font-medium rounded-full transition-all cursor-pointer border',
                  isActive
                    ? 'bg-accent text-white border-accent'
                    : 'bg-transparent text-muted-foreground border-border hover:border-foreground/30 hover:text-foreground'
                )}
              >
                {tab.label}
                <span className={cn('ml-1.5', isActive ? 'text-white/70' : 'text-muted-foreground/60')}>
                  {counts[tab.key]}
                </span>
              </button>
            );
          })}
        </div>

        {/* Search and source filter row */}
        <div className="flex items-center gap-3">
          <div className="relative flex-1 max-w-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search companies or headlines..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-sm bg-surface border border-border rounded-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-accent/50"
            />
          </div>

          <div className="relative">
            <select
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value)}
              className={cn(
                'appearance-none pl-3 pr-8 py-2 text-sm rounded-lg cursor-pointer transition-colors',
                'focus:outline-none focus:ring-2 focus:ring-accent/50',
                sourceFilter === 'all'
                  ? 'bg-surface border border-border text-muted-foreground hover:text-foreground hover:border-foreground/30'
                  : 'bg-accent/10 border border-accent/30 text-accent'
              )}
            >
              {SOURCES.map((source) => (
                <option key={source.key} value={source.key}>
                  {source.label}
                </option>
              ))}
            </select>
            <ChevronDown className="absolute right-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground pointer-events-none" />
          </div>
        </div>
      </div>

      {/* Content */}
      {isLoading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      ) : error ? (
        <div className="flex flex-col items-center justify-center py-12 text-center">
          <AlertCircle className="h-8 w-8 text-error mb-2" />
          <p className="text-sm text-muted-foreground">{error}</p>
        </div>
      ) : displayedSignals.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-12 text-center">
          <p className="text-muted-foreground text-sm">No signals found</p>
          {(searchQuery || activeFilter !== 'all') && (
            <p className="text-muted-foreground text-xs mt-1">
              Try a different search term or filter
            </p>
          )}
        </div>
      ) : (
        <div className="space-y-8">
          {Object.entries(groupedSignals).map(([date, dateSignals]) => (
            <div key={date}>
              <p className="text-sm font-medium text-muted-foreground mb-3 sticky top-0 bg-background py-1 z-10">
                {date}
              </p>
              <div className="space-y-3">
                {dateSignals.map((signal) => (
                  <SignalCard
                    key={signal.id}
                    signal={signal}
                    isExpanded={expandedId === signal.id}
                    onToggle={() => handleToggle(signal.id)}
                    onTrackCompany={handleTrackCompany}
                  />
                ))}
              </div>
            </div>
          ))}

          {/* Load more button */}
          {displayedSignals.length < filteredSignals.length && (
            <div className="flex justify-center pt-4">
              <button
                onClick={handleLoadMore}
                className="px-4 py-2 text-sm font-medium text-muted-foreground hover:text-foreground border border-border rounded-lg hover:bg-surface transition-colors"
              >
                Load more ({filteredSignals.length - displayedSignals.length} remaining)
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
