import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { DashboardStats } from '@/types/dashboard';

export function useDashboardStats() {
  const authenticatedFetch = useAuthenticatedFetch();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchStats = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.DASHBOARD.STATS);
      const data = await response.json();

      if (data.status === 'success' && data.data) {
        setStats(data.data);
      } else {
        setStats(null);
        setError('Failed to fetch dashboard stats');
      }
    } catch (err) {
      setError('Failed to fetch dashboard stats');
      setStats(null);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  // Fetch on mount
  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  return {
    stats,
    isLoading,
    error,
    refetch: fetchStats,
  };
}
