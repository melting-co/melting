import { Building2, MapPin, Users, Plus, Check, ArrowRight, Sparkles } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { NotificationBadge } from '@/components/pursuit/NotificationBadge';
import type { Company, TrackedCompany } from '@/types/company';

interface CompanyCardProps {
  company: Company | TrackedCompany;
  isTracked?: boolean;
  onTrack?: () => void;
  onUntrack?: () => void;
  onSelect?: () => void;  // For Apollo results
  onClick?: () => void;
  showViewButton?: boolean;
  isSelecting?: boolean;  // Loading state for select
  notificationCount?: number;  // Pending drafts/replies count
}

function isTrackedCompany(company: Company | TrackedCompany): company is TrackedCompany {
  return 'tracked_at' in company;
}

export function CompanyCard({
  company,
  isTracked = false,
  onTrack,
  onUntrack,
  onSelect,
  onClick,
  showViewButton = false,
  isSelecting = false,
  notificationCount,
}: CompanyCardProps) {
  const location = [company.city, company.state, company.country]
    .filter(Boolean)
    .join(', ');

  const isApollo = company.source === 'apollo';

  const handleTrackClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (isTracked && onUntrack) {
      onUntrack();
    } else if (!isTracked && onTrack) {
      onTrack();
    }
  };

  const handleSelectClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    onSelect?.();
  };

  const handleViewClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    onClick?.();
  };

  return (
    <Card
      className={`p-4 cursor-pointer hover:bg-elevated/50 transition-colors ${
        onClick ? 'hover:border-accent/50' : ''
      } ${isApollo ? 'border-accent/30' : ''}`}
      onClick={onClick}
    >
      <div className="flex flex-col gap-3">
        {/* Header */}
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex-shrink-0 w-10 h-10 rounded-lg bg-elevated flex items-center justify-center relative">
              {company.logo_url ? (
                <img
                  src={company.logo_url}
                  alt={company.name}
                  className="w-8 h-8 rounded object-contain"
                />
              ) : (
                <Building2 className="w-5 h-5 text-secondary" />
              )}
              {notificationCount && notificationCount > 0 && (
                <NotificationBadge
                  count={notificationCount}
                  className="absolute -top-1.5 -right-1.5"
                />
              )}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h3 className="font-medium text-primary truncate">{company.name}</h3>
                {isApollo && (
                  <Sparkles className="w-3 h-3 text-accent flex-shrink-0" />
                )}
              </div>
              {company.domain && (
                <p className="text-xs text-muted truncate">{company.domain}</p>
              )}
            </div>
          </div>
          {company.industry && (
            <Badge variant="secondary" className="flex-shrink-0">
              {company.industry}
            </Badge>
          )}
        </div>

        {/* Details */}
        <div className="flex items-center gap-4 text-sm text-secondary">
          {location && (
            <div className="flex items-center gap-1">
              <MapPin className="w-3 h-3" />
              <span className="truncate">{location}</span>
            </div>
          )}
          {company.employee_count && (
            <div className="flex items-center gap-1">
              <Users className="w-3 h-3" />
              <span>{company.employee_count.toLocaleString()}</span>
            </div>
          )}
        </div>

        {/* Apollo indicator */}
        {isApollo && (
          <p className="text-xs text-muted">via Apollo</p>
        )}

        {/* Status for tracked companies */}
        {isTrackedCompany(company) && (
          <Badge
            variant={
              company.status === 'offer'
                ? 'success'
                : company.status === 'rejected'
                ? 'error'
                : company.status === 'interviewing'
                ? 'warning'
                : 'default'
            }
            className="w-fit capitalize"
          >
            {company.status}
          </Badge>
        )}

        {/* Actions */}
        <div className="flex items-center gap-2 pt-1">
          {showViewButton ? (
            <Button
              variant="secondary"
              size="sm"
              className="flex-1"
              onClick={handleViewClick}
            >
              View
              <ArrowRight className="w-3 h-3 ml-1" />
            </Button>
          ) : isApollo ? (
            <Button
              variant="default"
              size="sm"
              className="flex-1"
              onClick={handleSelectClick}
              disabled={isSelecting}
            >
              {isSelecting ? 'Selecting...' : 'Select'}
            </Button>
          ) : (
            <Button
              variant={isTracked ? 'outline' : 'default'}
              size="sm"
              className="flex-1"
              onClick={handleTrackClick}
            >
              {isTracked ? (
                <>
                  <Check className="w-3 h-3" />
                  Tracked
                </>
              ) : (
                <>
                  <Plus className="w-3 h-3" />
                  Track
                </>
              )}
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}
