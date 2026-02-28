import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TailoredResumeSummary } from '@/types';

const PAGE_SIZE = 20;

interface PaginatedResponse {
  status: 'success' | 'failed';
  data?: TailoredResumeSummary[];
  total_count?: number;
  message?: string;
}

export function useTailoredResumes() {
  const [resumes, setResumes] = useState<TailoredResumeSummary[]>([]);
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
      const url = `${API_ENDPOINTS.TRACKING_JOBS.TAILORED_RESUMES}?limit=${PAGE_SIZE}&offset=${offset}`;
      const response = await authenticatedFetch<PaginatedResponse>(url);

      if (response.status === 'success' && response.data) {
        if (append) {
          setResumes(prev => [...prev, ...response.data!]);
        } else {
          setResumes(response.data);
        }
        setTotalCount(response.total_count ?? response.data.length);
      } else {
        setError(response.message ?? 'Failed to fetch tailored resumes');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch tailored resumes');
    } finally {
      if (!append) setIsLoading(false);
      setIsLoadingMore(false);
    }
  }, [authenticatedFetch]);

  const refetch = useCallback(async () => {
    setResumes([]);
    await fetchPage(0, false);
  }, [fetchPage]);

  const loadMore = useCallback(async () => {
    await fetchPage(resumes.length, true);
  }, [fetchPage, resumes.length]);

  useEffect(() => {
    fetchPage(0, false);
  }, [fetchPage]);

  const hasMore = resumes.length < totalCount;

  return { resumes, isLoading, isLoadingMore, hasMore, error, refetch, loadMore };
}
