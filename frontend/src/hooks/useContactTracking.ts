/**
 * Hooks for contact tracking operations.
 *
 * Used by company/ContactsTab for inline contact management.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { ContactActivity } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// useContactNotes - manage contact notes
// =============================================================================

interface UseContactNotesResult {
  updateNotes: (notes: string) => Promise<boolean>;
  isUpdating: boolean;
}

export function useContactNotes(
  contactId: string,
  onSuccess?: () => void
): UseContactNotesResult {
  const [isUpdating, setIsUpdating] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const updateNotes = useCallback(
    async (notes: string): Promise<boolean> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.TRACKING_CONTACTS.UPDATE_NOTES(contactId),
          {
            method: 'PATCH',
            body: { notes },
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        }
        return false;
      } catch {
        return false;
      } finally {
        setIsUpdating(false);
      }
    },
    [contactId, authenticatedFetch, onSuccess]
  );

  return { updateNotes, isUpdating };
}

// =============================================================================
// useContactTimeline - fetch activities for a contact
// =============================================================================

interface UseContactTimelineResult {
  activities: ContactActivity[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useContactTimeline(
  contactId: string | undefined,
  limit: number = 50
): UseContactTimelineResult {
  const [activities, setActivities] = useState<ContactActivity[]>([]);
  const [isLoading, setIsLoading] = useState(!!contactId);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTimeline = useCallback(async () => {
    if (!contactId) {
      setActivities([]);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<ContactActivity[]>>(
        `${API_ENDPOINTS.TRACKING_CONTACTS.TIMELINE(contactId)}?limit=${limit}`
      );

      if (response.status === 'success' && response.data) {
        setActivities(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch timeline');
        setActivities([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch timeline';
      setError(message);
      setActivities([]);
    } finally {
      setIsLoading(false);
    }
  }, [contactId, limit, authenticatedFetch]);

  useEffect(() => {
    fetchTimeline();
  }, [fetchTimeline]);

  return {
    activities,
    isLoading,
    error,
    refetch: fetchTimeline,
  };
}

// =============================================================================
// useContactActivity - log activity for a contact
// =============================================================================

interface LogActivityData {
  activity_type: string;
  title: string;
  notes?: string;
  metadata?: Record<string, unknown>;
}

interface UseContactActivityResult {
  logActivity: (data: LogActivityData) => Promise<boolean>;
  isLogging: boolean;
}

export function useContactActivity(
  contactId: string,
  onSuccess?: () => void
): UseContactActivityResult {
  const [isLogging, setIsLogging] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const logActivity = useCallback(
    async (data: LogActivityData): Promise<boolean> => {
      setIsLogging(true);
      try {
        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.TRACKING_CONTACTS.LOG_ACTIVITY(contactId),
          {
            method: 'POST',
            body: data,
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        }
        return false;
      } catch {
        return false;
      } finally {
        setIsLogging(false);
      }
    },
    [contactId, authenticatedFetch, onSuccess]
  );

  return { logActivity, isLogging };
}

// =============================================================================
// useContactEnrollment - enroll contact in sequence
// =============================================================================

/**
 * Enrollment data - only sequence_id required.
 * Draft is auto-generated from the sequence's step 1 template.
 */
interface EnrollmentData {
  sequence_id: string;
}

interface UseContactEnrollmentResult {
  enrollContact: (data: EnrollmentData) => Promise<boolean>;
  unenrollContact: () => Promise<boolean>;
  isEnrolling: boolean;
  error: string | null;
  clearError: () => void;
}

export function useContactEnrollment(
  contactId: string,
  onSuccess?: () => void
): UseContactEnrollmentResult {
  const [isEnrolling, setIsEnrolling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const clearError = useCallback(() => setError(null), []);

  const enrollContact = useCallback(
    async (data: EnrollmentData): Promise<boolean> => {
      setIsEnrolling(true);
      setError(null);
      try {
        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.TRACKING_CONTACTS.ENROLL(contactId),
          {
            method: 'POST',
            body: { sequence_id: data.sequence_id },
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        }
        return false;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to enroll contact';
        setError(message);
        return false;
      } finally {
        setIsEnrolling(false);
      }
    },
    [contactId, authenticatedFetch, onSuccess]
  );

  const unenrollContact = useCallback(async (): Promise<boolean> => {
    setIsEnrolling(true);
    setError(null);
    try {
      const response = await authenticatedFetch<ApiResponse<unknown>>(
        API_ENDPOINTS.TRACKING_CONTACTS.UNENROLL(contactId),
        {
          method: 'POST',
        }
      );

      if (response.status === 'success') {
        onSuccess?.();
        return true;
      }
      return false;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to unenroll contact';
      setError(message);
      return false;
    } finally {
      setIsEnrolling(false);
    }
  }, [contactId, authenticatedFetch, onSuccess]);

  return { enrollContact, unenrollContact, isEnrolling, error, clearError };
}
