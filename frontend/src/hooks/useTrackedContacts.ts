/**
 * Hook to fetch tracked contacts for a company.
 *
 * Returns a Set of contact IDs that the current user is tracking,
 * plus a Map of tracking data for accessing notes, warmth, etc.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { ContactWarmth } from '@/types';

export interface TrackedContactRecord {
  id: string;
  contact_id: string;
  warmth?: ContactWarmth;
  notes?: string | null;
  tags?: string[];
  is_starred?: boolean;
  how_we_met?: string | null;
  can_refer_me?: boolean;
  sequence_id?: string | null;
  sequence_step?: number | null;
  is_enrolled?: boolean;
  last_contact_at?: string | null;
  last_response_at?: string | null;
  created_at?: string;
  updated_at?: string;
}

interface ApiResponse {
  status: 'success' | 'failed';
  data?: TrackedContactRecord[] | { contacts: TrackedContactRecord[] };
  message?: string;
}

interface UseTrackedContactsResult {
  trackedContactIds: Set<string>;
  /** Map of contact_id -> tracking record for accessing notes, warmth, etc. */
  trackingData: Map<string, TrackedContactRecord>;
  isLoading: boolean;
  error: string | null;
  addTrackedContact: (contactId: string) => void;
  removeTrackedContact: (contactId: string) => void;
  refetch: () => Promise<void>;
}

export function useTrackedContacts(companyId: string | undefined): UseTrackedContactsResult {
  const [trackedContactIds, setTrackedContactIds] = useState<Set<string>>(new Set());
  const [trackingData, setTrackingData] = useState<Map<string, TrackedContactRecord>>(new Map());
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
        const records: TrackedContactRecord[] = Array.isArray(response.data) ? response.data : response.data.contacts;
        const ids = new Set(records.map((record: TrackedContactRecord) => record.contact_id));
        const dataMap = new Map(records.map((record: TrackedContactRecord) => [record.contact_id, record]));
        setTrackedContactIds(ids);
        setTrackingData(dataMap);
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
    trackingData,
    isLoading,
    error,
    addTrackedContact,
    removeTrackedContact,
    refetch: fetchTrackedContacts,
  };
}
