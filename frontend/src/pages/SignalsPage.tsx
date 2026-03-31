import { useState, useCallback, useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  Search,
  Loader2,
  AlertCircle,
  MessageCircle,
  X,
  ExternalLink,
  MapPin,
  Briefcase,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import {
  useSignals,
  useTrackCompany,
  useSourceStats,
  useRecommendedJobs,
  type SignalTypeFilter,
} from '@/hooks';
import { useProfile } from '@/hooks/useProfile';
import { scoreJobMatch, MAX_MATCH_CRITERIA } from '@/lib/jobMatching';
import {
  SignalCard,
  SourceCard,
  DailyActivityTracker,
  SOURCE_CONFIGS,
  normalizeSourceKey,
} from '@/components/signals';
import type { SourceStat } from '@/hooks';
import type { Job } from '@/types';

const FILTER_TABS: { key: SignalTypeFilter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'hiring', label: 'Hiring' },
  { key: 'funding', label: 'Funding' },
  { key: 'news', label: 'News' },
];

type ActiveView = 'signals' | 'jobs';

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

function formatSalary(min?: number, max?: number, currency?: string): string | null {
  if (!min && !max) return null;
  const fmt = (n: number) => {
    if (n >= 1000) return `${Math.round(n / 1000)}k`;
    return String(n);
  };
  const cur = currency ?? 'USD';
  if (min && max) return `$${fmt(min)}-$${fmt(max)} ${cur}`;
  if (max) return `Up to $${fmt(max)} ${cur}`;
  return `From $${fmt(min!)} ${cur}`;
}

