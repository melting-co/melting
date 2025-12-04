import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { Spinner } from '@/components/ui/spinner';
import { UsageCard } from '@/components/shared/UsageCard';
import { useUserUsage } from '@/hooks/useUsage';
import type { ServiceType } from '@/types/usage';

const SERVICES: ServiceType[] = ['apollo', 'gmail', 'openai'];

export function UsageSection() {
  const { usage, isLoading, error } = useUserUsage('month');

  if (isLoading) {
    return (
      <CollapsibleCard title="API Usage">
        <div className="flex items-center justify-center py-8">
          <Spinner size="md" />
        </div>
      </CollapsibleCard>
    );
  }

  if (error) {
    return (
      <CollapsibleCard title="API Usage">
        <div className="text-center py-8 text-secondary">{error}</div>
      </CollapsibleCard>
    );
  }

  if (!usage) {
    return null;
  }

  return (
    <CollapsibleCard title="API Usage">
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
