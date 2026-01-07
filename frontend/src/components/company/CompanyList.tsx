import { useState } from 'react';
import { Building2, ChevronDown, ChevronUp } from 'lucide-react';
import { CompanyCard } from './CompanyCard';
import { EmptyState } from '@/components/shared/EmptyState';
import { Skeleton } from '@/components/ui/skeleton';
import { Card } from '@/components/ui/card';
import type { TrackedCompany } from '@/types/company';
import type { CompanyNotificationCounts } from '@/hooks/useNotifications';

interface CompanyListProps {
  companies: TrackedCompany[];
  isLoading: boolean;
  onUntrackCompany: (companyId: string) => Promise<boolean>;
  onCompanyClick: (companyId: string) => void;
  defaultExpanded?: boolean;
  notificationCounts?: CompanyNotificationCounts;
}

function CompanyCardSkeleton() {
  return (
    <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <Skeleton className="w-10 h-10 rounded-lg" />
          <div className="space-y-2">
            <Skeleton className="h-4 w-32" />
            <Skeleton className="h-3 w-24" />
          </div>
        </div>
        <Skeleton className="h-5 w-16 rounded-md" />
      </div>
      <div className="flex items-center gap-4">
        <Skeleton className="h-4 w-24" />
        <Skeleton className="h-4 w-16" />
      </div>
      <Skeleton className="h-8 w-full rounded-md" />
    </div>
  );
}

export function CompanyList({
  companies,
  isLoading,
  onUntrackCompany,
  onCompanyClick,
  defaultExpanded = true,
  notificationCounts = {},
}: CompanyListProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  if (isLoading) {
    return (
      <Card className="p-6">
        <div className="flex items-center justify-between mb-4">
          <Skeleton className="h-6 w-32" />
          <Skeleton className="h-4 w-4" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <CompanyCardSkeleton key={i} />
          ))}
        </div>
      </Card>
    );
  }

  if (companies.length === 0) {
    return (
      <Card className="p-6">
        <button
          className="w-full flex items-center justify-between text-left"
          onClick={() => setIsExpanded(!isExpanded)}
        >
          <h3 className="text-sm font-medium text-secondary">My Companies (0)</h3>
          <div className="text-secondary">
            {isExpanded ? (
              <ChevronUp className="w-4 h-4" />
            ) : (
              <ChevronDown className="w-4 h-4" />
            )}
          </div>
        </button>
        {isExpanded && (
          <div className="mt-4">
            <EmptyState
              icon={Building2}
              title="No companies tracked"
              description="Search for companies above and track them to see them here."
            />
          </div>
        )}
      </Card>
    );
  }

  return (
    <Card className="p-6">
      <button
        className="w-full flex items-center justify-between text-left"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <h3 className="text-sm font-medium text-secondary">
          My Companies ({companies.length})
        </h3>
        <div className="text-secondary">
          {isExpanded ? (
            <ChevronUp className="w-4 h-4" />
          ) : (
            <ChevronDown className="w-4 h-4" />
          )}
        </div>
      </button>

      {isExpanded && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mt-4">
          {companies.map((company) => (
            <CompanyCard
              key={company.id}
              company={company}
              isTracked={true}
              onUntrack={() => onUntrackCompany(company.id)}
              onClick={() => onCompanyClick(company.id)}
              showViewButton
              notificationCount={notificationCounts[company.id]?.total}
            />
          ))}
        </div>
      )}
    </Card>
  );
}
