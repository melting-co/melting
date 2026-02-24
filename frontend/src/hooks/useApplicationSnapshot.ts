import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { ApplicationSnapshot } from '@/types';

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export function useApplicationSnapshot(jobId: string | undefined) {
  const [snapshot, setSnapshot] = useState<ApplicationSnapshot | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchSnapshot = useCallback(async () => {
    if (!jobId) {
      setSnapshot(null);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<ApplicationSnapshot>>(
        API_ENDPOINTS.TRACKING_JOBS.SNAPSHOT(jobId)
      );

      if (response.status === 'success' && response.data) {
        setSnapshot(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch application snapshot');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch snapshot');
    } finally {
      setIsLoading(false);
    }
  }, [jobId, authenticatedFetch]);

  return { snapshot, isLoading, error, fetch: fetchSnapshot };
}
