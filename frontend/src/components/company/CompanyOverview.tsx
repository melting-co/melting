import { Building2, Users, MapPin, Calendar, Globe, Briefcase } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import type { TrackedCompany } from '@/types/company';

interface CompanyOverviewProps {
  company: TrackedCompany;
}

export function CompanyOverview({ company }: CompanyOverviewProps) {
  // Use backend's combined location field, or construct from city/state/country
  const location = company.location || [company.city, company.state, company.country]
    .filter(Boolean)
    .join(', ');

  const trackedDate = company.tracked_at
    ? new Date(company.tracked_at).toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'long',
        day: 'numeric',
      })
    : 'Recently';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start gap-4">
        {company.logo_url ? (
          <img
            src={company.logo_url}
            alt={`${company.name} logo`}
            className="h-16 w-16 rounded-lg object-contain bg-elevated"
          />
        ) : (
          <div className="h-16 w-16 rounded-lg bg-elevated flex items-center justify-center">
            <Building2 className="h-8 w-8 text-muted" />
          </div>
        )}
        <div className="flex-1 min-w-0">
          <h2 className="text-2xl font-semibold text-primary">{company.name}</h2>
          {company.domain && (
            <a
              href={`https://${company.domain}`}
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent hover:underline flex items-center gap-1 mt-1"
            >
              <Globe className="h-3.5 w-3.5" />
              {company.domain}
            </a>
          )}
          <div className="flex items-center gap-2 mt-2">
            <Badge variant={getStatusVariant(company.status)}>
              {formatStatus(company.status)}
            </Badge>
          </div>
        </div>
      </div>

      {/* Description */}
      {company.description && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">About</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-secondary leading-relaxed">{company.description}</p>
          </CardContent>
        </Card>
      )}

      {/* Company Details */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Details</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-2 gap-4">
            {company.industry && (
              <div>
                <dt className="text-xs text-muted uppercase tracking-wide flex items-center gap-1.5">
                  <Briefcase className="h-3 w-3" />
                  Industry
                </dt>
                <dd className="text-sm text-primary mt-1">{company.industry}</dd>
              </div>
            )}
            {(company.employee_count || company.company_size) && (
              <div>
                <dt className="text-xs text-muted uppercase tracking-wide flex items-center gap-1.5">
                  <Users className="h-3 w-3" />
                  Company Size
                </dt>
                <dd className="text-sm text-primary mt-1">
                  {company.employee_count
                    ? `${company.employee_count.toLocaleString()} employees`
                    : company.company_size}
                </dd>
              </div>
            )}
            {location && (
              <div>
                <dt className="text-xs text-muted uppercase tracking-wide flex items-center gap-1.5">
                  <MapPin className="h-3 w-3" />
                  Location
                </dt>
                <dd className="text-sm text-primary mt-1">{location}</dd>
              </div>
            )}
            <div>
              <dt className="text-xs text-muted uppercase tracking-wide flex items-center gap-1.5">
                <Calendar className="h-3 w-3" />
                Tracking Since
              </dt>
              <dd className="text-sm text-primary mt-1">{trackedDate}</dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      {/* Notes */}
      {company.notes && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Notes</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-secondary whitespace-pre-wrap">{company.notes}</p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function getStatusVariant(status: string | undefined): 'default' | 'secondary' | 'success' | 'error' {
  switch (status) {
    case 'offer':
      return 'success';
    case 'rejected':
      return 'error';
    case 'interviewing':
    case 'applied':
      return 'default';
    default:
      return 'secondary';
  }
}

function formatStatus(status: string | undefined): string {
  if (!status) return 'Tracking';
  return status.charAt(0).toUpperCase() + status.slice(1);
}
