import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

interface DayBreakdown {
  application?: number;
  email?: number;
  task?: number;
  contact?: number;
}

export interface DayActivity {
  date: string;
  total: number;
  breakdown: DayBreakdown;
}

export interface DailyActivityData {
  today: {
    total: number;
    breakdown: DayBreakdown;
  };
  streak: number;
  days: DayActivity[];
}

interface ApiResponse {
  status: 'success' | 'failed';
  data?: DailyActivityData;
  message?: string;
}

interface UseDailyActivityResult {
  data: DailyActivityData | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useDailyActivity(days: number = 7): UseDailyActivityResult {
  const [data, setData] = useState<DailyActivityData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchActivity = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse>(
        `${API_ENDPOINTS.SIGNALS.DAILY_ACTIVITY}?days=${days}`
      );

      if (response.status === 'success' && response.data) {
        setData(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch daily activity');
        setData(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch daily activity';
      setError(message);
      setData(null);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, days]);

  useEffect(() => {
    fetchActivity();
  }, [fetchActivity]);

  return { data, isLoading, error, refetch: fetchActivity };
}
