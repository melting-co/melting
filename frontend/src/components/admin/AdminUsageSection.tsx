import { useState } from 'react';
import { Spinner } from '@/components/ui/spinner';
import { Button } from '@/components/ui/button';
import { UsageCard } from '@/components/shared/UsageCard';
import { UserUsageTable } from './UserUsageTable';
import { useAdminUsage } from '@/hooks/useUsage';
import type { ServiceType } from '@/types/usage';

const SERVICES: ServiceType[] = ['apollo', 'gmail', 'openai'];

export function AdminUsageSection() {
  const [period, setPeriod] = useState<'month' | 'day'>('month');
  const [selectedService, setSelectedService] = useState<ServiceType | null>(null);
  const { usage, isLoading, error } = useAdminUsage(period);

  // Show user breakdown table when a service is selected
  if (selectedService) {
    return (
      <UserUsageTable
        service={selectedService}
        period={period}
        onBack={() => setSelectedService(null)}
      />
    );
  }

  return (
    <div className="bg-card rounded-lg border border-border overflow-hidden">
      <div className="px-6 py-4 border-b border-border flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold">Platform Usage</h2>
          <p className="text-sm text-muted-foreground">
            API usage across all users
          </p>
        </div>
        <div className="flex gap-1">
          <Button
            variant={period === 'month' ? 'secondary' : 'ghost'}
            size="sm"
            onClick={() => setPeriod('month')}
          >
            Month
          </Button>
          <Button
            variant={period === 'day' ? 'secondary' : 'ghost'}
            size="sm"
            onClick={() => setPeriod('day')}
          >
            Day
          </Button>
        </div>
      </div>

      <div className="p-6">
        {isLoading && (
          <div className="flex items-center justify-center py-8">
            <Spinner size="md" />
          </div>
        )}

        {error && (
          <div className="text-center py-8 text-secondary">{error}</div>
        )}

        {!isLoading && !error && usage && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {SERVICES.map((service) => {
              const serviceUsage = usage[service];
              return (
                <UsageCard
                  key={service}
                  service={service}
                  unitsUsed={serviceUsage.units_used}
                  quota={serviceUsage.quota}
                  period={period}
                  operations={serviceUsage.operations}
                  userCount={serviceUsage.user_count}
                  onViewUsers={() => setSelectedService(service)}
                />
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