function formatPostedDate(postedAt?: string): string | null {
  if (!postedAt) return null;
  const date = new Date(postedAt);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays}d ago`;
  if (diffDays < 30) return `${Math.floor(diffDays / 7)}w ago`;
  return `${Math.floor(diffDays / 30)}mo ago`;
}

function JobCard({ job, matchScore }: { job: Job; matchScore: number }) {
  const salary = formatSalary(job.salary_min, job.salary_max, job.salary_currency);
  const posted = formatPostedDate(job.posted_at);

  return (
    <div className="glass-card rounded-lg border border-border p-4 hover:bg-elevated/30 transition-colors">
      <div className="flex items-start gap-3">
        {job.company?.name && (
          <div className="shrink-0 w-8 h-8 rounded-md bg-surface border border-border flex items-center justify-center overflow-hidden">
            <span className="text-xs font-semibold text-muted-foreground">
              {job.company.name.charAt(0).toUpperCase()}
            </span>
          </div>
        )}

        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <h3 className="text-sm font-medium text-foreground truncate">{job.title}</h3>
              {job.company && (
                <Link
                  to={`/companies/${job.company_id}`}
                  className="text-xs text-muted-foreground hover:text-accent transition-colors"
                >
                  {job.company.name}
                </Link>
              )}
            </div>

            <div className="flex items-center gap-2 shrink-0">
              {matchScore > 0 && (
                <span className="inline-flex items-center px-1.5 py-0.5 rounded text-xs font-medium bg-violet-500/15 text-violet-400 border border-violet-500/20">
                  {matchScore}/{MAX_MATCH_CRITERIA}
                </span>
              )}
              <a
                href={job.application_url}
                target="_blank"
                rel="noopener noreferrer"
                className="p-1 text-muted-foreground hover:text-accent transition-colors"
              >
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
          </div>

          <div className="flex items-center gap-3 mt-1.5 flex-wrap">
            {job.department && (
              <span className="flex items-center gap-1 text-xs text-muted-foreground">
                <Briefcase className="h-3 w-3" />
                {job.department}
              </span>
            )}
            {job.location && (
              <span className="flex items-center gap-1 text-xs text-muted-foreground">
                <MapPin className="h-3 w-3" />
                {job.location}
              </span>
            )}
            {job.remote_policy && (
              <span className={cn(
                'text-xs px-1.5 py-0.5 rounded-full border',
                job.remote_policy === 'remote'
                  ? 'bg-green-500/10 text-green-400 border-green-500/20'
                  : job.remote_policy === 'hybrid'
                    ? 'bg-blue-500/10 text-blue-400 border-blue-500/20'
                    : 'bg-orange-500/10 text-orange-400 border-orange-500/20'
              )}>
                {job.remote_policy}
              </span>
            )}
            {salary && (
              <span className="text-xs text-muted-foreground">{salary}</span>
            )}
            {posted && (
              <span className="text-xs text-muted-foreground/60">{posted}</span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export function SignalsPage() {
  const { trackCompany } = useTrackCompany();
  const { stats: sourceStats } = useSourceStats(30);
  const { userContext } = useProfile();
  const profile = userContext?.profile;

  const [activeView, setActiveView] = useState<ActiveView>('signals');
  const [activeFilter, setActiveFilter] = useState<SignalTypeFilter>('all');
  const [selectedSource, setSelectedSource] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [jobSearchQuery, setJobSearchQuery] = useState('');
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

  const {
    jobs: recommendedJobs,
    isLoading: isLoadingJobs,
    error: jobsError,
  } = useRecommendedJobs(activeView === 'jobs');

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

  const sortedJobs = useMemo(() => {
    let jobs = recommendedJobs;

    if (jobSearchQuery.trim()) {
      const query = jobSearchQuery.toLowerCase();
      jobs = jobs.filter(
        (job) =>
          job.title.toLowerCase().includes(query) ||
          (job.company?.name?.toLowerCase().includes(query) ?? false)
      );
    }

    return [...jobs].sort((a, b) => {
      const scoreA = scoreJobMatch(a, profile);
      const scoreB = scoreJobMatch(b, profile);
      if (scoreB !== scoreA) return scoreB - scoreA;
      // Secondary: posted_at desc
      const dateA = a.posted_at ? new Date(a.posted_at).getTime() : 0;
      const dateB = b.posted_at ? new Date(b.posted_at).getTime() : 0;
      return dateB - dateA;
    });
  }, [recommendedJobs, jobSearchQuery, profile]);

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
        <h1 className="text-2xl sm:text-3xl font-bold text-foreground">Discover Companies & Jobs</h1>
      </div>

      {/* Primary view toggle */}
      <div className="flex items-center gap-2 mb-6">
        <button
          onClick={() => setActiveView('signals')}
          className={cn(
            'px-4 py-2 text-sm font-medium rounded-lg transition-all cursor-pointer border',
            activeView === 'signals'
              ? 'bg-accent text-white border-accent'
              : 'bg-transparent text-muted-foreground border-border hover:border-foreground/30 hover:text-foreground'
          )}
        >
          Signals
        </button>
        <button
          onClick={() => setActiveView('jobs')}
          className={cn(
            'px-4 py-2 text-sm font-medium rounded-lg transition-all cursor-pointer border',
            activeView === 'jobs'
              ? 'bg-accent text-white border-accent'
              : 'bg-transparent text-muted-foreground border-border hover:border-foreground/30 hover:text-foreground'
          )}
        >
          Jobs
        </button>
      </div>

      {activeView === 'signals' ? (
        <>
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
                      ? 'bg-accent/20 border-accent/30 text-accent'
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
        </>
      ) : (
        /* Jobs view */
        <div>
          <div className="relative max-w-md mb-6">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search jobs by title or company..."
              value={jobSearchQuery}
              onChange={(e) => setJobSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-sm bg-surface border border-border rounded-lg text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-accent/50"
            />
          </div>

          {isLoadingJobs ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
            </div>
          ) : jobsError ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <AlertCircle className="h-8 w-8 text-error mb-2" />
              <p className="text-sm text-muted-foreground">{jobsError}</p>
            </div>
          ) : sortedJobs.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <Briefcase className="h-8 w-8 text-muted-foreground/50 mb-2" />
              <p className="text-muted-foreground text-sm">
                {jobSearchQuery
                  ? 'No jobs match your search'
                  : 'Track companies to see their jobs here'}
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {sortedJobs.map((job) => (
                <JobCard
                  key={job.id}
                  job={job}
                  matchScore={scoreJobMatch(job, profile)}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
