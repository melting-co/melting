import { Header } from '@/components/layout/Header';
import { HuntCompanyCard } from '@/components/hunt/HuntCompanyCard';
import { useTrackedCompanies } from '@/hooks/useTrackedCompanies';
import { Spinner } from '@/components/ui/spinner';
import { Sparkles } from 'lucide-react';

interface MyHuntPageProps {
  onCompanyClick: (companyId: string) => void;
  onNavigate: (tab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt') => void;
  activeTab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt';
  isAdmin?: boolean;
}

export function MyHuntPage({
  onCompanyClick,
  onNavigate,
  activeTab,
  isAdmin = false,
}: MyHuntPageProps) {
  const { trackedCompanies, isLoading, error } = useTrackedCompanies();

  return (
    <div className="min-h-screen bg-background">
      <Header onNavigate={onNavigate} activeTab={activeTab} isAdmin={isAdmin} />
      <main className="max-w-5xl mx-auto p-6">
        {/* Page Header */}
        <div className="mb-6">
          <div className="flex items-center gap-3 mb-2">
            <Sparkles className="h-6 w-6 text-accent" />
            <h1 className="text-2xl font-semibold text-primary">My Hunt</h1>
          </div>
          <p className="text-secondary">
            Find matching jobs and recommended contacts at your tracked companies.
          </p>
        </div>

        {/* Loading State */}
        {isLoading && (
          <div className="flex items-center justify-center py-12">
            <Spinner size="lg" />
          </div>
        )}

        {/* Error State */}
        {error && (
          <div className="text-center py-12">
            <p className="text-error">{error}</p>
          </div>
        )}

        {/* Empty State */}
        {!isLoading && !error && trackedCompanies.length === 0 && (
          <div className="text-center py-12">
            <div className="h-16 w-16 rounded-full bg-elevated flex items-center justify-center mx-auto mb-4">
              <Sparkles className="h-8 w-8 text-muted" />
            </div>
            <h3 className="text-lg font-medium text-primary mb-2">No tracked companies</h3>
            <p className="text-secondary max-w-md mx-auto">
              Start tracking companies from the Dashboard to hunt for matching jobs and contacts.
            </p>
          </div>
        )}

        {/* Company Cards */}
        {!isLoading && !error && trackedCompanies.length > 0 && (
          <div className="space-y-4">
            {trackedCompanies.map((company) => (
              <HuntCompanyCard
                key={company.id}
                company={company}
                onCompanyClick={onCompanyClick}
              />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
