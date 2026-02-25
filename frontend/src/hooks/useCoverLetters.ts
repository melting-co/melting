import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { CoverLetterSummary } from '@/types';

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export function useCoverLetters() {
  const [coverLetters, setCoverLetters] = useState<CoverLetterSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchCoverLetters = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<CoverLetterSummary[]>>(
        API_ENDPOINTS.TRACKING_JOBS.COVER_LETTERS
      );

      if (response.status === 'success' && response.data) {
        setCoverLetters(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch cover letters');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch cover letters');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchCoverLetters();
  }, [fetchCoverLetters]);

  return { coverLetters, isLoading, error, refetch: fetchCoverLetters };
}
