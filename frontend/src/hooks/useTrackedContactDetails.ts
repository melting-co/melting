/**
 * Hook to fetch tracking details for a specific contact.
 *
 * Returns the tracking record including notes, tags, etc.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

import type { ContactWarmth } from '@/types';

interface TrackingDetails {
  id: string;
  contact_id: string;
  notes: string | null;
  tags: string[] | null;
  is_starred: boolean;
  how_we_met: string | null;
  can_refer_me: boolean;
  temperature: string | null;
  warmth: ContactWarmth;
  enrollment_status: string | null;
  is_enrolled: boolean;
  created_at: string;
  updated_at: string;
}

// API returns nested structure with tracking data inside
interface ApiResponseData {
  id: string;
  tracking: {
    id: string;
    status: string | null;
    warmth: ContactWarmth;
    sequence_id: string | null;
    sequence_step: number;
    notes: string | null;
    is_enrolled: boolean;
    last_contact_at: string | null;
  };
  created_at: string;
}

interface ApiResponse {
  status: 'success' | 'failed';
  data?: ApiResponseData;
  message?: string;
}

interface UseTrackedContactDetailsResult {
  tracking: TrackingDetails | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useTrackedContactDetails(
  contactId: string | undefined,
  isTracked: boolean
): UseTrackedContactDetailsResult {
  const [tracking, setTracking] = useState<TrackingDetails | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTrackingDetails = useCallback(async () => {
    if (!contactId || !isTracked) {
      setTracking(null);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse>(
        API_ENDPOINTS.TRACKING_CONTACTS.GET(contactId)
      );

      if (response.status === 'success' && response.data) {
        // Transform nested API response to flat TrackingDetails
        const apiData = response.data;
        const trackingData: TrackingDetails = {
          id: apiData.tracking.id,
          contact_id: apiData.id,
          notes: apiData.tracking.notes,
          tags: null, // Not returned by this endpoint
          is_starred: false, // Not returned by this endpoint
          how_we_met: null, // Not returned by this endpoint
          can_refer_me: false, // Not returned by this endpoint
          temperature: apiData.tracking.warmth,
          warmth: apiData.tracking.warmth,
          enrollment_status: apiData.tracking.status,
          is_enrolled: apiData.tracking.is_enrolled,
          created_at: apiData.created_at,
          updated_at: apiData.created_at, // Use created_at as fallback
        };
        setTracking(trackingData);
      } else {
        setError(response.message ?? 'Failed to fetch tracking details');
        setTracking(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch tracking details';
      setError(message);
      setTracking(null);
    } finally {
      setIsLoading(false);
    }
  }, [contactId, isTracked, authenticatedFetch]);

  useEffect(() => {
    fetchTrackingDetails();
  }, [fetchTrackingDetails]);

  return {
    tracking,
    isLoading,
    error,
    refetch: fetchTrackingDetails,
  };
}
