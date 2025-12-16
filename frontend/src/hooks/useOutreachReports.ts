import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { DailyOutreachReport } from '@/types/outreach';

export interface OutreachReportsData {
  reports: DailyOutreachReport[];
}

export function useOutreachReports(days: number = 7) {
  const authenticatedFetch = useAuthenticatedFetch();
  const [data, setData] = useState<OutreachReportsData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchReports = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.NOTIFICATIONS.DAILY_OUTREACH_REPORTS(days));
      const result = await response.json();

      if (result.status === 'success' && result.data) {
        setData(result.data);
      } else {
        setData(null);
        setError(result.message || 'Failed to fetch outreach reports');
      }
    } catch (err) {
      setError('Failed to fetch outreach reports');
      setData(null);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, days]);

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
