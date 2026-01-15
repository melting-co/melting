/**
 * Mutation hooks for company tracking operations.
 *
 * - trackCompany: Add company to user's tracking list
 * - untrackCompany: Remove company from tracking list
 * - updateInterest: Change interest level (interested, priority, paused, not_interested)
 * - updateNotes: Update notes for a tracked company
 */

import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

type InterestLevel = 'interested' | 'priority' | 'paused' | 'not_interested';

interface TrackCompanyParams {
  companyId: string;
  interestLevel?: InterestLevel;
  notes?: string;
}

interface UpdateInterestParams {
  companyId: string;
  interestLevel: InterestLevel;
}

interface UpdateNotesParams {
  companyId: string;
  notes: string;
}

interface TrackingRecord {
  id: string;
  user_id: string;
  company_id: string;
  interest_level: InterestLevel;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface MutationState {
  isLoading: boolean;
  error: string | null;
}

// =============================================================================
// Hook
// =============================================================================

export function useTrackCompany() {
  const [state, setState] = useState<MutationState>({
    isLoading: false,
    error: null,
  });

  const authenticatedFetch = useAuthenticatedFetch();

  /**
   * Track a company (add to user's tracking list)
   */
  const trackCompany = useCallback(
    async ({ companyId, interestLevel = 'interested', notes }: TrackCompanyParams): Promise<TrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<TrackingRecord>>(
          API_ENDPOINTS.TRACKING_COMPANIES.TRACK,
          {
            method: 'POST',
            body: {
              company_id: companyId,
              interest_level: interestLevel,
              notes,
            },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to track company';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to track company';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Untrack a company (remove from tracking list)
   */
  const untrackCompany = useCallback(
    async (companyId: string): Promise<boolean> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.TRACKING_COMPANIES.UNTRACK(companyId),
          { method: 'DELETE' }
        );

        if (response.status === 'success') {
          setState({ isLoading: false, error: null });
          return true;
        } else {
          const errorMessage = response.message ?? 'Failed to untrack company';
          setState({ isLoading: false, error: errorMessage });
          return false;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to untrack company';
        setState({ isLoading: false, error: message });
        return false;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Update interest level for a tracked company
   */
  const updateInterest = useCallback(
    async ({ companyId, interestLevel }: UpdateInterestParams): Promise<TrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<TrackingRecord>>(
          API_ENDPOINTS.TRACKING_COMPANIES.UPDATE_INTEREST(companyId),
          {
            method: 'PATCH',
            body: { interest_level: interestLevel },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to update interest level';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to update interest level';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Update notes for a tracked company
   */
  const updateNotes = useCallback(
    async ({ companyId, notes }: UpdateNotesParams): Promise<TrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<TrackingRecord>>(
          API_ENDPOINTS.TRACKING_COMPANIES.UPDATE_NOTES(companyId),
          {
            method: 'PATCH',
            body: { notes },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to update notes';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to update notes';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  return {
    trackCompany,
    untrackCompany,
    updateInterest,
    updateNotes,
    isLoading: state.isLoading,
    error: state.error,
  };
}
