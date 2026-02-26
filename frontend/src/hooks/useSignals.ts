/**
 * Hook for fetching signals (funding/hiring news) from the API.
 */

import { useState, useEffect, useCallback } from 'react';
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

interface ApiResponse {
  status: 'success' | 'failed';
  data?: BackendSignal[];
  message?: string;
}

interface UseSignalsResult {
  signals: Signal[];
  isLoading: boolean;
  error: string | null;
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
}

export function useSignals(options: UseSignalsOptions = {}): UseSignalsResult {
  const { days = 14, limit = 50, signalType = 'all' } = options;
  const [signals, setSignals] = useState<Signal[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchSignals = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      let url = `${API_ENDPOINTS.SIGNALS.RECENT}?days=${days}&limit=${limit}`;
      if (signalType !== 'all') {
        url += `&signal_type=${signalType}`;
      }
      const response = await authenticatedFetch<ApiResponse>(url);

      if (response.status === 'success' && response.data) {
        const transformed = response.data.map(transformSignal);
        setSignals(transformed);
      } else {
        setError(response.message ?? 'Failed to fetch signals');
        setSignals([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch signals';
      setError(message);
      setSignals([]);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, days, limit, signalType]);

  useEffect(() => {
    fetchSignals();
  }, [fetchSignals]);

  return {
    signals,
    isLoading,
    error,
    refetch: fetchSignals,
  };
}
