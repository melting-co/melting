/**
 * Hook for fetching all pending drafts across all contacts.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export interface PendingDraft {
  id: string;
  contact_id: string;
  contact: {
    first_name: string;
    last_name: string;
    email: string;
    title?: string;
    company_name: string;
    company_id?: string;
  };
  sequence: {
    name: string;
    step: number;
    total_steps: number;
  };
  subject: string;
  body: string;
  created_at: string;
}

interface UsePendingDraftsResult {
  drafts: PendingDraft[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function usePendingDrafts(): UsePendingDraftsResult {
  const [drafts, setDrafts] = useState<PendingDraft[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchDrafts = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<PendingDraft[]>>(
        API_ENDPOINTS.TRACKING_CONTACTS.DRAFTS
      );

      if (response.status === 'success' && response.data) {
        setDrafts(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch drafts');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch drafts';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchDrafts();
  }, [fetchDrafts]);

  return {
    drafts,
    isLoading,
    error,
    refetch: fetchDrafts,
  };
}
