import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

export interface DailyReport {
  id: string;
  report_date: string;
  companies_scraped: number;
  companies_matched: number;
  companies_enriched: number;
  jobs_discovered: number;
  companies: Array<{
    company_id?: string;
    name: string;
    domain: string;
    sources: string[];
    logo_url?: string;
    jobs_count?: number;
    funding_amount?: string;
    funding_round?: string;
    event_date?: string;
  }>;
  created_at: string;
}

export interface ReportsData {
  reports: DailyReport[];
  total_count: number;
}

export function useReports(limit: number = 7) {
  const authenticatedFetch = useAuthenticatedFetch();
  const [data, setData] = useState<ReportsData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchReports = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.REPORTS.DISCOVERY(limit));
      const result = await response.json();

      if (result.status === 'success' && result.data) {
        setData(result.data);
      } else {
        setData(null);
        setError(result.message || 'Failed to fetch reports');
      }
    } catch (err) {
      setError('Failed to fetch reports');
      setData(null);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, limit]);

  useEffect(() => {
    fetchReports();
  }, [fetchReports]);

  return {
    data,
    isLoading,
    error,
    refetch: fetchReports,
  };
}
