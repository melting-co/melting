import { useState, useCallback, useMemo } from 'react';
import {
  SignalsSection,
  CompaniesSection,
  DashboardGreeting,
  QuickStats,
  SignalCompanyModal,
} from '@/components/dashboard';
import { ProfileNudge } from '@/components/onboarding/ProfileNudge';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import {
  useTrackedCompanies,
  useAuthenticatedFetch,
  useSignals,
  useTrackCompany,
  useProfile,
} from '@/hooks';
import { API_ENDPOINTS } from '@/lib/constants';
import { Loader2, AlertCircle } from 'lucide-react';
import type { Signal } from '@/types';

export function DashboardPage() {
  const { open: openCommandPalette } = useCommandPalette();
  const { companies, isLoading, error, refetch } = useTrackedCompanies();
  const { signals, isLoading: signalsLoading, refetch: refetchSignals } = useSignals({ days: 14, limit: 50 });
  const { trackCompany } = useTrackCompany();
  const { userContext } = useProfile();
  const authenticatedFetch = useAuthenticatedFetch();

  // Modal state
  const [selectedSignal, setSelectedSignal] = useState<Signal | null>(null);

  // Compute stats from companies and signals
  const stats = useMemo(() => ({
    activeJobs: companies.reduce((sum, c) => sum + c.stats.jobs_saved, 0),
    contacts: companies.reduce((sum, c) => sum + c.stats.contacts_enrolled, 0),
    draftsReady: companies.reduce((sum, c) => sum + c.stats.drafts_pending, 0),
    signalsToday: signals.length,
  }), [companies, signals]);

  const handleTrackCompany = useCallback(
    async (companyId: string) => {
      try {
        await trackCompany({ companyId });
        await Promise.all([refetch(), refetchSignals()]);
      } catch (err) {
        console.error('Failed to track company:', err);
      }
    },
    [trackCompany, refetch, refetchSignals]
  );

  const handleUntrackCompany = useCallback(
    async (companyId: string) => {
      try {
        await authenticatedFetch(API_ENDPOINTS.TRACKING_COMPANIES.UNTRACK(companyId), {
          method: 'DELETE',
        });
        await refetch();
      } catch (err) {
        console.error('Failed to untrack company:', err);
      }
    },
    [authenticatedFetch, refetch]
  );

  const handleFindCompany = useCallback(
    (companyName: string) => {
      openCommandPalette(companyName);
    },
    [openCommandPalette]
  );

  const handleSignalClick = useCallback((signal: Signal) => {
    setSelectedSignal(signal);
  }, []);

  const handleCloseModal = useCallback(() => {
    setSelectedSignal(null);
  }, []);

  const handleTrackFromModal = useCallback(
    async (companyId: string) => {
      await handleTrackCompany(companyId);
      setSelectedSignal(null);
    },
    [handleTrackCompany]
  );

  return (
    <div className="max-w-7xl mx-auto px-6 py-8">
      {/* Greeting */}
      <DashboardGreeting firstName={userContext?.first_name} />

      {/* Quick Stats */}
      <QuickStats {...stats} />

      {/* Profile completion nudge */}
      <ProfileNudge />

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
        {/* Left column: Signals feed */}
        <div className="lg:col-span-2 space-y-4">
          {signalsLoading ? (
            <div className="h-64 flex items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : (
            <SignalsSection
              signals={signals}
              onTrackCompany={handleTrackCompany}
              onFindCompany={handleFindCompany}
              onSignalClick={handleSignalClick}
            />
          )}
        </div>

        {/* Right column: Your Companies */}
        <div className="lg:col-span-3">
          {isLoading ? (
            <div className="h-64 flex items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : error ? (
            <div className="flex flex-col items-center justify-center text-center p-6">
              <AlertCircle className="h-8 w-8 text-hot mb-2" />
              <p className="text-sm text-muted-foreground">{error}</p>
            </div>
          ) : (
            <CompaniesSection
              companies={companies}
              onAddCompany={openCommandPalette}
              onUntrackCompany={handleUntrackCompany}
            />
          )}
        </div>
      </div>

      {/* Signal Company Modal */}
      <SignalCompanyModal
        signal={selectedSignal}
        open={!!selectedSignal}
        onClose={handleCloseModal}
        onTrack={handleTrackFromModal}
        onFindCompany={handleFindCompany}
      />
    </div>
  );
}
