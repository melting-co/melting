import { Building2, MapPin, Users, Globe, Plus, X } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { Company } from '@/types/company';

interface SelectedCompanyCardProps {
  company: Company;
  isTracked: boolean;
  onTrack: () => void;
  onClose: () => void;
}

export function SelectedCompanyCard({
  company,
  isTracked,
  onTrack,
  onClose,
}: SelectedCompanyCardProps) {
  const location = [company.city, company.state, company.country]
    .filter(Boolean)
    .join(', ');

  return (
    <Card className="p-6 border-accent/50">
      <div className="flex flex-col gap-4">
        {/* Header with close button */}
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-lg bg-elevated flex items-center justify-center">
              {company.logo_url ? (
                <img
                  src={company.logo_url}
                  alt={company.name}
                  className="w-12 h-12 rounded object-contain"
                />
              ) : (
                <Building2 className="w-8 h-8 text-secondary" />
              )}
            </div>
            <div>
              <h2 className="text-xl font-semibold text-primary">{company.name}</h2>
              {company.domain && (
                <a
                  href={`https://${company.domain}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-accent hover:underline flex items-center gap-1"
                >
                  <Globe className="w-3 h-3" />
                  {company.domain}
                </a>
              )}
            </div>
          </div>
          <Button variant="ghost" size="icon" onClick={onClose}>
            <X className="w-4 h-4" />
          </Button>
        </div>

        {/* Details row */}
        <div className="flex flex-wrap items-center gap-4 text-sm text-secondary">
          {company.industry && (
            <Badge variant="secondary">{company.industry}</Badge>
          )}
          {location && (
            <div className="flex items-center gap-1">
              <MapPin className="w-4 h-4" />
              <span>{location}</span>
            </div>
          )}
          {company.employee_count && (
            <div className="flex items-center gap-1">
              <Users className="w-4 h-4" />
              <span>{company.employee_count.toLocaleString()} employees</span>
            </div>
          )}
        </div>

        {/* Description */}
        {company.description && (
          <p className="text-sm text-secondary">{company.description}</p>
        )}

        {/* Action */}
        <div className="flex items-center gap-3 pt-2">
          {isTracked ? (
            <Badge variant="success">Tracked</Badge>
          ) : (
            <Button onClick={onTrack}>
              <Plus className="w-4 h-4 mr-2" />
              Track Company
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}
