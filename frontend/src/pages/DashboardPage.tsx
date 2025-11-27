import { Header } from '@/components/layout/Header';
import { CompanySearch } from '@/components/company/CompanySearch';
import { CompanyList } from '@/components/company/CompanyList';
import { SelectedCompanyCard } from '@/components/company/SelectedCompanyCard';
import { useTrackedCompanies } from '@/hooks/useTrackedCompanies';
import { useSelectCompany } from '@/hooks/useSelectCompany';
import type { Company } from '@/types/company';

interface DashboardPageProps {
  onCompanyClick: (companyId: string) => void;
  onNavigate: (tab: 'dashboard' | 'settings') => void;
  activeTab: 'dashboard' | 'settings';
}

export function DashboardPage({ onCompanyClick, onNavigate, activeTab }: DashboardPageProps) {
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
      <Header onNavigate={onNavigate} activeTab={activeTab} />
      <main className="max-w-7xl mx-auto p-6 space-y-8">
        {/* Company Search */}
        <section>
          <CompanySearch
            onTrackCompany={trackCompany}
            isTracked={isTracked}
            onSelectApollo={handleSelectCompany}
            isSelecting={isSelecting}
          />
        </section>

        {/* Selected Company */}
        {selectedCompany && (
          <>
            <div className="border-t border-border" />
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
          </>
        )}

        {/* Divider */}
        <div className="border-t border-border" />

        {/* Tracked Companies */}
        <section>
          <CompanyList
            companies={trackedCompanies}
            isLoading={isLoading}
            onUntrackCompany={untrackCompany}
            onCompanyClick={onCompanyClick}
          />
        </section>
      </main>
    </div>
  );
}
