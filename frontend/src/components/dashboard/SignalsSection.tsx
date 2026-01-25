import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Rocket, Briefcase, Newspaper, ArrowRight, ChevronDown, ChevronUp, Lightbulb, User, Plus, Search } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Signal } from '@/types';

interface SignalsSectionProps {
  signals: Signal[];
  onTrackCompany?: (companyId: string) => void;
  onFindCompany?: (companyName: string) => void;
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

/** Extract count from signal description (e.g., "3 new positions" -> 3) */
function extractCount(signal: Signal): number | null {
  if (signal.type === 'hiring' && signal.description) {
    const match = signal.description.match(/(\d+)/);
    return match ? parseInt(match[1], 10) : null;
  }
  return null;
}

function SignalCard({ signal, isExpanded, onToggle, onTrackCompany, onFindCompany }: { signal: Signal; isExpanded: boolean; onToggle: () => void; onTrackCompany?: (companyId: string) => void; onFindCompany?: (companyName: string) => void }) {
  const config = signalConfig[signal.type];
  const Icon = config.icon;
  const count = extractCount(signal);

  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-surface transition-all duration-200',
        isExpanded && 'bg-elevated'
      )}
    >
      <button
        onClick={onToggle}
        className="w-full px-3 py-2.5 text-left flex items-center gap-3 hover:bg-elevated/50 transition-colors rounded-lg"
      >
        <div className={cn('p-1.5 rounded-md shrink-0', config.bgColor, config.textColor)}>
          <Icon className="h-3.5 w-3.5" />
        </div>
        <div className="flex-1 min-w-0 flex items-center gap-2">
          <p className="text-sm text-primary font-medium truncate">{signal.company_name}</p>
          {signal.isTracked && (
            <span className="text-xs text-muted shrink-0">Tracked</span>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {count && (
            <span className={cn('text-sm font-medium', config.textColor)}>+{count}</span>
          )}
          <div className="text-muted">
            {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          </div>
        </div>
      </button>

      {isExpanded && (
        <div className="px-3 pb-3 space-y-2">
          {/* Signal details */}
          <div className="ml-8 text-sm text-secondary">
            {signal.title}
            {signal.description && signal.type !== 'hiring' && (
              <span className="text-muted"> — {signal.description}</span>
            )}
          </div>

          {/* Insights section */}
          {(signal.insight || signal.matchingRoles) && (
            <div className="ml-8 space-y-1.5">
              {signal.matchingRoles && signal.matchingRoles > 0 && (
                <div className="flex items-center gap-2 text-sm">
                  <User className="h-3.5 w-3.5 text-success" />
                  <span className="text-success">{signal.matchingRoles} roles match your profile</span>
                </div>
              )}
              {signal.insight && (
                <div className="flex items-start gap-2 text-sm">
                  <Lightbulb className="h-3.5 w-3.5 text-warning mt-0.5" />
                  <span className="text-secondary">{signal.insight}</span>
                </div>
              )}
            </div>
          )}

          {/* Actions */}
          <div className="ml-8 flex items-center gap-3">
            {!signal.isTracked && (
              signal.company_id ? (
                <button
                  className="text-sm text-accent hover:text-accent-hover flex items-center gap-1 transition-colors"
                  onClick={(e) => {
                    e.stopPropagation();
                    onTrackCompany?.(signal.company_id);
                  }}
                >
                  <Plus className="h-3.5 w-3.5" />
                  Track
                </button>
              ) : (
                <button
                  className="text-sm text-accent hover:text-accent-hover flex items-center gap-1 transition-colors"
                  onClick={(e) => {
                    e.stopPropagation();
                    onFindCompany?.(signal.company_name);
                  }}
                >
                  <Search className="h-3.5 w-3.5" />
                  Find
                </button>
              )
            )}
            {signal.url && (
              <a
                href={signal.url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm text-secondary hover:text-primary transition-colors"
                onClick={(e) => e.stopPropagation()}
              >
                Read more
              </a>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function CategorySection({ type, signals, expandedId, onToggle, onTrackCompany, onFindCompany }: {
  type: 'hiring' | 'funding' | 'news';
  signals: Signal[];
  expandedId: string | null;
  onToggle: (id: string) => void;
  onTrackCompany?: (companyId: string) => void;
  onFindCompany?: (companyName: string) => void;
}) {
  const config = signalConfig[type];

  if (signals.length === 0) return null;

  return (
    <div className="space-y-1.5">
      <div className="flex items-center gap-2">
        <span className={cn('text-xs font-medium px-2 py-0.5 rounded', config.badgeColor)}>
          {config.label}
        </span>
        <span className="text-xs text-muted">{signals.length}</span>
      </div>
      <div className="space-y-1.5">
        {signals.map((signal) => (
          <SignalCard
            key={signal.id}
            signal={signal}
            isExpanded={expandedId === signal.id}
            onToggle={() => onToggle(signal.id)}
            onTrackCompany={onTrackCompany}
            onFindCompany={onFindCompany}
          />
        ))}
      </div>
    </div>
  );
}

export function SignalsSection({ signals, onTrackCompany, onFindCompany }: SignalsSectionProps) {
  const navigate = useNavigate();
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const groupedSignals = groupSignalsByDateAndType(signals);

  const handleToggle = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  if (signals.length === 0) {
    return (
      <div className="h-full flex flex-col">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-medium text-secondary uppercase tracking-wide">
            Signals
          </h2>
        </div>
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center p-6">
            <p className="text-secondary text-sm">No recent signals</p>
            <p className="text-muted text-xs mt-1">
              Track more companies to see funding and hiring news.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-medium text-secondary uppercase tracking-wide">
          Signals
        </h2>
        <button
          onClick={() => navigate('/signals')}
          className="text-sm text-secondary hover:text-primary flex items-center gap-1 transition-colors"
        >
          View all
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto space-y-6">
        {Object.entries(groupedSignals).map(([date, categories]) => (
          <div key={date}>
            <p className="text-xs text-muted mb-3 sticky top-0 bg-background py-1">{date}</p>
            <div className="space-y-4">
              <CategorySection
                type="hiring"
                signals={categories.hiring}
                expandedId={expandedId}
                onToggle={handleToggle}
                onTrackCompany={onTrackCompany}
                onFindCompany={onFindCompany}
              />
              <CategorySection
                type="funding"
                signals={categories.funding}
                expandedId={expandedId}
                onToggle={handleToggle}
                onTrackCompany={onTrackCompany}
                onFindCompany={onFindCompany}
              />
              <CategorySection
                type="news"
                signals={categories.news}
                expandedId={expandedId}
                onToggle={handleToggle}
                onTrackCompany={onTrackCompany}
                onFindCompany={onFindCompany}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
