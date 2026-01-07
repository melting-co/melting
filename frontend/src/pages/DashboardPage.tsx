import { useRef } from 'react';
import { Header } from '@/components/layout/Header';
import { CompanySearch } from '@/components/company/CompanySearch';
import { CompanyList } from '@/components/company/CompanyList';
import { SelectedCompanyCard } from '@/components/company/SelectedCompanyCard';
import { ApplicationStats } from '@/components/dashboard/ApplicationStats';
import { ActivityFeed } from '@/components/dashboard/ActivityFeed';
import { OutreachReportWidget } from '@/components/dashboard/OutreachReportWidget';
import { useTrackedCompanies } from '@/hooks/useTrackedCompanies';
import { useSelectCompany } from '@/hooks/useSelectCompany';
import { useDashboardStats } from '@/hooks/useDashboardStats';
import { useOutreachReports } from '@/hooks/useOutreachReports';
import { useNotificationsByCompany } from '@/hooks/useNotifications';
import type { Company } from '@/types/company';

interface DashboardPageProps {
  onCompanyClick: (companyId: string, highlightContactId?: string) => void;
  onNavigate: (tab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile') => void;
  activeTab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile';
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
  const { data: outreachData, isLoading: outreachLoading } = useOutreachReports();
  const { countsByCompany } = useNotificationsByCompany();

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
            notificationCounts={countsByCompany}
          />
        </section>

        {/* Outreach Report Widget */}
        <section>
          <OutreachReportWidget
            reports={outreachData?.reports || []}
            isLoading={outreachLoading}
            onContactClick={onCompanyClick}
          />
        </section>

        {/* Activity Feed */}
        {!statsLoading && stats && (
          <section>
            <ActivityFeed activities={stats.recent_activity} />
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
