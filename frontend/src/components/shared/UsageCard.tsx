import { useState } from 'react';
import { Search, Mail, Bot, ChevronDown, ChevronUp } from 'lucide-react';
import { cn } from '@/lib/utils';
import { formatNumber, formatOperationName, getPeriodLabel } from '@/lib/formatters';
import { UsageBar } from './UsageBar';
import type { ServiceType, QuotaInfo, OperationValue } from '@/types/usage';

interface UsageCardProps {
  service: ServiceType;
  unitsUsed: number;
  quota: QuotaInfo | null;
  period: 'day' | 'week' | 'month';
  operations: Record<string, OperationValue>;
  userCount?: number;
  onViewUsers?: () => void;
  className?: string;
}

const SERVICE_CONFIG: Record<
  ServiceType,
  { label: string; icon: typeof Search; unitLabel: string }
> = {
  apollo: { label: 'Apollo', icon: Search, unitLabel: 'credits' },
  gmail: { label: 'Gmail', icon: Mail, unitLabel: 'calls' },
  openai: { label: 'OpenAI', icon: Bot, unitLabel: 'tokens' },
};

export function UsageCard({
  service,
  unitsUsed,
  quota,
  period,
  operations,
  userCount,
  onViewUsers,
  className,
}: UsageCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const config = SERVICE_CONFIG[service];
  const Icon = config.icon;

  // Determine which limit to show (user limit for settings, global for admin)
  // Backend returns different formats: { user_limit } for user, { limit } for admin
  const limit = quota?.user_limit ?? quota?.global_limit ?? quota?.limit ?? null;
  const hasQuota = limit !== null;

  // Helper to get units from operation value (handles both formats)
  const getUnits = (value: OperationValue): number => {
    if (typeof value === 'number') return value;
    return value.units;
  };

  // Sort operations by usage (highest first)
  const sortedOperations = Object.entries(operations || {}).sort(
    ([, a], [, b]) => getUnits(b) - getUnits(a)
  );

  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-surface p-4 space-y-3',
        className
      )}
    >
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Icon className="h-4 w-4 text-secondary" />
          <span className="font-medium text-primary">{config.label}</span>
        </div>
        <span className="text-xs text-muted">{getPeriodLabel(period)}</span>
      </div>

      {/* User count (admin only) */}
      {userCount !== undefined && (
        <div className="text-xs text-secondary">{userCount} users</div>
      )}

      {/* Usage display */}
      <div className="space-y-2">
        <div className="flex items-baseline justify-between">
          <span className="text-2xl font-semibold text-primary">
            {formatNumber(unitsUsed)}
          </span>
          {hasQuota ? (
            <span className="text-sm text-secondary">
              / {formatNumber(limit)} {config.unitLabel}
            </span>
          ) : (
            <span className="text-xs text-muted">(no limit)</span>
          )}
        </div>

        {hasQuota && <UsageBar used={unitsUsed} limit={limit} />}
      </div>

      {/* Operations breakdown toggle */}
      {sortedOperations.length > 0 && (
        <div>
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="flex items-center gap-1 text-xs text-secondary hover:text-primary transition-colors"
          >
            {isExpanded ? (
              <ChevronUp className="h-3 w-3" />
            ) : (
              <ChevronDown className="h-3 w-3" />
            )}
            Details
          </button>

          {isExpanded && (
            <div className="mt-2 space-y-1 pl-4 border-l border-border">
              {sortedOperations.map(([operation, value]) => (
                <div
                  key={operation}
                  className="flex items-center justify-between text-xs"
                >
                  <span className="text-secondary">
                    {formatOperationName(operation)}
                  </span>
                  <span className="text-primary">{formatNumber(getUnits(value))}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* View users button (admin only) */}
      {onViewUsers && (
        <button
          onClick={onViewUsers}
          className="w-full text-xs text-accent hover:text-accent-hover transition-colors text-center py-1"
        >
          View Users →
        </button>
      )}
    </div>
  );
}
