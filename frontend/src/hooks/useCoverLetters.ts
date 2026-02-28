import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { CoverLetterSummary } from '@/types';

const PAGE_SIZE = 20;

interface PaginatedResponse {
  status: 'success' | 'failed';
  data?: CoverLetterSummary[];
  total_count?: number;
  message?: string;
}

export function useCoverLetters() {
  const [coverLetters, setCoverLetters] = useState<CoverLetterSummary[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchPage = useCallback(async (offset: number, append: boolean) => {
    if (append) {
      setIsLoadingMore(true);
    } else {
      setIsLoading(true);
    }
    setError(null);

    try {
      const url = `${API_ENDPOINTS.TRACKING_JOBS.COVER_LETTERS}?limit=${PAGE_SIZE}&offset=${offset}`;
      const response = await authenticatedFetch<PaginatedResponse>(url);

      if (response.status === 'success' && response.data) {
        if (append) {
          setCoverLetters(prev => [...prev, ...response.data!]);
        } else {
          setCoverLetters(response.data);
        }
        setTotalCount(response.total_count ?? response.data.length);
      } else {
        setError(response.message ?? 'Failed to fetch cover letters');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch cover letters');
    } finally {
      if (!append) setIsLoading(false);
      setIsLoadingMore(false);
    }
  }, [authenticatedFetch]);

  const refetch = useCallback(async () => {
    setCoverLetters([]);
    await fetchPage(0, false);
  }, [fetchPage]);

  const loadMore = useCallback(async () => {
    await fetchPage(coverLetters.length, true);
  }, [fetchPage, coverLetters.length]);

  useEffect(() => {
    fetchPage(0, false);
  }, [fetchPage]);

  const hasMore = coverLetters.length < totalCount;

  return { coverLetters, isLoading, isLoadingMore, hasMore, error, refetch, loadMore };
}
