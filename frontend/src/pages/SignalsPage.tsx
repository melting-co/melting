import { useState, useCallback, useMemo } from 'react';
import {
  Search,
  Loader2,
  AlertCircle,
  MessageCircle,
  X,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import {
  useSignals,
  useTrackCompany,
  useSourceStats,
  type SignalTypeFilter,
} from '@/hooks';
import {
  SignalCard,
  SourceCard,
  DailyActivityTracker,
  SOURCE_CONFIGS,
  normalizeSourceKey,
} from '@/components/signals';
import type { SourceStat } from '@/hooks';

const FILTER_TABS: { key: SignalTypeFilter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'hiring', label: 'Hiring' },
  { key: 'funding', label: 'Funding' },
  { key: 'news', label: 'News' },
];

/**
 * Aggregate source stats by normalized key (e.g. all builtin_* -> builtin).
 */
function aggregateSourceStats(stats: SourceStat[]) {
  const map = new Map<string, { total: number; newCount: number; matchCount: number }>();

  for (const stat of stats) {
    const key = normalizeSourceKey(stat.source);
    const existing = map.get(key) ?? { total: 0, newCount: 0, matchCount: 0 };
    existing.total += stat.total;
    existing.newCount += stat.new_count;
    existing.matchCount += stat.match_count;
    map.set(key, existing);
  }

  return map;
}

export function SignalsPage() {
  const { trackCompany } = useTrackCompany();
  const { stats: sourceStats } = useSourceStats(30);

  const [activeFilter, setActiveFilter] = useState<SignalTypeFilter>('all');
  const [selectedSource, setSelectedSource] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [sourceHintDismissed, setSourceHintDismissed] = useState(
    () => localStorage.getItem('signals_source_hint_dismissed') === 'true'
  );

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
    source: selectedSource ?? undefined,
  });

  const counts = useMemo(() => {
    const result: Record<string, number | null> = { all: null, hiring: null, funding: null, news: null };
    if (activeFilter === 'all') {
      result.all = totalCount;
    } else {
      result[activeFilter] = totalCount;
    }
    return result;
  }, [totalCount, activeFilter]);

  const filteredSignals = useMemo(() => {
    if (!searchQuery.trim()) return signals;
    const query = searchQuery.toLowerCase();
    return signals.filter(
      (signal) =>
        signal.company_name.toLowerCase().includes(query) ||
        signal.title.toLowerCase().includes(query)
    );
  }, [signals, searchQuery]);

  const aggregatedStats = useMemo(() => aggregateSourceStats(sourceStats), [sourceStats]);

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

  const handleSourceClick = useCallback((sourceKey: string) => {
    setSelectedSource((prev) => (prev === sourceKey ? null : sourceKey));
  }, []);

  const handleDismissSourceHint = useCallback(() => {
    setSourceHintDismissed(true);
    localStorage.setItem('signals_source_hint_dismissed', 'true');
  }, []);

  return (
    <div className="min-h-[calc(100vh-64px)] max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
      <div className="flex items-center gap-4 mb-6">
        <h1 className="text-2xl sm:text-3xl font-bold text-foreground">Discover Companies</h1>
      </div>

      <DailyActivityTracker showStreak={false} />

      <div className="flex flex-col gap-4 mb-6">
        <div className="flex items-center gap-2 flex-wrap">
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
                {counts[tab.key] != null && (
                  <span className={cn('ml-1.5', isActive ? 'text-white/70' : 'text-muted-foreground/60')}>
                    {counts[tab.key]}
                  </span>
                )}
              </button>
            );
          })}

          <div className="relative flex-1 max-w-sm ml-auto">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search companies or headlines..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-sm bg-surface border border-border rounded-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-accent/50"
            />
          </div>
        </div>

        {aggregatedStats.size > 0 && (
          <div className="flex items-center gap-2 overflow-x-auto pb-1 -mx-1 px-1">
            <button
              onClick={() => setSelectedSource(null)}
              className={cn(
                'min-w-[80px] px-3 py-2.5 rounded-lg border transition-all cursor-pointer text-left shrink-0',
                selectedSource === null
                  ? 'bg-accent/10 border-accent/30 text-accent'
                  : 'glass-card hover:bg-elevated/30'
              )}
            >
              <p className={cn('text-sm font-medium', selectedSource === null ? 'text-accent' : 'text-foreground')}>
                All
              </p>
            </button>
            {SOURCE_CONFIGS.map((cfg) => {
              const agg = aggregatedStats.get(cfg.key);
              if (!agg) return null;
              return (
                <SourceCard
                  key={cfg.key}
                  source={cfg.key}
                  label={cfg.label}
                  total={agg.total}
                  newCount={agg.newCount}
                  matchCount={agg.matchCount}
                  isSelected={selectedSource === cfg.key}
                  onClick={() => handleSourceClick(cfg.key)}
                  brandColor={cfg.brandColor}
                  bgColor={cfg.bgColor}
                  borderColor={cfg.borderColor}
                />
              );
            })}

            {!sourceHintDismissed && (
              <div className="flex items-center gap-2 px-3 py-2.5 rounded-lg border border-border glass-card shrink-0 min-w-[140px]">
                <MessageCircle className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
                <p className="text-xs text-muted-foreground">
                  Want more sources?{' '}
                  <a
                    href="https://discord.gg/melting"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-accent hover:underline"
                  >
                    Request on Discord
                  </a>
                </p>
                <button
                  onClick={handleDismissSourceHint}
                  className="ml-auto p-0.5 text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            )}
          </div>
        )}
      </div>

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
          {(searchQuery || activeFilter !== 'all' || selectedSource) && (
            <p className="text-muted-foreground text-xs mt-1">
              Try a different search term or filter
            </p>
          )}
        </div>
      ) : (
        <div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filteredSignals.map((signal) => (
              <SignalCard
                key={signal.id}
                signal={signal}
                size="full"
                onTrackCompany={handleTrackCompany}
              />
            ))}
          </div>

          {hasMore && !searchQuery.trim() && (
            <div className="flex justify-center pt-6">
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
