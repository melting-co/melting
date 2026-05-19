/**
 * Hook for fetching signals (funding/hiring news) from the API with pagination.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Signal } from '@/types';

/** Backend response shape from GET /api/signals */
interface BackendSignal {
  id: string;
  type: 'funding' | 'hiring' | 'news';
  company_id: string | null;
  company_name: string;
  company_domain: string;
  logo_url: string | null;
  title: string;
  description: string | null;
  date: string;
  url: string | null;
  isTracked: boolean;
  source: string | null;
  data: Record<string, unknown> | null;
}

interface PaginationInfo {
  total_count: number;
  offset: number;
  limit: number;
  has_more: boolean;
}

interface ApiResponse {
  status: 'success' | 'failed';
  data?: BackendSignal[];
  pagination?: PaginationInfo;
  message?: string;
}

export interface UseSignalsResult {
  signals: Signal[];
  isLoading: boolean;
  isLoadingMore: boolean;
  error: string | null;
  hasMore: boolean;
  totalCount: number;
  loadMore: () => Promise<void>;
  refetch: () => Promise<void>;
}

/**
 * Transforms backend signal to frontend Signal type.
 */
function transformSignal(backend: BackendSignal): Signal {
  return {
    id: backend.id,
    type: backend.type,
    company_id: backend.company_id,
    company_name: backend.company_name,
    company_domain: backend.company_domain,
    logo_url: backend.logo_url ?? undefined,
    title: backend.title,
    description: backend.description ?? undefined,
    date: backend.date,
    url: backend.url ?? undefined,
    isTracked: backend.isTracked,
    source: backend.source ?? undefined,
    data: backend.data ?? undefined,
  };
}

export type SignalTypeFilter = 'all' | 'hiring' | 'funding' | 'news';

interface UseSignalsOptions {
  days?: number;
  limit?: number;
  signalType?: SignalTypeFilter;
  source?: string;
}

export function useSignals(options: UseSignalsOptions = {}): UseSignalsResult {
  const { days, limit = 50, signalType = 'all', source } = options;
  const [signals, setSignals] = useState<Signal[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [totalCount, setTotalCount] = useState(0);
  const offsetRef = useRef(0);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchSignals = useCallback(async (isLoadMore = false) => {
    if (isLoadMore) {
      setIsLoadingMore(true);
    } else {
      setIsLoading(true);
      offsetRef.current = 0;
    }
    setError(null);

    try {
      let url = `${API_ENDPOINTS.SIGNALS.RECENT}?limit=${limit}&offset=${offsetRef.current}`;
      if (days !== undefined) {
        url += `&days=${days}`;
      }
      if (signalType !== 'all') {
        url += `&signal_type=${signalType}`;
      }
      if (source && source !== 'all') {
        url += `&source=${encodeURIComponent(source)}`;
      }
      const response = await authenticatedFetch<ApiResponse>(url);

      if (response.status === 'success' && response.data) {
        const transformed = response.data.map(transformSignal);

        if (isLoadMore) {
          setSignals(prev => [...prev, ...transformed]);
        } else {
          setSignals(transformed);
        }

        if (response.pagination) {
          setHasMore(response.pagination.has_more);
          setTotalCount(response.pagination.total_count);
          offsetRef.current = response.pagination.offset + response.data.length;
        } else {
          setHasMore(false);
          setTotalCount(transformed.length);
        }
      } else {
        setError(response.message ?? 'Failed to fetch signals');
        if (!isLoadMore) {
          setSignals([]);
        }
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch signals';
      setError(message);
      if (!isLoadMore) {
        setSignals([]);
      }
    } finally {
      setIsLoading(false);
      setIsLoadingMore(false);
    }
  }, [authenticatedFetch, days, limit, signalType, source]);

  const loadMore = useCallback(async () => {
    if (!hasMore || isLoadingMore) return;
    await fetchSignals(true);
  }, [fetchSignals, hasMore, isLoadingMore]);

  const refetch = useCallback(async () => {
    await fetchSignals(false);
  }, [fetchSignals]);

  // Fetch on mount and when filters change
  useEffect(() => {
    fetchSignals(false);
  }, [fetchSignals]);

  return {
    signals,
    isLoading,
    isLoadingMore,
    error,
    hasMore,
    totalCount,
    loadMore,
    refetch,
  };
}
