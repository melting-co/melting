import { useRef } from 'react';
import { Header } from '@/components/layout/Header';
import { CompanySearch } from '@/components/company/CompanySearch';
import { CompanyList } from '@/components/company/CompanyList';
import { SelectedCompanyCard } from '@/components/company/SelectedCompanyCard';
import { ApplicationStats } from '@/components/dashboard/ApplicationStats';
import { ActivityFeed } from '@/components/dashboard/ActivityFeed';
import { QuickActions } from '@/components/dashboard/QuickActions';
import { useTrackedCompanies } from '@/hooks/useTrackedCompanies';
import { useSelectCompany } from '@/hooks/useSelectCompany';
import { useDashboardStats } from '@/hooks/useDashboardStats';
import type { Company } from '@/types/company';

interface DashboardPageProps {
  onCompanyClick: (companyId: string) => void;
  onNavigate: (tab: 'dashboard' | 'settings' | 'admin') => void;
  activeTab: 'dashboard' | 'settings' | 'admin';
  isAdmin?: boolean;
}

export function DashboardPage({ onCompanyClick, onNavigate, activeTab, isAdmin = false }: DashboardPageProps) {
  const searchRef = useRef<HTMLElement>(null);

  const {
    trackedCompanies,
    isLoading,
    trackCompany,
    untrackCompany,
    isTracked,
    refetch,
  } = useTrackedCompanies();

  const {
    selectedCompany,
    isSelecting,
    selectApolloCompany,
    selectLocalCompany,
    clearSelection,
  } = useSelectCompany();

  const { stats, isLoading: statsLoading } = useDashboardStats();

  // Handle selecting a company from search results
  const handleSelectCompany = async (company: Company) => {
    if (company.source === 'apollo' && company.apollo_id && company.domain) {
      // Apollo result - need to enrich and save
      await selectApolloCompany(company.apollo_id, company.domain);
    } else if (company.source === 'local') {
      // Local result - just select it
      selectLocalCompany(company);
    }
  };

  // Handle tracking the selected company
  const handleTrackSelected = async () => {
    if (selectedCompany?.id) {
      const success = await trackCompany(selectedCompany.id);
      if (success) {
        clearSelection();
        await refetch();
      }
    }
  };

  // Scroll to search section
  const handleTrackCompanyClick = () => {
    searchRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  // Get draft message count from stats
  const draftMessagesCount = stats?.messages.by_status['draft'] ?? 0;

  return (
    <div className="min-h-screen bg-background">
      <Header onNavigate={onNavigate} activeTab={activeTab} isAdmin={isAdmin} />
      <main className="max-w-7xl mx-auto p-6 space-y-6">
        {/* Company Search - Top of page */}
        <section ref={searchRef}>
          <CompanySearch
            onTrackCompany={trackCompany}
            isTracked={isTracked}
            onSelectApollo={handleSelectCompany}
            isSelecting={isSelecting}
          />
        </section>

        {/* Selected Company */}
        {selectedCompany && (
          <section>
            <h3 className="text-sm font-medium text-secondary mb-3">
              Selected Company
            </h3>
            <SelectedCompanyCard
              company={selectedCompany}
              isTracked={selectedCompany.id ? isTracked(selectedCompany.id) : false}
              onTrack={handleTrackSelected}
              onClose={clearSelection}
            />
          </section>
        )}

        {/* Tracked Companies - Expandable */}
        <section>
          <CompanyList
            companies={trackedCompanies}
            isLoading={isLoading}
            onUntrackCompany={untrackCompany}
            onCompanyClick={onCompanyClick}
          />
        </section>

        {/* Activity and Quick Actions - Expandable */}
        {!statsLoading && stats && (
          <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2">
              <ActivityFeed activities={stats.recent_activity} />
            </div>
            <div>
              <QuickActions
                onTrackCompany={handleTrackCompanyClick}
                draftMessagesCount={draftMessagesCount}
              />
            </div>
          </section>
        )}

        {/* Stats Overview - Bottom of page */}
        {!statsLoading && stats && (
          <section>
            <ApplicationStats
              companies={stats.companies}
              jobs={stats.jobs}
              contacts={stats.contacts}
              messages={stats.messages}
            />
          </section>
        )}
      </main>
    </div>
  );
}
