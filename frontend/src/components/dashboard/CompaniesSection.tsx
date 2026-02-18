import { useState, useMemo } from 'react';
import { Search, Plus, ChevronDown, ChevronUp } from 'lucide-react';
import { CompanyCard } from './CompanyCard';
import type { TrackedCompany } from '@/types';

const INITIAL_DISPLAY_COUNT = 15;

interface CompaniesSectionProps {
  companies: TrackedCompany[];
  onAddCompany?: () => void;
  onUntrackCompany?: (companyId: string) => void;
}

export function CompaniesSection({ companies, onAddCompany, onUntrackCompany }: CompaniesSectionProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [showAll, setShowAll] = useState(false);

  // Sort by activity score (descending) and filter by search
  const filteredCompanies = useMemo(() => {
    const sorted = [...companies].sort((a, b) => b.activityScore - a.activityScore);

    if (!searchQuery.trim()) {
      return sorted;
    }

    const query = searchQuery.toLowerCase();
    return sorted.filter(
      (company) =>
        company.name.toLowerCase().includes(query) ||
        company.industry?.toLowerCase().includes(query) ||
        company.domain.toLowerCase().includes(query)
    );
  }, [companies, searchQuery]);

  if (companies.length === 0) {
    return (
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase">
            Your Companies
          </h2>
        </div>
        <div className="text-center p-8 rounded-lg border border-dashed border-border">
          <p className="text-foreground font-medium">Start tracking companies</p>
          <p className="text-muted-foreground text-sm mt-2 max-w-xs mx-auto">
            Add companies you're interested in to see their hiring activity, funding news, and more.
          </p>
          <button
            onClick={() => onAddCompany?.()}
            className="mt-4 px-4 py-2 bg-accent text-white rounded-md text-sm font-medium hover:bg-accent-hover transition-colors inline-flex items-center gap-2 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            Add your first company
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold tracking-widest text-muted-foreground uppercase">
          Your Companies
          <span className="ml-2 text-foreground">{companies.length}</span>
        </h2>
      </div>

      {/* Search input */}
      <div className="relative mb-4">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
        <input
          type="text"
          placeholder="Filter your companies..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="w-full pl-9 pr-4 py-2 rounded-md border border-border bg-surface text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent focus-visible:outline-none transition-colors"
        />
      </div>

      {/* Company list */}
      <div className="flex-1 overflow-y-auto space-y-3">
        {filteredCompanies.length === 0 ? (
          <div className="text-center py-8">
            <p className="text-muted-foreground text-sm">No companies match "{searchQuery}"</p>
          </div>
        ) : (
          <>
            {(showAll || searchQuery ? filteredCompanies : filteredCompanies.slice(0, INITIAL_DISPLAY_COUNT)).map((company) => (
              <CompanyCard key={company.id} company={company} onUntrack={onUntrackCompany} />
            ))}
            {!searchQuery && filteredCompanies.length > INITIAL_DISPLAY_COUNT && (
              <button
                onClick={() => setShowAll(!showAll)}
                className="w-full py-3 text-sm text-accent hover:text-accent-hover flex items-center justify-center gap-2 transition-colors cursor-pointer rounded-lg border border-border hover:bg-elevated/30"
              >
                {showAll ? (
                  <>
                    <ChevronUp className="h-4 w-4" />
                    Show less
                  </>
                ) : (
                  <>
                    <ChevronDown className="h-4 w-4" />
                    Show all {filteredCompanies.length} companies
                  </>
                )}
              </button>
            )}
          </>
        )}
      </div>

    </div>
  );
}
