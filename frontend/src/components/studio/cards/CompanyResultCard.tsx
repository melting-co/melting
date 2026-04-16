import { Building2, ArrowRight } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { useTrackCompany } from '@/hooks/useTrackCompany';
import type { CompanySummary } from '@/types/studio';
import { EntityListCard } from './EntityListCard';

interface CompanyResultCardProps {
  label: string;
  items: CompanySummary[];
}

export function CompanyResultCard({ label, items }: CompanyResultCardProps) {
  const navigate = useNavigate();
  const { trackCompany } = useTrackCompany();

  return (
    <EntityListCard<CompanySummary>
      label={label}
      items={items}
      icon={Building2}
      renderCompact={(company) => company.name}
      renderExpanded={(company) => (
        <div className="space-y-1">
          <p className="text-sm font-medium">{company.name}</p>
          {company.industry && (
            <p className="text-xs text-muted-foreground">{company.industry}</p>
          )}
          {company.size && (
            <p className="text-xs text-muted-foreground">{company.size}</p>
          )}
          {company.location && (
            <p className="text-xs text-muted-foreground">{company.location}</p>
          )}
          {company.funding_stage && (
            <p className="text-xs text-muted-foreground">{company.funding_stage}</p>
          )}
          <div className="flex items-center gap-2 pt-1">
            <Button
              variant="outline"
              size="sm"
              onClick={() => trackCompany({ companyId: company.company_id })}
            >
              Track
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => navigate(`/companies/${company.company_id}`)}
            >
              View <ArrowRight className="h-3 w-3" />
            </Button>
          </div>
        </div>
      )}
    />
  );
}
