import { useState, useCallback, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { NotificationCounts } from '@/types/pursuit';

// Per-company notification counts
export type CompanyNotificationCounts = Record<string, NotificationCounts>;

interface UseNotificationsByCompanyReturn {
  countsByCompany: CompanyNotificationCounts;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

/**
 * Hook to fetch notification counts grouped by company.
 * Polls every 60 seconds to keep counts updated.
 */
export function useNotificationsByCompany(): UseNotificationsByCompanyReturn {
  const [countsByCompany, setCountsByCompany] = useState<CompanyNotificationCounts>({});
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchNotifications = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.SEQUENCE.NOTIFICATIONS_BY_COMPANY);
      if (response.ok) {
        const result = await response.json();
        setCountsByCompany(result.data || {});
      } else {
        throw new Error('Failed to fetch notifications');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch notifications';
      setError(message);
      console.error('Failed to fetch notifications by company:', err);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  // Fetch on mount
  useEffect(() => {
    fetchNotifications();
  }, [fetchNotifications]);

  // Poll every 60 seconds
  useEffect(() => {
    const interval = setInterval(fetchNotifications, 60000);
    return () => clearInterval(interval);
  }, [fetchNotifications]);

  return {
    countsByCompany,
    isLoading,
    error,
    refetch: fetchNotifications,
  };
}
