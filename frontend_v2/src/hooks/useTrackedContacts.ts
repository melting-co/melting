/**
 * Hook to fetch tracked contacts for a company.
 *
 * Returns a Set of contact IDs that the current user is tracking.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

interface TrackedContactRecord {
  id: string;
  contact_id: string;
  // ... other fields not needed for this use case
}

interface ApiResponse {
  status: 'success' | 'failed';
  data?: TrackedContactRecord[];
  message?: string;
}

interface UseTrackedContactsResult {
  trackedContactIds: Set<string>;
  isLoading: boolean;
  error: string | null;
  addTrackedContact: (contactId: string) => void;
  removeTrackedContact: (contactId: string) => void;
  refetch: () => Promise<void>;
}

export function useTrackedContacts(companyId: string | undefined): UseTrackedContactsResult {
  const [trackedContactIds, setTrackedContactIds] = useState<Set<string>>(new Set());
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTrackedContacts = useCallback(async () => {
    if (!companyId) return;

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse>(
        `${API_ENDPOINTS.TRACKING_CONTACTS.LIST}?company_id=${companyId}`
      );

      if (response.status === 'success' && response.data) {
        const ids = new Set(response.data.map((record) => record.contact_id));
        setTrackedContactIds(ids);
      } else {
        setError(response.message ?? 'Failed to fetch tracked contacts');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch tracked contacts';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  // Fetch on mount and when companyId changes
  useEffect(() => {
    fetchTrackedContacts();
  }, [fetchTrackedContacts]);

  // Optimistic update: add a contact ID to the set
  const addTrackedContact = useCallback((contactId: string) => {
    setTrackedContactIds((prev) => new Set(prev).add(contactId));
  }, []);

  // Optimistic update: remove a contact ID from the set
  const removeTrackedContact = useCallback((contactId: string) => {
    setTrackedContactIds((prev) => {
      const next = new Set(prev);
      next.delete(contactId);
      return next;
    });
  }, []);

  return {
    trackedContactIds,
    isLoading,
    error,
    addTrackedContact,
    removeTrackedContact,
    refetch: fetchTrackedContacts,
  };
}
