/**
 * Mutation hooks for contact tracking operations.
 *
 * - trackContact: Add contact to user's relationship tracking
 * - untrackContact: Remove contact from tracking
 * - setTemperature: Set relationship warmth (cold, warm, hot)
 * - updateTracking: Update notes, tags, starred status, etc.
 */

import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

type Temperature = 'cold' | 'warm' | 'hot';

interface TrackContactParams {
  contactId: string;
  notes?: string;
}

interface SetTemperatureParams {
  contactId: string;
  temperature: Temperature;
}

interface UpdateTrackingParams {
  contactId: string;
  notes?: string;
  tags?: string[];
  isStarred?: boolean;
  howWeMet?: string;
  canReferMe?: boolean;
}

interface ContactTrackingRecord {
  id: string;
  user_id: string;
  contact_id: string;
  temperature: Temperature | null;
  enrollment_status: string | null;
  sequence_id: string | null;
  current_step: number | null;
  notes: string | null;
  tags: string[] | null;
  is_starred: boolean;
  how_we_met: string | null;
  can_refer_me: boolean | null;
  last_contacted_at: string | null;
  pending_draft_id: string | null;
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

export function useTrackContact() {
  const [state, setState] = useState<MutationState>({
    isLoading: false,
    error: null,
  });

  const authenticatedFetch = useAuthenticatedFetch();

  /**
   * Track a contact (add to user's relationship tracking)
   */
  const trackContact = useCallback(
    async ({ contactId, notes }: TrackContactParams): Promise<ContactTrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<ContactTrackingRecord>>(
          API_ENDPOINTS.TRACKING_CONTACTS.TRACK,
          {
            method: 'POST',
            body: {
              contact_id: contactId,
              notes,
            },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to track contact';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to track contact';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Untrack a contact (remove from tracking)
   */
  const untrackContact = useCallback(
    async (contactId: string): Promise<boolean> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.TRACKING_CONTACTS.UNTRACK(contactId),
          { method: 'DELETE' }
        );

        if (response.status === 'success') {
          setState({ isLoading: false, error: null });
          return true;
        } else {
          const errorMessage = response.message ?? 'Failed to untrack contact';
          setState({ isLoading: false, error: errorMessage });
          return false;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to untrack contact';
        setState({ isLoading: false, error: message });
        return false;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Set contact temperature (cold/warm/hot)
   */
  const setTemperature = useCallback(
    async ({ contactId, temperature }: SetTemperatureParams): Promise<ContactTrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<ContactTrackingRecord>>(
          API_ENDPOINTS.TRACKING_CONTACTS.SET_TEMPERATURE(contactId),
          {
            method: 'POST',
            body: { temperature },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to set temperature';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to set temperature';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Update contact tracking fields (notes, tags, starred, etc.)
   */
  const updateTracking = useCallback(
    async ({
      contactId,
      notes,
      tags,
      isStarred,
      howWeMet,
      canReferMe,
    }: UpdateTrackingParams): Promise<ContactTrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<ContactTrackingRecord>>(
          API_ENDPOINTS.TRACKING_CONTACTS.UPDATE(contactId),
          {
            method: 'PATCH',
            body: {
              notes,
              tags,
              is_starred: isStarred,
              how_we_met: howWeMet,
              can_refer_me: canReferMe,
            },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to update tracking';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to update tracking';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  return {
    trackContact,
    untrackContact,
    setTemperature,
    updateTracking,
    isLoading: state.isLoading,
    error: state.error,
  };
}
