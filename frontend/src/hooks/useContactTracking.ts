import { useState, useCallback, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { ContactStatus } from '@/components/shared/StatusBadge';

interface TrackedContactData {
  contact_id: string;
  status: ContactStatus;
  last_activity_date?: string;
  next_followup_date?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

interface TrackingStatusMap {
  [contactId: string]: TrackedContactData;
}

interface UseContactTrackingReturn {
  trackingStatus: TrackingStatusMap;
  isLoading: boolean;
  trackContact: (contactId: string, status: ContactStatus) => Promise<void>;
  untrackContact: (contactId: string) => Promise<void>;
  updateContactStatus: (contactId: string, status: ContactStatus) => Promise<void>;
  getContactStatus: (contactId: string) => ContactStatus | null;
  isTracked: (contactId: string) => boolean;
  refetch: () => Promise<void>;
}

export function useContactTracking(companyId?: string): UseContactTrackingReturn {
  const [trackingStatus, setTrackingStatus] = useState<TrackingStatusMap>({});
  const [isLoading, setIsLoading] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTrackedContacts = useCallback(async () => {
    setIsLoading(true);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.CONTACTS.TRACKED);
      if (response.ok) {
        const data = await response.json();
        if (data.status === 'success' && Array.isArray(data.data)) {
          const statusMap: TrackingStatusMap = {};
          for (const item of data.data) {
            // If companyId filter is provided, only include contacts from that company
            if (!companyId || item.company_id === companyId) {
              statusMap[item.contact_id] = {
                contact_id: item.contact_id,
                status: item.status,
                last_activity_date: item.last_activity_date,
                next_followup_date: item.next_followup_date,
                notes: item.notes,
                created_at: item.created_at,
                updated_at: item.updated_at,
              };
            }
          }
          setTrackingStatus(statusMap);
        }
      }
    } catch (error) {
      console.error('Failed to fetch tracked contacts:', error);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, companyId]);

  useEffect(() => {
    fetchTrackedContacts();
  }, [fetchTrackedContacts]);

  const trackContact = useCallback(
    async (contactId: string, status: ContactStatus) => {
      const response = await authenticatedFetch(API_ENDPOINTS.CONTACTS.TRACK(contactId), {
        method: 'POST',
        body: JSON.stringify({ status }),
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message || 'Failed to track contact');
      }
      const data = await response.json();
      if (data.status === 'success') {
        setTrackingStatus((prev) => ({
          ...prev,
          [contactId]: {
            contact_id: contactId,
            status,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          },
        }));
      }
    },
    [authenticatedFetch]
  );

  const untrackContact = useCallback(
    async (contactId: string) => {
      const response = await authenticatedFetch(API_ENDPOINTS.CONTACTS.TRACK(contactId), {
        method: 'DELETE',
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message || 'Failed to untrack contact');
      }
      setTrackingStatus((prev) => {
        const next = { ...prev };
        delete next[contactId];
        return next;
      });
    },
    [authenticatedFetch]
  );

  const updateContactStatus = useCallback(
    async (contactId: string, status: ContactStatus) => {
      const response = await authenticatedFetch(API_ENDPOINTS.CONTACTS.TRACK(contactId), {
        method: 'PUT',
        body: JSON.stringify({ status }),
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message || 'Failed to update contact status');
      }
      const data = await response.json();
      if (data.status === 'success') {
        setTrackingStatus((prev) => {
          const existing = prev[contactId];
          if (!existing) return prev;
          return {
            ...prev,
            [contactId]: {
              ...existing,
              status,
              updated_at: new Date().toISOString(),
            },
          };
        });
      }
    },
    [authenticatedFetch]
  );

  const getContactStatus = useCallback(
    (contactId: string): ContactStatus | null => {
      return trackingStatus[contactId]?.status || null;
    },
    [trackingStatus]
  );

  const isTracked = useCallback(
    (contactId: string): boolean => {
      return contactId in trackingStatus;
    },
    [trackingStatus]
  );

  return {
    trackingStatus,
    isLoading,
    trackContact,
    untrackContact,
    updateContactStatus,
    getContactStatus,
    isTracked,
    refetch: fetchTrackedContacts,
  };
}
