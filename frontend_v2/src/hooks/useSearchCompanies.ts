/**
 * Hook for searching companies via the API.
 *
 * - Debounced search as user types
 * - Supports local DB search and Apollo search
 * - Can create company by domain if not found
 */

import { useState, useCallback, useRef, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

interface CompanySearchResult {
  id: string;
  name: string;
  domain: string | null;
  industry: string | null;
  location: string | null;
  logo_url: string | null;
  source: 'local' | 'apollo';
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// useSearchCompanies Hook
// =============================================================================

export function useSearchCompanies() {
  const [results, setResults] = useState<CompanySearchResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();
  const debounceRef = useRef<NodeJS.Timeout | null>(null);

  /**
   * Search companies by query (debounced).
   * First searches local DB, optionally includes Apollo.
   */
  const search = useCallback(
    (query: string, includeApollo = false) => {
      // Clear previous debounce
      if (debounceRef.current) {
        clearTimeout(debounceRef.current);
      }

      // Clear results for empty query
      if (!query.trim()) {
        setResults([]);
        setIsSearching(false);
        return;
      }

      setIsSearching(true);

      // Debounce the search
      debounceRef.current = setTimeout(async () => {
        try {
          const params = new URLSearchParams({
            q: query.trim(),
            limit: '10',
            include_apollo: includeApollo.toString(),
          });

          const response = await authenticatedFetch<ApiResponse<CompanySearchResult[]>>(
            `${API_ENDPOINTS.COMPANIES.SEARCH}?${params}`
          );

          if (response.status === 'success' && response.data) {
            setResults(response.data);
            setError(null);
          } else {
            setResults([]);
            setError(response.message ?? 'Search failed');
          }
        } catch (err) {
          const message = err instanceof Error ? err.message : 'Search failed';
          setError(message);
          setResults([]);
        } finally {
          setIsSearching(false);
        }
      }, 300); // 300ms debounce
    },
    [authenticatedFetch]
  );

  /**
   * Clear search results
   */
  const clearResults = useCallback(() => {
    if (debounceRef.current) {
      clearTimeout(debounceRef.current);
    }
    setResults([]);
    setIsSearching(false);
    setError(null);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (debounceRef.current) {
        clearTimeout(debounceRef.current);
      }
    };
  }, []);

  return {
    results,
    isSearching,
    error,
    search,
    clearResults,
  };
}

// =============================================================================
// useCreateCompany Hook
// =============================================================================

interface CreatedCompany {
  id: string;
  name: string;
  domain: string;
  [key: string]: unknown;
}

export function useCreateCompany() {
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  /**
   * Create a company by domain (or return existing if already exists)
   */
  const createCompany = useCallback(
    async (domain: string): Promise<CreatedCompany | null> => {
      setIsCreating(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<CreatedCompany>>(
          API_ENDPOINTS.COMPANIES.CREATE,
          {
            method: 'POST',
            body: { domain },
          }
        );

        if (response.status === 'success' && response.data) {
          return response.data;
        } else {
          setError(response.message ?? 'Failed to create company');
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to create company';
        setError(message);
        return null;
      } finally {
        setIsCreating(false);
      }
    },
    [authenticatedFetch]
  );

  return {
    createCompany,
    isCreating,
    error,
  };
}
