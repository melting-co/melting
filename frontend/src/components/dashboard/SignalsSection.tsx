import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Rocket, Briefcase, Newspaper, ArrowRight, ChevronDown, ChevronUp, Lightbulb, User, Plus, Search, ExternalLink } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Signal } from '@/types';

interface SignalsSectionProps {
  signals: Signal[];
  onTrackCompany?: (companyId: string) => void;
  onFindCompany?: (companyName: string) => void;
  onSignalClick?: (signal: Signal) => void;
}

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

function formatSignalDate(dateStr: string): string {
  const date = new Date(dateStr);
  const today = new Date();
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

type SignalCategories = {
  hiring: Signal[];
  funding: Signal[];
  news: Signal[];
};

function groupSignalsByDateAndType(signals: Signal[]): Record<string, SignalCategories> {
  const grouped: Record<string, SignalCategories> = {};

  signals.forEach((signal) => {
    const dateKey = formatSignalDate(signal.date);
    if (!grouped[dateKey]) {
      grouped[dateKey] = { hiring: [], funding: [], news: [] };
    }
    grouped[dateKey][signal.type].push(signal);
  });

  return grouped;
}

function SignalCard({ signal, isExpanded, onToggle, onTrackCompany, onFindCompany, onSignalClick }: { signal: Signal; isExpanded: boolean; onToggle: () => void; onTrackCompany?: (companyId: string) => void; onFindCompany?: (companyName: string) => void; onSignalClick?: (signal: Signal) => void }) {
  const config = signalConfig[signal.type];
  const Icon = config.icon;

  return (
    <div
      className={cn(
        'glass-card transition-all duration-200',
        isExpanded && 'bg-elevated/50'
      )}
    >
      <button
        onClick={onToggle}
        className="w-full p-3 text-left flex items-start gap-3 hover:bg-elevated/30 transition-colors rounded-lg cursor-pointer"
      >
        <div className={cn('p-2 rounded-md shrink-0', config.bgColor, config.textColor)}>
          <Icon className="h-4 w-4" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSignalClick?.(signal);
              }}
              className="text-sm text-foreground font-medium hover:text-accent transition-colors text-left cursor-pointer"
            >
              {signal.company_name}
            </button>
            {signal.isTracked && (
              <span className="text-xs text-muted-foreground">Tracked</span>
            )}
          </div>
          <p className="text-sm text-muted-foreground mt-0.5">{signal.title}</p>
          {signal.description && (
            <p className="text-xs text-muted-foreground mt-1">{signal.description}</p>
          )}
        </div>
        <div className="shrink-0 text-muted-foreground">
          {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </div>
      </button>

      {isExpanded && (
        <div className="px-3 pb-3 space-y-3">
          {/* Insights section */}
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

          {/* Actions */}
          <div className="ml-11 flex items-center gap-3">
            {!signal.isTracked && (
              signal.company_id ? (
                <button
                  className="text-sm text-accent hover:text-accent-hover flex items-center gap-1 transition-colors cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    onTrackCompany?.(signal.company_id!);
                  }}
                >
                  <Plus className="h-3.5 w-3.5" />
                  Track company
                </button>
              ) : (
                <button
                  className="text-sm text-accent hover:text-accent-hover flex items-center gap-1 transition-colors cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    onFindCompany?.(signal.company_name);
                  }}
                >
                  <Search className="h-3.5 w-3.5" />
                  Find company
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

function CategorySection({ type, signals, expandedId, onToggle, onTrackCompany, onFindCompany, onSignalClick }: {
  type: 'hiring' | 'funding' | 'news';
  signals: Signal[];
  expandedId: string | null;
  onToggle: (id: string) => void;
  onTrackCompany?: (companyId: string) => void;
  onFindCompany?: (companyName: string) => void;
  onSignalClick?: (signal: Signal) => void;
}) {
  const config = signalConfig[type];

  if (signals.length === 0) return null;

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <span className={cn('text-xs font-medium px-2 py-0.5 rounded', config.badgeColor)}>
          {config.label}
        </span>
        <span className="text-xs text-muted-foreground">{signals.length}</span>
      </div>
      <div className="space-y-2">
        {signals.map((signal) => (
          <SignalCard
            key={signal.id}
            signal={signal}
            isExpanded={expandedId === signal.id}
            onToggle={() => onToggle(signal.id)}
            onTrackCompany={onTrackCompany}
            onFindCompany={onFindCompany}
            onSignalClick={onSignalClick}
          />
        ))}
      </div>
    </div>
  );
}

// Filter signals to only include those from the last 7 days
function filterRecentSignals(signals: Signal[]): Signal[] {
  const sevenDaysAgo = new Date();
  sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);
  sevenDaysAgo.setHours(0, 0, 0, 0);

  return signals.filter((signal) => {
    const signalDate = new Date(signal.date);
    return signalDate >= sevenDaysAgo;
  });
}

export function SignalsSection({ signals, onTrackCompany, onFindCompany, onSignalClick }: SignalsSectionProps) {
  const navigate = useNavigate();
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Only show signals from the last 7 days on dashboard
  const recentSignals = filterRecentSignals(signals);
  const groupedSignals = groupSignalsByDateAndType(recentSignals);
  const hasOlderSignals = signals.length > recentSignals.length;

  const handleToggle = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  if (recentSignals.length === 0) {
    return (
      <div className="h-full flex flex-col">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase">
            Hiring & Funding News
          </h2>
          {hasOlderSignals && (
            <button
              onClick={() => navigate('/signals')}
              className="text-sm text-accent hover:underline flex items-center gap-1 transition-colors cursor-pointer"
            >
              View all
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center p-6">
            <p className="text-muted-foreground text-sm">No news in the last 7 days</p>
            <p className="text-muted-foreground text-xs mt-1">
              {hasOlderSignals
                ? 'View all to see older activity.'
                : 'Track more companies to see funding and hiring news.'}
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase">
          Hiring & Funding News
        </h2>
        <button
          onClick={() => navigate('/signals')}
          className="text-sm text-accent hover:underline flex items-center gap-1 transition-colors cursor-pointer"
        >
          View all
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto space-y-6">
        {Object.entries(groupedSignals).map(([date, categories]) => (
          <div key={date}>
            <p className="text-xs text-muted-foreground font-medium mb-3 sticky top-0 bg-background py-1">{date}</p>
            <div className="space-y-4">
              <CategorySection
                type="hiring"
                signals={categories.hiring}
                expandedId={expandedId}
                onToggle={handleToggle}
                onTrackCompany={onTrackCompany}
                onFindCompany={onFindCompany}
                onSignalClick={onSignalClick}
              />
              <CategorySection
                type="funding"
                signals={categories.funding}
                expandedId={expandedId}
                onToggle={handleToggle}
                onTrackCompany={onTrackCompany}
                onFindCompany={onFindCompany}
                onSignalClick={onSignalClick}
              />
              <CategorySection
                type="news"
                signals={categories.news}
                expandedId={expandedId}
                onToggle={handleToggle}
                onTrackCompany={onTrackCompany}
                onFindCompany={onFindCompany}
                onSignalClick={onSignalClick}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
