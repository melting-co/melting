import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

export interface SourceStat {
  source: string;
  total: number;
  new_count: number;
  match_count: number;
}

interface ApiResponse {
  status: 'success' | 'failed';
  source_stats?: SourceStat[];
  message?: string;
}

interface UseSourceStatsResult {
  stats: SourceStat[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useSourceStats(days: number = 30): UseSourceStatsResult {
  const [stats, setStats] = useState<SourceStat[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchStats = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse>(
        `${API_ENDPOINTS.SIGNALS.RECENT}?days=${days}&limit=0&include_source_stats=true`
      );

      if (response.status === 'success' && response.source_stats) {
        setStats(response.source_stats);
      } else {
        setError(response.message ?? 'Failed to fetch source stats');
        setStats([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch source stats';
      setError(message);
      setStats([]);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, days]);

  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  return { stats, isLoading, error, refetch: fetchStats };
}
