/**
 * Hook for fetching company research reports from the API.
 *
 * Research reports are generated via Claude Desktop + MCP tools,
 * then saved to the backend. This hook fetches existing reports.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

export interface KeyFacts {
  founded?: string;
  headquarters?: string;
  team_size?: string;
  employees?: string; // Alternative to team_size from LLM
  funding_total?: string;
  funding_stage?: string;
  key_customers?: string[];
  industry?: string;
  revenue?: string;
}

export interface CompanyResearch {
  company_id: string;
  generated_at: string;
  executive_summary: string;
  key_facts?: KeyFacts;
  leadership?: string;
  products_technology?: string;
  funding_investors?: string;
  customers_use_cases?: string;
  market_competition?: string;
  culture?: string;
  strategic_outlook?: string;
  sources?: string[];
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// useCompanyResearch Hook
// =============================================================================

interface UseCompanyResearchResult {
  research: CompanyResearch | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useCompanyResearch(companyId: string | undefined): UseCompanyResearchResult {
  const [research, setResearch] = useState<CompanyResearch | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchResearch = useCallback(async () => {
    if (!companyId) {
      setResearch(null);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<CompanyResearch>>(
        API_ENDPOINTS.COMPANIES.RESEARCH(companyId)
      );

      if (response.status === 'success') {
        // data can be null if no research exists yet
        setResearch(response.data ?? null);
      } else {
        setError(response.message ?? 'Failed to fetch research');
        setResearch(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch research';
      setError(message);
      setResearch(null);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  useEffect(() => {
    fetchResearch();
  }, [fetchResearch]);

  return {
    research,
    isLoading,
    error,
    refetch: fetchResearch,
  };
}
