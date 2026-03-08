import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, ChevronDown, ChevronUp } from 'lucide-react';
import { SignalCard } from '@/components/signals';
import type { Signal } from '@/types';

const INITIAL_DISPLAY_COUNT = 7;

interface SignalsSectionProps {
  signals: Signal[];
  onTrackCompany?: (companyId: string) => void;
  onFindCompany?: (companyName: string) => void;
  onSignalClick?: (signal: Signal) => void;
}

export function SignalsSection({ signals, onTrackCompany, onFindCompany, onSignalClick }: SignalsSectionProps) {
  const navigate = useNavigate();
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [showAll, setShowAll] = useState(false);

  const handleToggle = (id: string) => {
    setExpandedId(expandedId === id ? null : id);
  };

  const visibleSignals = showAll ? signals : signals.slice(0, INITIAL_DISPLAY_COUNT);

  return (
    <div className="h-full flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase">
          Hiring & Funding News
          {signals.length > 0 && (
            <span className="ml-2 text-foreground">{signals.length}</span>
          )}
        </h2>
        <button
          onClick={() => navigate('/signals')}
          className="text-sm text-accent hover:underline flex items-center gap-1 transition-colors cursor-pointer"
        >
          View all
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>

      {signals.length === 0 ? (
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center p-6">
            <p className="text-muted-foreground text-sm">No news in the last 7 days</p>
            <p className="text-muted-foreground text-xs mt-1">
              Track more companies to see funding and hiring news.
            </p>
          </div>
        </div>
      ) : (
        <>
          <div className="flex-1 space-y-2">
            {visibleSignals.map((signal) => (
              <SignalCard
                key={signal.id}
                signal={signal}
                size="compact"
                isExpanded={expandedId === signal.id}
                onToggle={() => handleToggle(signal.id)}
                onTrackCompany={onTrackCompany}
                onFindCompany={onFindCompany}
                onSignalClick={onSignalClick}
              />
            ))}
          </div>
          {signals.length > INITIAL_DISPLAY_COUNT && (
            <button
              onClick={() => setShowAll(!showAll)}
              className="w-full mt-3 py-3 text-sm text-accent hover:text-accent-hover flex items-center justify-center gap-2 transition-colors cursor-pointer rounded-lg border border-border hover:bg-elevated/30"
            >
              {showAll ? (
                <>
                  <ChevronUp className="h-4 w-4" />
                  Show less
                </>
              ) : (
                <>
                  <ChevronDown className="h-4 w-4" />
                  Show all {signals.length} signals
                </>
              )}
            </button>
          )}
        </>
      )}
    </div>
  );
}
