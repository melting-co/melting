/**
 * Hook for fetching company outreach data for the OutreachTab.
 *
 * Fetches:
 * - Tracked contacts for the company (with sequence/draft status)
 * - Pending drafts for contacts at this company
 * - Recent message activity
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedContact, PendingDraft, ContactMessage } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export interface UseCompanyOutreachResult {
  // Contacts
  activeContacts: TrackedContact[];
  completedContacts: TrackedContact[];
  notEnrolledContacts: TrackedContact[];

  // Drafts
  pendingDrafts: PendingDraft[];

  // Messages
  messageHistory: ContactMessage[];

  // State
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

// Contact with tracking from API (flat structure from /api/tracking/contacts)
interface ApiTrackedContact {
  // Contact fields
  contact_id: string;
  first_name: string;
  last_name: string;
  email?: string;
  linkedin_url?: string;
  title?: string;
  company_id: string;
  company_name?: string;
  // Tracking fields (flat, not nested)
  user_id: string;
  temperature: 'cold' | 'warm' | 'hot';
  is_starred: boolean;
  notes?: string;
  tags?: string[];
  how_we_met?: string;
  can_refer_me: boolean;
  times_contacted: number;
  last_contacted_at?: string;
  last_response_at?: string;
  // Enrollment fields (flat)
  sequence_id?: string;
  enrollment_status?: string;
  current_step: number;
  next_step_at?: string;
  draft_message_id?: string;
  error_message?: string;
  error_count: number;
  // LinkedIn fields
  linkedin_outreach_status?: string;
  linkedin_connect_sent_at?: string;
  // Timestamps
  created_at: string;
  updated_at: string;
}

// Draft from API (structured to match PendingDraft type)
interface ApiDraft {
  id: string;
  contact_id: string;
  subject: string;
  body: string;
  created_at: string;
  contact: {
    first_name: string;
    last_name: string;
    email: string;
    title?: string;
    company_name: string;
  };
  sequence: {
    name: string;
    step: number;
    total_steps: number;
  };
}

// Status categories
const ACTIVE_STATUSES = ['enrolled', 'draft_pending', 'awaiting_response', 'paused'];
const COMPLETED_STATUSES = ['responded', 'exhausted'];
const NOT_ENROLLED_STATUSES = ['identified', 'not_enrolled'];

// =============================================================================
// Hook
// =============================================================================

export function useCompanyOutreach(companyId: string | undefined): UseCompanyOutreachResult {
  const [activeContacts, setActiveContacts] = useState<TrackedContact[]>([]);
  const [completedContacts, setCompletedContacts] = useState<TrackedContact[]>([]);
  const [notEnrolledContacts, setNotEnrolledContacts] = useState<TrackedContact[]>([]);
  const [pendingDrafts, setPendingDrafts] = useState<PendingDraft[]>([]);
  const [messageHistory, setMessageHistory] = useState<ContactMessage[]>([]);
  const [isLoading, setIsLoading] = useState(!!companyId);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchOutreachData = useCallback(async () => {
    if (!companyId) {
      setActiveContacts([]);
      setCompletedContacts([]);
      setNotEnrolledContacts([]);
      setPendingDrafts([]);
      setMessageHistory([]);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      // Fetch tracked contacts for the company
      const contactsResponse = await authenticatedFetch<ApiResponse<ApiTrackedContact[] | { contacts: ApiTrackedContact[] }>>(
        `${API_ENDPOINTS.TRACKING_CONTACTS.LIST}?company_id=${companyId}`
      );

      if (contactsResponse.status === 'success' && contactsResponse.data) {
        const contacts: ApiTrackedContact[] = Array.isArray(contactsResponse.data) ? contactsResponse.data : contactsResponse.data.contacts;

        // Derive status from enrollment_status, last_response_at, or default to 'identified'
        const getStatus = (c: ApiTrackedContact): string => {
          // If currently enrolled, use enrollment_status
          if (c.enrollment_status) return c.enrollment_status;
          if (c.sequence_id) return 'enrolled';
          // If not enrolled but has responded, mark as 'responded' (completed)
          if (c.last_response_at) return 'responded';
          return 'identified';
        };

        // Split into active, completed, and not enrolled based on derived status
        const active = contacts.filter((c) => ACTIVE_STATUSES.includes(getStatus(c)));
        const completed = contacts.filter((c) => COMPLETED_STATUSES.includes(getStatus(c)));
        const notEnrolled = contacts.filter((c) => NOT_ENROLLED_STATUSES.includes(getStatus(c)));

        // Transform flat API response to nested TrackedContact type
        const transformContact = (c: ApiTrackedContact): TrackedContact => ({
          id: c.contact_id,
          company_id: c.company_id,
          first_name: c.first_name,
          last_name: c.last_name,
          email: c.email,
          linkedin_url: c.linkedin_url,
          title: c.title,
          created_at: c.created_at,
          updated_at: c.updated_at,
          company: c.company_name ? {
            id: c.company_id,
            name: c.company_name,
            domain: '',
          } : undefined,
          tracking: {
            id: c.contact_id,
            status: getStatus(c) as TrackedContact['tracking']['status'],
            warmth: c.temperature,
            sequence_id: c.sequence_id,
            sequence_step: c.current_step,
            notes: c.notes,
            is_enrolled: !!c.sequence_id,
            last_contact_at: c.last_contacted_at,
            linkedin_outreach_status: c.linkedin_outreach_status,
            linkedin_connect_sent_at: c.linkedin_connect_sent_at,
          },
          // Build sequence_progress if enrolled
          sequence_progress: c.sequence_id ? {
            current_step: c.current_step,
            total_steps: 3, // TODO: Get from sequence
            sequence_name: 'Outreach Sequence', // TODO: Get from sequence
          } : undefined,
        });

        setActiveContacts(active.map(transformContact));
        setCompletedContacts(completed.map(transformContact));
        setNotEnrolledContacts(notEnrolled.map(transformContact));

        // Fetch pending drafts for this company
        const draftsResponse = await authenticatedFetch<ApiResponse<ApiDraft[]>>(
          `${API_ENDPOINTS.TRACKING_CONTACTS.DRAFTS}?company_id=${companyId}`
        );

        if (draftsResponse.status === 'success' && draftsResponse.data) {
          // Backend now returns properly structured data matching PendingDraft type
          const transformedDrafts: PendingDraft[] = draftsResponse.data.map((d) => ({
            id: d.id,
            contact_id: d.contact_id,
            contact: {
              first_name: d.contact?.first_name ?? '',
              last_name: d.contact?.last_name ?? '',
              email: d.contact?.email ?? '',
              title: d.contact?.title,
              company_name: d.contact?.company_name ?? '',
            },
            sequence: {
              name: d.sequence?.name ?? 'Outreach',
              step: d.sequence?.step ?? 1,
              total_steps: d.sequence?.total_steps ?? 3,
            },
            subject: d.subject ?? '',
            body: d.body ?? '',
            created_at: d.created_at,
          }));

          setPendingDrafts(transformedDrafts);
        }

        // Messages are fetched on-demand when viewing a contact's thread
        // to avoid excessive API calls (was causing rate limiting)
        setMessageHistory([]);
      } else {
        setError(contactsResponse.message ?? 'Failed to fetch outreach data');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch outreach data';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  useEffect(() => {
    fetchOutreachData();
  }, [fetchOutreachData]);

  return {
    activeContacts,
    completedContacts,
    notEnrolledContacts,
    pendingDrafts,
    messageHistory,
    isLoading,
    error,
    refetch: fetchOutreachData,
  };
}
