import { Link } from 'react-router-dom';
import {
  ChevronDown,
  ChevronUp,
  Plus,
  Search,
  ExternalLink,
  Eye,
  Lightbulb,
  User,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { signalConfig, formatSignalDate } from './signal-config';
import type { Signal } from '@/types';

interface SignalCardProps {
  signal: Signal;
  size: 'compact' | 'full';
  isExpanded?: boolean;
  onToggle?: () => void;
  onTrackCompany?: (companyId: string) => void;
  onFindCompany?: (companyName: string) => void;
  onSignalClick?: (signal: Signal) => void;
}

function CompactCard({
  signal,
  isExpanded,
  onToggle,
  onTrackCompany,
  onFindCompany,
  onSignalClick,
}: SignalCardProps) {
  const config = signalConfig[signal.type];
  const Icon = config.icon;

  return (
    <div
      className={cn(
        'glass-card transition-all duration-200',
        isExpanded && 'bg-elevated/50',
        signal.source === 'linkedin' && 'bg-blue-500/10 border-blue-500/30'
      )}
    >
      <button
        onClick={onToggle}
        className="w-full p-3 text-left flex items-start gap-3 hover:bg-elevated/30 transition-colors rounded-lg cursor-pointer"
      >
        {signal.logo_url ? (
          <img
            src={signal.logo_url}
            alt={signal.company_name}
            className="w-9 h-9 rounded object-contain bg-white border border-border/40 shrink-0"
          />
        ) : (
          <div className="w-9 h-9 rounded bg-accent/30 flex items-center justify-center shrink-0">
            <span className="text-xs font-medium text-accent">
              {signal.company_name.slice(0, 2).toUpperCase()}
            </span>
          </div>
        )}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span
              role="button"
              tabIndex={0}
              onClick={(e) => {
                e.stopPropagation();
                onSignalClick?.(signal);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation();
                  onSignalClick?.(signal);
                }
              }}
              className="text-sm text-foreground font-medium hover:text-accent transition-colors text-left cursor-pointer"
            >
              {signal.company_name}
            </span>
            {signal.isTracked && (
              <span className="text-xs text-muted-foreground">Tracked</span>
            )}
            <div className={cn('p-1 rounded shrink-0 ml-auto', config.bgColor, config.textColor)}>
              <Icon className="h-3 w-3" />
            </div>
          </div>
          <p className="text-sm text-muted-foreground mt-0.5">{signal.title}</p>

          {signal.type === 'funding' && signal.data && (
            <div className="flex items-center gap-2 mt-1 flex-wrap">
              {signal.data.amount && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-warning/30 text-warning font-medium">
                  {String(signal.data.amount).startsWith('$') ? signal.data.amount : `$${signal.data.amount}`}
                </span>
              )}
              {signal.data.round && (
                <span className="text-xs text-muted-foreground">{String(signal.data.round)}</span>
              )}
              {signal.data.lead_investor && (
                <span className="text-xs text-muted-foreground">led by {String(signal.data.lead_investor)}</span>
              )}
            </div>
          )}

          {signal.type === 'hiring' && signal.data && (
            <div className="flex items-center gap-2 mt-1 flex-wrap">
              {signal.data.job_count && Number(signal.data.job_count) > 0 && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-success/30 text-success font-medium">
                  {signal.data.job_count} open {Number(signal.data.job_count) === 1 ? 'role' : 'roles'}
                </span>
              )}
              {signal.data.yc_batch && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-orange-500/30 text-orange-600 font-medium">
                  YC {String(signal.data.yc_batch)}
                </span>
              )}
            </div>
          )}
        </div>
        <div className="shrink-0 text-muted-foreground">
          {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </div>
      </button>

      {isExpanded && (
        <div className="px-3 pb-3 space-y-3">
          {(signal.insight || signal.matchingRoles) && (
            <div className="ml-12 space-y-2">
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

          <div className="ml-12 flex items-center gap-3">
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

function FullCard({ signal, onTrackCompany }: SignalCardProps) {
  const config = signalConfig[signal.type];
  const Icon = config.icon;

  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-surface p-3',
        signal.source === 'linkedin' && 'bg-blue-500/10 border-blue-500/30'
      )}
    >
      <div className="flex items-start gap-3">
        {signal.logo_url ? (
          <img
            src={signal.logo_url}
            alt={signal.company_name}
            className="w-10 h-10 rounded object-contain bg-white border border-border/40 shrink-0"
          />
        ) : (
          <div className="w-10 h-10 rounded bg-accent/30 flex items-center justify-center shrink-0">
            <span className="text-sm font-medium text-accent">
              {signal.company_name.slice(0, 2).toUpperCase()}
            </span>
          </div>
        )}

        <div className="flex-1 min-w-0">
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

          <p className="text-sm text-muted-foreground mt-0.5">{signal.title}</p>

          {signal.type === 'funding' && signal.data && (
            <div className="flex items-center gap-2 mt-1.5 flex-wrap">
              {signal.data.amount && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-warning/30 text-warning font-medium">
                  {String(signal.data.amount).startsWith('$') ? signal.data.amount : `$${signal.data.amount}`}
                </span>
              )}
              {signal.data.round && (
                <span className="text-xs text-muted-foreground">{String(signal.data.round)}</span>
              )}
              {signal.data.lead_investor && (
                <span className="text-xs text-muted-foreground">led by {String(signal.data.lead_investor)}</span>
              )}
            </div>
          )}

          {signal.type === 'hiring' && signal.data && (
            <div className="flex items-center gap-2 mt-1.5 flex-wrap">
              {signal.data.job_count && Number(signal.data.job_count) > 0 && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-success/30 text-success font-medium">
                  {signal.data.job_count} open {Number(signal.data.job_count) === 1 ? 'role' : 'roles'}
                </span>
              )}
              {signal.data.yc_batch && (
                <span className="text-xs px-1.5 py-0.5 rounded bg-orange-500/30 text-orange-600 font-medium">
                  YC {String(signal.data.yc_batch)}
                </span>
              )}
              {signal.data.job_titles && Array.isArray(signal.data.job_titles) && signal.data.job_titles.length > 0 && (
                <span className="text-xs text-muted-foreground">
                  {signal.data.job_titles.slice(0, 2).join(', ')}
                  {signal.data.job_titles.length > 2 && ` +${signal.data.job_titles.length - 2} more`}
                </span>
              )}
            </div>
          )}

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

export function SignalCard(props: SignalCardProps) {
  if (props.size === 'compact') {
    return <CompactCard {...props} />;
  }
  return <FullCard {...props} />;
}
