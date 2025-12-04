import { ArrowLeft } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { formatNumber, formatOperationName, getPeriodLabel } from '@/lib/formatters';
import { useAdminUserBreakdown } from '@/hooks/useUsage';
import type { ServiceType, OperationValue } from '@/types/usage';

interface UserUsageTableProps {
  service: ServiceType;
  period: 'month' | 'day';
  onBack: () => void;
}

const SERVICE_LABELS: Record<ServiceType, string> = {
  apollo: 'Apollo',
  gmail: 'Gmail',
  openai: 'OpenAI',
};

export function UserUsageTable({ service, period, onBack }: UserUsageTableProps) {
  const { breakdown, isLoading, error } = useAdminUserBreakdown(service, period);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Spinner size="md" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-8 text-secondary">
        {error}
        <div className="mt-4">
          <Button variant="ghost" size="sm" onClick={onBack}>
            <ArrowLeft className="h-4 w-4 mr-1" />
            Back
          </Button>
        </div>
      </div>
    );
  }

  if (!breakdown) {
    return null;
  }

  // Sort users by usage (highest first)
  const sortedUsers = [...breakdown.users].sort((a, b) => b.units_used - a.units_used);

  // Helper to get units from operation value (handles both formats)
  const getUnits = (value: OperationValue): number => {
    if (typeof value === 'number') return value;
    return value.units;
  };

  // Get top operation for a user
  const getTopOperation = (operations: Record<string, OperationValue> | undefined): string => {
    if (!operations) return '-';
    const entries = Object.entries(operations);
    if (entries.length === 0) return '-';
    const sorted = entries.sort(([, a], [, b]) => getUnits(b) - getUnits(a));
    const top = sorted[0];
    if (!top) return '-';
    const [op, value] = top;
    return `${formatOperationName(op)} (${formatNumber(getUnits(value))})`;
  };

  return (
    <div className="bg-card rounded-lg border border-border overflow-hidden">
      <div className="px-6 py-4 border-b border-border flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold">
            {SERVICE_LABELS[service]} Usage by User
          </h2>
          <p className="text-sm text-muted">{getPeriodLabel(period)}</p>
        </div>
        <Button variant="ghost" size="sm" onClick={onBack}>
          <ArrowLeft className="h-4 w-4 mr-1" />
          Back
        </Button>
      </div>

      {sortedUsers.length === 0 ? (
        <div className="text-center py-8 text-secondary">No usage data</div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-muted/50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  User
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Units Used
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Top Operation
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {sortedUsers.map((user) => (
                <tr key={user.user_id} className="hover:bg-muted/30">
                  <td className="px-6 py-4 text-sm text-foreground">
                    {user.username}
                  </td>
                  <td className="px-6 py-4 text-sm text-foreground text-right font-medium">
                    {formatNumber(user.units_used)}
                  </td>
                  <td className="px-6 py-4 text-sm text-muted-foreground">
                    {getTopOperation(user.operations)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
