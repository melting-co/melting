/**
 * Hook for updating contact tracking fields (notes, tags, etc.)
 */

import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

import type { ContactWarmth } from '@/types';

interface UpdateTrackingParams {
  notes?: string;
  tags?: string[];
  is_starred?: boolean;
  how_we_met?: string;
  can_refer_me?: boolean;
  warmth?: ContactWarmth;
}

interface ApiResponse {
  status: 'success' | 'failed';
  data?: Record<string, unknown>;
  message?: string;
}

interface UseUpdateContactTrackingResult {
  updateTracking: (contactId: string, params: UpdateTrackingParams) => Promise<boolean>;
  isUpdating: boolean;
  error: string | null;
}

export function useUpdateContactTracking(): UseUpdateContactTrackingResult {
  const [isUpdating, setIsUpdating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const updateTracking = useCallback(
    async (contactId: string, params: UpdateTrackingParams): Promise<boolean> => {
      setIsUpdating(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse>(
          API_ENDPOINTS.TRACKING_CONTACTS.UPDATE(contactId),
          {
            method: 'PATCH',
            body: params,
          }
        );

        if (response.status === 'success') {
          setIsUpdating(false);
          return true;
        } else {
          const errorMessage = response.message ?? 'Failed to update contact';
          setError(errorMessage);
          setIsUpdating(false);
          return false;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to update contact';
        setError(message);
        setIsUpdating(false);
        return false;
      }
    },
    [authenticatedFetch]
  );

  return {
    updateTracking,
    isUpdating,
    error,
  };
}
