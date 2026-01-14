/**
 * useSequences Hook
 *
 * Fetches the sequence for a specific company.
 * Each company has at most one sequence.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

export interface SequenceStep {
  step_number: number;
  delay_days: number;
  template_id?: string;
  description: string;
  email_type?: string;
}

export interface Sequence {
  id: string;
  user_id: string;
  company_id: string;
  name: string;
  status: 'draft' | 'active' | 'paused' | 'completed';
  steps: SequenceStep[];
  enrolled_count: number;
  completed_count: number;
  responded_count: number;
  created_at: string;
  updated_at: string;
}

interface UseSequencesResult {
  sequence: Sequence | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export function useSequences(companyId: string | undefined): UseSequencesResult {
  const [sequence, setSequence] = useState<Sequence | null>(null);
  const [isLoading, setIsLoading] = useState(!!companyId);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchSequence = useCallback(async () => {
    if (!companyId) return;

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<Sequence>>(
        API_ENDPOINTS.SEQUENCES.GET_FOR_COMPANY(companyId)
      );

      if (response.status === 'success') {
        // API returns {status: 'success', data: null} when no sequence exists
        setSequence(response.data || null);
      } else {
        setError(response.message || 'Failed to fetch sequence');
      }
    } catch (err) {
      // 404 means no sequence exists - not an error
      if (err instanceof Error && err.message.includes('404')) {
        setSequence(null);
      } else {
        setError(err instanceof Error ? err.message : 'Failed to fetch sequence');
      }
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  useEffect(() => {
    fetchSequence();
  }, [fetchSequence]);

  return { sequence, isLoading, error, refetch: fetchSequence };
}
