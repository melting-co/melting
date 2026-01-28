import { useCallback } from 'react';
import { SignalsSection, CompaniesSection } from '@/components/dashboard';
import { ProfileNudge } from '@/components/onboarding/ProfileNudge';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import { useTrackedCompanies, useAuthenticatedFetch, useSignals, useTrackCompany } from '@/hooks';
import { API_ENDPOINTS } from '@/lib/constants';
import { Loader2, AlertCircle } from 'lucide-react';

export function DashboardPage() {
  const { open: openCommandPalette } = useCommandPalette();
  const { companies, isLoading, error, refetch } = useTrackedCompanies();
  const { signals, isLoading: signalsLoading, refetch: refetchSignals } = useSignals({ days: 14, limit: 50 });
  const { trackCompany } = useTrackCompany();
  const authenticatedFetch = useAuthenticatedFetch();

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

  return (
    <div className="h-[calc(100vh-64px)] max-w-7xl mx-auto px-6 py-6 flex flex-col">
      {/* Profile completion nudge */}
      <ProfileNudge />

      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left column: Signals feed */}
        <div className="min-h-0 overflow-hidden rounded-lg border border-border bg-background p-4">
          {signalsLoading ? (
            <div className="h-full flex items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted" />
            </div>
          ) : (
            <SignalsSection signals={signals} onTrackCompany={handleTrackCompany} onFindCompany={handleFindCompany} />
          )}
        </div>

        {/* Right column: Your Companies */}
        <div className="min-h-0 overflow-hidden rounded-lg border border-border bg-background p-4">
          {isLoading ? (
            <div className="h-full flex items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted" />
            </div>
          ) : error ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-6">
              <AlertCircle className="h-8 w-8 text-error mb-2" />
              <p className="text-sm text-secondary">{error}</p>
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
    </div>
  );
}
