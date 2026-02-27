import { useState, useCallback, useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  Rocket,
  Briefcase,
  Newspaper,
  ChevronDown,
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
  onTrackCompany?: (companyId: string) => void;
}

function SignalCard({ signal, onTrackCompany }: SignalCardProps) {
  const config = signalConfig[signal.type];
  const Icon = config.icon;

  return (
    <div className="rounded-lg border border-border bg-surface p-3">
      <div className="flex items-start gap-3">
        {/* Company logo */}
        {signal.logo_url ? (
          <img
            src={signal.logo_url}
            alt={signal.company_name}
            className="w-10 h-10 rounded object-contain bg-white shrink-0"
          />
        ) : (
          <div className="w-10 h-10 rounded bg-accent/20 flex items-center justify-center shrink-0">
            <span className="text-sm font-medium text-accent">
              {signal.company_name.slice(0, 2).toUpperCase()}
            </span>
          </div>
        )}

        <div className="flex-1 min-w-0">
          {/* Company name and date */}
          <div className="flex items-center gap-2">
            <p className="text-sm text-foreground font-medium">{signal.company_name}</p>
            {signal.isTracked && (
              <span className="text-xs text-muted-foreground">(Tracked)</span>
            )}
            <div className={cn('p-1 rounded shrink-0 ml-auto', config.bgColor, config.textColor)}>
              <Icon className="h-3.5 w-3.5" />
            </div>
            <span className="text-xs text-muted-foreground">{formatSignalDate(signal.date)}</span>
          </div>

          {/* Title */}
          <p className="text-sm text-muted-foreground mt-0.5">{signal.title}</p>

          {/* Funding extras */}
          {signal.type === 'funding' && signal.data && (
            <div className="flex items-center gap-2 mt-1.5 flex-wrap">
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
            <div className="flex items-center gap-2 mt-1.5 flex-wrap">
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

          {/* Action buttons - always visible */}
          <div className="flex items-center gap-3 mt-2">
            {signal.company_id && (
              signal.isTracked ? (
                <Link
                  to={`/companies/${signal.company_id}`}
                  className="text-xs text-accent hover:text-accent-hover flex items-center gap-1 transition-colors"
                >
                  <Eye className="h-3.5 w-3.5" />
                  View company
                </Link>
              ) : (
                <button
                  className="text-xs text-accent hover:text-accent-hover flex items-center gap-1 transition-colors"
                  onClick={() => onTrackCompany?.(signal.company_id!)}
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
                className="text-xs text-muted-foreground hover:text-foreground flex items-center gap-1 transition-colors"
              >
                Read more
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </div>
      </div>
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

  // Fetch signals with server-side filtering
  const {
    signals,
    isLoading,
    isLoadingMore,
    error,
    hasMore,
    totalCount,
    loadMore,
    refetch,
  } = useSignals({
    days: 30,
    limit: 50,
    signalType: activeFilter,
    source: sourceFilter !== 'all' ? sourceFilter : undefined,
  });

  // Calculate counts from totalCount (approximate for current filter)
  const counts = useMemo(() => {
    // We only know the count for the current filter from the server
    // For tab counts, we show the totalCount on the active tab
    const result = { all: 0, hiring: 0, funding: 0, news: 0 };
    result[activeFilter] = totalCount;
    // Count loaded signals for other tabs (approximate)
    signals.forEach((signal) => {
      if (signal.type !== activeFilter) {
        result[signal.type]++;
      }
    });
    if (activeFilter === 'all') {
      result.all = totalCount;
      // Update type counts from loaded signals
      signals.forEach((signal) => {
        result[signal.type]++;
      });
    }
    return result;
  }, [signals, totalCount, activeFilter]);

  // Client-side search filtering (instant feedback)
  const filteredSignals = useMemo(() => {
    if (!searchQuery.trim()) {
      return signals;
    }
    const query = searchQuery.toLowerCase();
    return signals.filter(
      (signal) =>
        signal.company_name.toLowerCase().includes(query) ||
        signal.title.toLowerCase().includes(query)
    );
  }, [signals, searchQuery]);

  // Group displayed signals by date
  const groupedSignals = useMemo(() => groupSignalsByDate(filteredSignals), [filteredSignals]);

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

  const handleLoadMore = useCallback(async () => {
    await loadMore();
  }, [loadMore]);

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
      ) : filteredSignals.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-12 text-center">
          <p className="text-muted-foreground text-sm">No signals found</p>
          {(searchQuery || activeFilter !== 'all' || sourceFilter !== 'all') && (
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
                    onTrackCompany={handleTrackCompany}
                  />
                ))}
              </div>
            </div>
          ))}

          {/* Load more button */}
          {hasMore && !searchQuery.trim() && (
            <div className="flex justify-center pt-4">
              <button
                onClick={handleLoadMore}
                disabled={isLoadingMore}
                className="px-4 py-2 text-sm font-medium text-muted-foreground hover:text-foreground border border-border rounded-lg hover:bg-surface transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
              >
                {isLoadingMore ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Loading...
                  </>
                ) : (
                  `Load more (${totalCount - signals.length} remaining)`
                )}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
