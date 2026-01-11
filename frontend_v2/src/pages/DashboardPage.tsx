import { SignalsSection, CompaniesSection } from '@/components/dashboard';
import { mockTrackedCompanies, mockSignals } from '@/mocks';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';

export function DashboardPage() {
  const { open: openCommandPalette } = useCommandPalette();

  return (
    <div className="h-[calc(100vh-64px)] max-w-7xl mx-auto px-6 py-6">
      <div className="h-full grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left column: Signals feed */}
        <div className="min-h-0 overflow-hidden rounded-lg border border-border bg-background p-4">
          <SignalsSection signals={mockSignals} />
        </div>

        {/* Right column: Your Companies */}
        <div className="min-h-0 overflow-hidden rounded-lg border border-border bg-background p-4">
          <CompaniesSection
            companies={mockTrackedCompanies}
            onAddCompany={openCommandPalette}
          />
        </div>
      </div>
    </div>
  );
}
