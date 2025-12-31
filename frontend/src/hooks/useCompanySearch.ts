import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Company } from '@/types/company';

export function useCompanySearch() {
  const authenticatedFetch = useAuthenticatedFetch();
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [searchResults, setSearchResults] = useState<Company[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Track if we've done an Apollo search for the current query
  const lastApolloQuery = useRef<string>('');

  // Check if results are from Apollo (not local DB)
  const isApolloResults = useMemo(() => {
    return searchResults.length > 0 && searchResults[0]?.source === 'apollo';
  }, [searchResults]);

  // Debounce the search query
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(searchQuery);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  // Core search function
  const performSearch = useCallback(async (query: string, includeApollo: boolean) => {
    if (!query.trim()) {
      setSearchResults([]);
      return;
    }

    setIsSearching(true);
    setError(null);

    try {
      const url = `${API_ENDPOINTS.COMPANIES.SEARCH}?query=${encodeURIComponent(query)}&include_apollo=${includeApollo}`;
      const response = await authenticatedFetch(url, {
        method: 'POST',
      });

      const data = await response.json();

      if (data.status === 'success' && Array.isArray(data.data)) {
        setSearchResults(data.data);
      } else {
        setSearchResults([]);
      }
    } catch (err) {
      setError('Failed to search companies');
      setSearchResults([]);
    } finally {
      setIsSearching(false);
    }
  }, [authenticatedFetch]);

  // Typeahead search (local DB only) when debounced query changes
  useEffect(() => {
    if (!debouncedQuery.trim()) {
      setSearchResults([]);
      return;
    }

    // Only do local search if we haven't already done Apollo for this query
    if (lastApolloQuery.current !== debouncedQuery) {
      performSearch(debouncedQuery, false);
    }
  }, [debouncedQuery, performSearch]);

  // Explicit search with Apollo (called on Enter/Search button)
  const searchWithApollo = useCallback(() => {
    if (searchQuery.trim()) {
      lastApolloQuery.current = searchQuery;
      performSearch(searchQuery, true);
    }
  }, [searchQuery, performSearch]);

  const clearSearch = useCallback(() => {
    setSearchQuery('');
    setSearchResults([]);
    lastApolloQuery.current = '';
  }, []);

  // Remove a company from results (e.g., when selected)
  const removeFromResults = useCallback((apolloId?: string, companyId?: string) => {
    setSearchResults(prev => prev.filter(c => {
      if (apolloId && c.apollo_id === apolloId) return false;
      if (companyId && c.id === companyId) return false;
      return true;
    }));
  }, []);

  return {
    searchQuery,
    setSearchQuery,
    searchResults,
    isSearching,
    isApolloResults,
    error,
    clearSearch,
    removeFromResults,
    searchWithApollo,
  };
}
