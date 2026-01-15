/**
 * Hooks for Contact Page - fetching and mutating contact tracking data
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Contact, ContactWarmth, ContactActivity, ContactMessage } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ContactWithTracking extends Contact {
  tracking: {
    id: string;
    status: string;
    warmth: ContactWarmth;
    sequence_id?: string;
    sequence_step?: number;
    notes?: string;
    is_enrolled: boolean;
    last_contact_at?: string;
    last_response_at?: string;
    created_at?: string;
    updated_at?: string;
  };
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// useContactTrackingData - fetch contact with tracking info
// =============================================================================

interface UseContactTrackingDataResult {
  contact: Contact | null;
  tracking: ContactWithTracking['tracking'] | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useContactTrackingData(
  contactId: string | undefined
): UseContactTrackingDataResult {
  const [contact, setContact] = useState<Contact | null>(null);
  const [tracking, setTracking] = useState<ContactWithTracking['tracking'] | null>(null);
  const [isLoading, setIsLoading] = useState(!!contactId);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchContactData = useCallback(async () => {
    if (!contactId) {
      setContact(null);
      setTracking(null);
      setIsLoading(false);
      setError('No contact ID provided');
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      // Fetch contact tracking data
      const response = await authenticatedFetch<ApiResponse<ContactWithTracking>>(
        API_ENDPOINTS.TRACKING_CONTACTS.GET(contactId)
      );

      if (response.status === 'success' && response.data) {
        const { tracking: trackingData, ...contactData } = response.data;
        setContact(contactData);
        setTracking(trackingData || {
          id: '',
          status: 'identified',
          warmth: 'cold',
          is_enrolled: false,
        });
      } else {
        setError(response.message ?? 'Failed to fetch contact data');
        setContact(null);
        setTracking(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch contact data';
      setError(message);
      setContact(null);
      setTracking(null);
    } finally {
      setIsLoading(false);
    }
  }, [contactId, authenticatedFetch]);

  useEffect(() => {
    fetchContactData();
  }, [fetchContactData]);

  return {
    contact,
    tracking,
    isLoading,
    error,
    refetch: fetchContactData,
  };
}

// =============================================================================
// useContactWarmth - update contact warmth
// =============================================================================

interface UseContactWarmthResult {
  updateWarmth: (warmth: ContactWarmth, notes?: string) => Promise<boolean>;
  isUpdating: boolean;
}

export function useContactWarmth(
  contactId: string,
  onSuccess?: () => void
): UseContactWarmthResult {
  const [isUpdating, setIsUpdating] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const updateWarmth = useCallback(
    async (warmth: ContactWarmth, _notes?: string): Promise<boolean> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.TRACKING_CONTACTS.SET_TEMPERATURE(contactId),
          {
            method: 'POST',
            body: { temperature: warmth },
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

  return { updateWarmth, isUpdating };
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
          API_ENDPOINTS.TRACKING_CONTACTS.UPDATE(contactId),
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
// useContactMessages - fetch messages for a contact
// =============================================================================

interface UseContactMessagesResult {
  messages: ContactMessage[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useContactMessages(
  contactId: string | undefined
): UseContactMessagesResult {
  const [messages, setMessages] = useState<ContactMessage[]>([]);
  const [isLoading, setIsLoading] = useState(!!contactId);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchMessages = useCallback(async () => {
    if (!contactId) {
      setMessages([]);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<ApiMessage[]>>(
        `${API_ENDPOINTS.OUTREACH.CONVERSATIONS}?contact_id=${contactId}`
      );

      if (response.status === 'success' && response.data) {
        // Transform API messages to ContactMessage format
        const transformed: ContactMessage[] = response.data.map((msg) => {
          // Map backend direction (outbound/inbound) to frontend (sent/received)
          const direction: 'sent' | 'received' = msg.direction === 'inbound' ? 'received' : 'sent';

          // Map backend status to frontend status
          let status: ContactMessage['status'];
          if (direction === 'received') {
            // Inbound messages from contact - always show as "Received"
            status = 'received';
          } else if (msg.status === 'draft') {
            status = 'draft';
          } else if (msg.status === 'replied' || msg.replied_at) {
            status = 'replied';
          } else if (msg.status === 'bounced' || msg.bounce_type) {
            status = 'bounced';
          } else {
            status = 'sent';
          }

          return {
            id: msg.id,
            contact_id: msg.contact_id,
            direction,
            subject: msg.subject || '',
            body: msg.body || '',
            body_preview: msg.body?.substring(0, 150) || '',
            source: msg.sequence_id ? 'sequence' : msg.gmail_message_id ? 'gmail' : 'manual',
            status,
            sent_at: msg.sent_at || msg.created_at,
            opened_at: msg.opened_at,
            replied_at: msg.replied_at,
            sequence_step: msg.sequence_step,
          };
        });
        setMessages(transformed);
      } else {
        setError(response.message ?? 'Failed to fetch messages');
        setMessages([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch messages';
      setError(message);
      setMessages([]);
    } finally {
      setIsLoading(false);
    }
  }, [contactId, authenticatedFetch]);

  useEffect(() => {
    fetchMessages();
  }, [fetchMessages]);

  return {
    messages,
    isLoading,
    error,
    refetch: fetchMessages,
  };
}

// API message shape from backend
interface ApiMessage {
  id: string;
  user_id: string;
  contact_id: string;
  sequence_id?: string;
  template_id?: string;
  channel: string;
  direction: string;
  subject?: string;
  body?: string;
  gmail_message_id?: string;
  gmail_thread_id?: string;
  sequence_step?: number;
  status: string;
  sent_at?: string;
  delivered_at?: string;
  opened_at?: string;
  replied_at?: string;
  bounce_type?: string;
  error_message?: string;
  created_at: string;
  updated_at: string;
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
}

export function useContactEnrollment(
  contactId: string,
  onSuccess?: () => void
): UseContactEnrollmentResult {
  const [isEnrolling, setIsEnrolling] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const enrollContact = useCallback(
    async (data: EnrollmentData): Promise<boolean> => {
      setIsEnrolling(true);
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
      } catch {
        return false;
      } finally {
        setIsEnrolling(false);
      }
    },
    [contactId, authenticatedFetch, onSuccess]
  );

  const unenrollContact = useCallback(async (): Promise<boolean> => {
    setIsEnrolling(true);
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
    } catch {
      return false;
    } finally {
      setIsEnrolling(false);
    }
  }, [contactId, authenticatedFetch, onSuccess]);

  return { enrollContact, unenrollContact, isEnrolling };
}
