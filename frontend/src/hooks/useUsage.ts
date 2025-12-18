import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  UserUsageData,
  PlatformUsageData,
  ServiceUserBreakdown,
  ServiceType,
  UsagePeriod,
} from '@/types/usage';

/**
 * Hook to fetch user's own usage data
 */
export function useUserUsage(period: UsagePeriod = 'month') {
  const authenticatedFetch = useAuthenticatedFetch();
  const [usage, setUsage] = useState<UserUsageData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchUsage = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await authenticatedFetch(
        `${API_ENDPOINTS.USAGE.ME}?period=${period}`
      );
      const data = await response.json();
      if (data.status === 'success') {
        setUsage(data.data);
      } else {
        setError(data.message || 'Failed to load usage data');
      }
    } catch (err) {
      setError('Failed to load usage data');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, period]);

  useEffect(() => {
    fetchUsage();
  }, [fetchUsage]);

  return { usage, isLoading, error, refetch: fetchUsage };
}

/**
 * Hook to fetch platform-wide usage stats (admin only)
 */
export function useAdminUsage(period: UsagePeriod = 'month') {
  const authenticatedFetch = useAuthenticatedFetch();
  const [usage, setUsage] = useState<PlatformUsageData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchUsage = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await authenticatedFetch(
        `${API_ENDPOINTS.ADMIN.USAGE}?period=${period}`
      );
      const data = await response.json();
      if (data.status === 'success') {
        setUsage(data.data);
      } else {
        setError(data.message || 'Failed to load platform usage');
      }
    } catch (err) {
      setError('Failed to load platform usage');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, period]);

  useEffect(() => {
    fetchUsage();
  }, [fetchUsage]);

  return { usage, isLoading, error, refetch: fetchUsage };
}

/**
 * Hook to fetch per-user breakdown for a specific service (admin only)
 */
export function useAdminUserBreakdown(
  service: ServiceType,
  period: UsagePeriod = 'month'
) {
  const authenticatedFetch = useAuthenticatedFetch();
  const [breakdown, setBreakdown] = useState<ServiceUserBreakdown | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchBreakdown = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await authenticatedFetch(
        `${API_ENDPOINTS.ADMIN.USAGE_BY_USER(service)}?period=${period}`
      );
      const data = await response.json();
      if (data.status === 'success') {
        setBreakdown(data.data);
      } else {
        setError(data.message || 'Failed to load user breakdown');
      }
    } catch (err) {
      setError('Failed to load user breakdown');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, service, period]);

  useEffect(() => {
    fetchBreakdown();
  }, [fetchBreakdown]);

  return { breakdown, isLoading, error, refetch: fetchBreakdown };
}
