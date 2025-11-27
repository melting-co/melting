import { Building2 } from 'lucide-react';
import { CompanyCard } from './CompanyCard';
import { EmptyState } from '@/components/shared/EmptyState';
import { Skeleton } from '@/components/ui/skeleton';
import type { TrackedCompany } from '@/types/company';

interface CompanyListProps {
  companies: TrackedCompany[];
  isLoading: boolean;
  onUntrackCompany: (companyId: string) => Promise<boolean>;
  onCompanyClick: (companyId: string) => void;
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
}: CompanyListProps) {
  if (isLoading) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <Skeleton className="h-6 w-32" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <CompanyCardSkeleton key={i} />
          ))}
        </div>
      </div>
    );
  }

  if (companies.length === 0) {
    return (
      <EmptyState
        icon={Building2}
        title="No companies tracked"
        description="Search for companies above and track them to see them here."
      />
    );
  }

  return (
    <div className="space-y-4">
      <h3 className="text-sm font-medium text-secondary">
        My Companies ({companies.length})
      </h3>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {companies.map((company) => (
          <CompanyCard
            key={company.id}
            company={company}
            isTracked={true}
            onUntrack={() => onUntrackCompany(company.id)}
            onClick={() => onCompanyClick(company.id)}
            showViewButton
          />
        ))}
      </div>
    </div>
  );
}
