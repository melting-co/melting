/**
 * Hook for contact outreach actions: sending emails, managing drafts, sequence control.
 *
 * Handles:
 * - sendEmail: Send a manual email to the contact
 * - saveDraft: Save a draft for the contact
 * - approveDraft: Approve and send a pending sequence draft
 * - discardDraft: Delete a draft
 * - skipContact: Unenroll contact from sequence (skip)
 * - pauseSequence: Pause sequence enrollment
 * - resumeSequence: Resume sequence enrollment
 */

import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { SendEmailRequest, SaveDraftRequest, ContactThread } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface UseContactOutreachResult {
  // Thread picker
  threads: ContactThread[];
  fetchThreads: () => Promise<void>;
  isLoadingThreads: boolean;

  // Send actions
  sendEmail: (data: SendEmailRequest) => Promise<boolean>;
  isSending: boolean;

  // Draft actions
  saveDraft: (data: SaveDraftRequest) => Promise<boolean>;
  approveDraft: (editedSubject?: string, editedBody?: string, attachResume?: boolean) => Promise<boolean>;
  discardDraft: (draftId: string) => Promise<boolean>;
  isSavingDraft: boolean;

  // Sequence actions
  skipContact: () => Promise<boolean>;
  pauseSequence: () => Promise<boolean>;
  resumeSequence: () => Promise<boolean>;
  isUpdatingSequence: boolean;

  // Error state
  error: string | null;
  clearError: () => void;
}

// =============================================================================
// Hook
// =============================================================================

export function useContactOutreach(
  contactId: string,
  onSuccess?: () => void
): UseContactOutreachResult {
  const [threads, setThreads] = useState<ContactThread[]>([]);
  const [isLoadingThreads, setIsLoadingThreads] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [isSavingDraft, setIsSavingDraft] = useState(false);
  const [isUpdatingSequence, setIsUpdatingSequence] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const clearError = useCallback(() => {
    setError(null);
  }, []);

  // ---------------------------------------------------------------------------
  // Fetch Threads (for thread picker UI)
  // ---------------------------------------------------------------------------
  const fetchThreads = useCallback(async (): Promise<void> => {
    if (!contactId) return;

    setIsLoadingThreads(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<ContactThread[]>>(
        API_ENDPOINTS.TRACKING_CONTACTS.THREADS(contactId)
      );

      if (response.status === 'success' && response.data) {
        setThreads(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch threads');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch threads';
      setError(message);
    } finally {
      setIsLoadingThreads(false);
    }
  }, [contactId, authenticatedFetch]);

  // ---------------------------------------------------------------------------
  // Send Email
  // ---------------------------------------------------------------------------
  const sendEmail = useCallback(
    async (data: SendEmailRequest): Promise<boolean> => {
      if (!contactId) return false;

      setIsSending(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.TRACKING_CONTACTS.SEND_EMAIL(contactId),
          {
            method: 'POST',
            body: data,
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        }
        setError(response.message ?? 'Failed to send email');
        return false;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to send email';
        setError(message);
        return false;
      } finally {
        setIsSending(false);
      }
    },
    [contactId, authenticatedFetch, onSuccess]
  );

  // ---------------------------------------------------------------------------
  // Save Draft
  // ---------------------------------------------------------------------------
  const saveDraft = useCallback(
    async (data: SaveDraftRequest): Promise<boolean> => {
      if (!contactId) return false;

      setIsSavingDraft(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.TRACKING_CONTACTS.CREATE_DRAFT(contactId),
          {
            method: 'POST',
            body: data,
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        }
        setError(response.message ?? 'Failed to save draft');
        return false;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to save draft';
        setError(message);
        return false;
      } finally {
        setIsSavingDraft(false);
      }
    },
    [contactId, authenticatedFetch, onSuccess]
  );

  // ---------------------------------------------------------------------------
  // Approve Draft (send pending sequence draft)
  // ---------------------------------------------------------------------------
  const approveDraft = useCallback(
    async (editedSubject?: string, editedBody?: string, attachResume?: boolean): Promise<boolean> => {
      if (!contactId) return false;

      setIsSending(true);
      setError(null);

      try {
        const body: Record<string, string | boolean> = {};
        if (editedSubject) body.subject = editedSubject;
        if (editedBody) body.body = editedBody;
        if (attachResume !== undefined) body.attach_resume = attachResume;

        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.TRACKING_CONTACTS.APPROVE_DRAFT(contactId),
          {
            method: 'POST',
            body: Object.keys(body).length > 0 ? body : undefined,
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        }
        setError(response.message ?? 'Failed to approve draft');
        return false;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to approve draft';
        setError(message);
        return false;
      } finally {
        setIsSending(false);
      }
    },
    [contactId, authenticatedFetch, onSuccess]
  );

  // ---------------------------------------------------------------------------
  // Discard Draft
  // ---------------------------------------------------------------------------
  const discardDraft = useCallback(
    async (draftId: string): Promise<boolean> => {
      setIsSavingDraft(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.OUTREACH.DELETE_DRAFT(draftId),
          {
            method: 'DELETE',
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        }
        setError(response.message ?? 'Failed to discard draft');
        return false;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to discard draft';
        setError(message);
        return false;
      } finally {
        setIsSavingDraft(false);
      }
    },
    [authenticatedFetch, onSuccess]
  );

  // ---------------------------------------------------------------------------
  // Skip Contact (unenroll from sequence)
  // ---------------------------------------------------------------------------
  const skipContact = useCallback(async (): Promise<boolean> => {
    if (!contactId) return false;

    setIsUpdatingSequence(true);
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
      setError(response.message ?? 'Failed to skip contact');
      return false;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to skip contact';
      setError(message);
      return false;
    } finally {
      setIsUpdatingSequence(false);
    }
  }, [contactId, authenticatedFetch, onSuccess]);

  // ---------------------------------------------------------------------------
  // Pause Sequence
  // ---------------------------------------------------------------------------
  const pauseSequence = useCallback(async (): Promise<boolean> => {
    if (!contactId) return false;

    setIsUpdatingSequence(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<unknown>>(
        API_ENDPOINTS.TRACKING_CONTACTS.PAUSE(contactId),
        {
          method: 'POST',
        }
      );

      if (response.status === 'success') {
        onSuccess?.();
        return true;
      }
      setError(response.message ?? 'Failed to pause sequence');
      return false;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to pause sequence';
      setError(message);
      return false;
    } finally {
      setIsUpdatingSequence(false);
    }
  }, [contactId, authenticatedFetch, onSuccess]);

  // ---------------------------------------------------------------------------
  // Resume Sequence
  // ---------------------------------------------------------------------------
  const resumeSequence = useCallback(async (): Promise<boolean> => {
    if (!contactId) return false;

    setIsUpdatingSequence(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<unknown>>(
        API_ENDPOINTS.TRACKING_CONTACTS.RESUME(contactId),
        {
          method: 'POST',
        }
      );

      if (response.status === 'success') {
        onSuccess?.();
        return true;
      }
      setError(response.message ?? 'Failed to resume sequence');
      return false;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to resume sequence';
      setError(message);
      return false;
    } finally {
      setIsUpdatingSequence(false);
    }
  }, [contactId, authenticatedFetch, onSuccess]);

  return {
    threads,
    fetchThreads,
    isLoadingThreads,
    sendEmail,
    isSending,
    saveDraft,
    approveDraft,
    discardDraft,
    isSavingDraft,
    skipContact,
    pauseSequence,
    resumeSequence,
    isUpdatingSequence,
    error,
    clearError,
  };
}
