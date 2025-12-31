import { Search, X, Sparkles } from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { CompanyCard } from './CompanyCard';
import { useCompanySearch } from '@/hooks/useCompanySearch';
import type { Company } from '@/types/company';

interface CompanySearchProps {
  onTrackCompany: (companyId: string) => Promise<boolean>;
  isTracked: (companyId: string) => boolean;
  onSelectApollo: (company: Company) => void;
  isSelecting?: boolean;
}

export function CompanySearch({
  onTrackCompany,
  isTracked,
  onSelectApollo,
  isSelecting = false,
}: CompanySearchProps) {
  const {
    searchQuery,
    setSearchQuery,
    searchResults,
    isSearching,
    isApolloResults,
    clearSearch,
    removeFromResults,
    searchWithApollo,
  } = useCompanySearch();

  // Handle Enter key to trigger Apollo search
  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && searchQuery.trim()) {
      e.preventDefault();
      searchWithApollo();
    }
  };

  // Handle selecting a company - remove from results and notify parent
  const handleSelect = (company: Company) => {
    removeFromResults(company.apollo_id, company.id);
    onSelectApollo(company);
  };

  return (
    <div className="space-y-4">
      {/* Search Input */}
      <div className="relative">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted" />
        <Input
          type="text"
          placeholder="Search companies..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          onKeyDown={handleKeyDown}
          className="pl-10 pr-10"
        />
        {searchQuery && (
          <Button
            variant="ghost"
            size="icon"
            className="absolute right-1 top-1/2 -translate-y-1/2 h-8 w-8"
            onClick={clearSearch}
          >
            <X className="h-4 w-4" />
          </Button>
        )}
      </div>

      {/* Loading State */}
      {isSearching && (
        <div className="flex items-center justify-center py-8">
          <Spinner size="md" />
        </div>
      )}

      {/* Search Results */}
      {!isSearching && searchQuery && searchResults.length > 0 && (
        <div>
          <h3 className="text-sm font-medium text-secondary mb-3 flex items-center gap-2">
            {isApolloResults ? (
              <>
                <Sparkles className="w-4 h-4 text-accent" />
                Apollo Results ({searchResults.length})
              </>
            ) : (
              <>Search Results ({searchResults.length})</>
            )}
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {searchResults.map((company) => {
              const key = company.source === 'apollo'
                ? company.apollo_id
                : company.id;

              return (
                <CompanyCard
                  key={key}
                  company={company}
                  isTracked={company.id ? isTracked(company.id) : false}
                  onTrack={company.id ? () => onTrackCompany(company.id!) : undefined}
                  onSelect={() => handleSelect(company)}
                  isSelecting={isSelecting}
                />
              );
            })}
          </div>
        </div>
      )}

      {/* No Results */}
      {!isSearching && searchQuery && searchResults.length === 0 && (
        <div className="text-center py-8">
          <p className="text-secondary">No companies found for "{searchQuery}"</p>
        </div>
      )}
    </div>
  );
}
