import { useState } from 'react';
import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { Spinner } from '@/components/ui/spinner';
import { UsageCard } from '@/components/shared/UsageCard';
import { useUserUsage } from '@/hooks/useUsage';
import type { ServiceType, UsagePeriod } from '@/types/usage';
import { cn } from '@/lib/utils';

const SERVICES: ServiceType[] = ['apollo', 'gmail', 'openai'];
const PERIODS: { value: UsagePeriod; label: string }[] = [
  { value: 'day', label: 'Day' },
  { value: 'week', label: 'Week' },
  { value: 'month', label: 'Month' },
];

export function UsageSection() {
  const [period, setPeriod] = useState<UsagePeriod>('day');
  const { usage, isLoading, error } = useUserUsage(period);

  const headerActions = (
    <div className="flex gap-1 bg-background rounded-md p-0.5">
      {PERIODS.map((p) => (
        <button
          key={p.value}
          onClick={(e) => {
            e.stopPropagation();
            setPeriod(p.value);
          }}
          className={cn(
            'px-2 py-1 text-xs rounded transition-colors',
            period === p.value
              ? 'bg-surface text-primary'
              : 'text-secondary hover:text-primary'
          )}
        >
          {p.label}
        </button>
      ))}
    </div>
  );

  if (isLoading) {
    return (
      <CollapsibleCard title="API Usage" headerActions={headerActions}>
        <div className="flex items-center justify-center py-8">
          <Spinner size="md" />
        </div>
      </CollapsibleCard>
    );
  }

  if (error) {
    return (
      <CollapsibleCard title="API Usage" headerActions={headerActions}>
        <div className="text-center py-8 text-secondary">{error}</div>
      </CollapsibleCard>
    );
  }

  if (!usage) {
    return null;
  }

  return (
    <CollapsibleCard title="API Usage" headerActions={headerActions}>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {SERVICES.map((service) => {
          const serviceUsage = usage[service];
          return (
            <UsageCard
              key={service}
              service={service}
              unitsUsed={serviceUsage.units_used}
              quota={serviceUsage.quota}
              period={serviceUsage.period}
              operations={serviceUsage.operations}
            />
          );
        })}
      </div>
    </CollapsibleCard>
  );
}
