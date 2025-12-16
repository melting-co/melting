import { useState, useEffect, useCallback } from 'react';
import { Search, X, Globe } from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';

interface CompanyResult {
  id: string;
  name: string;
  domain?: string;
  career_page_url?: string;
}

interface ScrapeResult {
  company_id: string;
  company_name: string;
  jobs_found: number;
  career_page_url: string;
}

export function CareerPageScraper() {
  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();

  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [searchResults, setSearchResults] = useState<CompanyResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [selectedCompany, setSelectedCompany] = useState<CompanyResult | null>(null);
  const [isScraping, setIsScraping] = useState(false);
  const [scrapeResult, setScrapeResult] = useState<ScrapeResult | null>(null);

  // Debounce the search query
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(searchQuery);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  // Search companies when debounced query changes
  useEffect(() => {
    if (!debouncedQuery.trim()) {
      setSearchResults([]);
      return;
    }

    const searchCompanies = async () => {
      setIsSearching(true);
      try {
        const url = `${API_ENDPOINTS.COMPANIES.SEARCH}?query=${encodeURIComponent(debouncedQuery)}`;
        const response = await authenticatedFetch(url, { method: 'POST' });
        const data = await response.json();

        if (data.status === 'success' && Array.isArray(data.data)) {
          // Filter to only show companies with an ID (local companies)
          const localCompanies = data.data.filter((c: CompanyResult) => c.id);
          setSearchResults(localCompanies);
        } else {
          setSearchResults([]);
        }
      } catch {
        setSearchResults([]);
      } finally {
        setIsSearching(false);
      }
    };

    searchCompanies();
  }, [debouncedQuery, authenticatedFetch]);

  const handleSelectCompany = useCallback((company: CompanyResult) => {
    setSelectedCompany(company);
    setSearchQuery('');
    setSearchResults([]);
    setScrapeResult(null);
  }, []);

  const handleClearSelection = useCallback(() => {
    setSelectedCompany(null);
    setScrapeResult(null);
  }, []);

  const handleScrape = useCallback(async () => {
    if (!selectedCompany) return;

    setIsScraping(true);
    setScrapeResult(null);

    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.ADMIN.CAREER_SCRAPE(selectedCompany.id),
        { method: 'POST' }
      );
      const data = await response.json();

      if (data.status === 'success') {
        setScrapeResult(data.data);
        toast({
          title: data.message || `Scraped ${data.data.jobs_found} jobs`,
          variant: 'success',
        });
      } else {
        toast({
          title: data.message || 'Scrape failed',
          variant: 'error',
        });
      }
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : 'Failed to scrape career page',
        variant: 'error',
      });
    } finally {
      setIsScraping(false);
    }
  }, [selectedCompany, authenticatedFetch, toast]);

  return (
    <div className="bg-card rounded-lg border border-border overflow-hidden">
      <div className="px-6 py-4 border-b border-border">
        <h2 className="text-lg font-semibold flex items-center gap-2">
          <Globe className="h-5 w-5" />
          Career Page Scraper
        </h2>
        <p className="text-sm text-muted-foreground">
          Manually trigger career page scraping for a company
        </p>
      </div>

      <div className="p-6 space-y-4">
        {/* Selected Company Display */}
        {selectedCompany && (
          <div className="flex items-center justify-between bg-muted/50 rounded-lg px-4 py-3">
            <div>
              <div className="font-medium">{selectedCompany.name}</div>
              {selectedCompany.domain && (
                <div className="text-sm text-muted-foreground">{selectedCompany.domain}</div>
              )}
            </div>
            <Button variant="ghost" size="icon" onClick={handleClearSelection}>
              <X className="h-4 w-4" />
            </Button>
          </div>
        )}

        {/* Search Input (hidden when company selected) */}
        {!selectedCompany && (
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted" />
            <Input
              type="text"
              placeholder="Search for a company..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-10 pr-10"
            />
            {searchQuery && (
              <Button
                variant="ghost"
                size="icon"
                className="absolute right-1 top-1/2 -translate-y-1/2 h-8 w-8"
                onClick={() => {
                  setSearchQuery('');
                  setSearchResults([]);
                }}
              >
                <X className="h-4 w-4" />
              </Button>
            )}
          </div>
        )}

        {/* Search Loading */}
        {isSearching && (
          <div className="flex items-center justify-center py-4">
            <Spinner size="md" />
          </div>
        )}

        {/* Search Results */}
        {!isSearching && searchResults.length > 0 && (
          <div className="border border-border rounded-lg divide-y divide-border max-h-64 overflow-y-auto">
            {searchResults.map((company) => (
              <button
                key={company.id}
                className="w-full px-4 py-3 text-left hover:bg-muted/50 transition-colors"
                onClick={() => handleSelectCompany(company)}
              >
                <div className="font-medium">{company.name}</div>
                {company.domain && (
                  <div className="text-sm text-muted-foreground">{company.domain}</div>
                )}
              </button>
            ))}
          </div>
        )}

        {/* No Results */}
        {!isSearching && searchQuery && searchResults.length === 0 && (
          <div className="text-center py-4 text-muted-foreground">
            No companies found. Only tracked companies can be scraped.
          </div>
        )}

        {/* Scrape Button */}
        {selectedCompany && (
          <Button
            onClick={handleScrape}
            disabled={isScraping}
            className="w-full gap-2"
          >
            {isScraping ? (
              <>
                <Spinner size="sm" />
                Scraping... (this may take 1-2 minutes)
              </>
            ) : (
              <>
                <Globe className="h-4 w-4" />
                Scrape Career Page
              </>
            )}
          </Button>
        )}

        {/* Scrape Result */}
        {scrapeResult && (
          <div className="bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-400 rounded-lg px-4 py-3">
            <div className="font-medium">
              Scraped {scrapeResult.jobs_found} jobs from {scrapeResult.company_name}
            </div>
            {scrapeResult.career_page_url && (
              <div className="text-sm mt-1">
                <a
                  href={scrapeResult.career_page_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="underline hover:no-underline"
                >
                  {scrapeResult.career_page_url}
                </a>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
