import { useState, useCallback, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  Sequence,
  SequenceEnrollment,
  SequenceWithEnrollments,
  DraftResponse,
} from '@/types/pursuit';

interface UseSequenceReturn {
  sequence: Sequence | null;
  enrollments: SequenceEnrollment[];
  stats: SequenceWithEnrollments['stats'] | null;
  isLoading: boolean;
  error: string | null;
  // Sequence actions
  createSequence: (templateType: string, personalizationLevel: string, name?: string) => Promise<void>;
  activateSequence: () => Promise<void>;
  pauseSequence: () => Promise<void>;
  deleteSequence: () => Promise<void>;
  // Enrollment actions
  enrollContacts: (contactIds: string[]) => Promise<void>;
  pauseEnrollment: (enrollmentId: string) => Promise<void>;
  resumeEnrollment: (enrollmentId: string) => Promise<void>;
  unenrollContact: (enrollmentId: string) => Promise<void>;
  // Draft actions
  getDraft: (enrollmentId: string) => Promise<DraftResponse>;
  updateDraft: (enrollmentId: string, subject: string, body: string) => Promise<void>;
  sendDraft: (enrollmentId: string) => Promise<void>;
  skipStep: (enrollmentId: string) => Promise<void>;
  regenerateDraft: (enrollmentId: string) => Promise<void>;
  // Refresh
  refetch: () => Promise<void>;
}

export function useSequence(companyId: string): UseSequenceReturn {
  const [sequence, setSequence] = useState<Sequence | null>(null);
  const [enrollments, setEnrollments] = useState<SequenceEnrollment[]>([]);
  const [stats, setStats] = useState<SequenceWithEnrollments['stats'] | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchSequence = useCallback(async () => {
    if (!companyId) return;

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.SEQUENCE.GET(companyId));
      if (response.ok) {
        const data = await response.json();
        if (data.sequence) {
          setSequence(data.sequence);
          setEnrollments(data.enrollments || []);
          setStats(data.stats || null);
        } else {
          // No sequence exists yet
          setSequence(null);
          setEnrollments([]);
          setStats(null);
        }
      } else {
        throw new Error('Failed to fetch sequence');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch sequence';
      setError(message);
      console.error('Failed to fetch sequence:', err);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, companyId]);

  useEffect(() => {
    fetchSequence();
  }, [fetchSequence]);

  const createSequence = useCallback(
    async (templateType: string, personalizationLevel: string, name?: string) => {
      const response = await authenticatedFetch(API_ENDPOINTS.SEQUENCE.CREATE(companyId), {
        method: 'POST',
        body: JSON.stringify({
          template_type: templateType,
          personalization_level: personalizationLevel,
          name,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to create sequence');
      }

      const data = await response.json();
      setSequence(data.sequence);
    },
    [authenticatedFetch, companyId]
  );

  const activateSequence = useCallback(async () => {
    const response = await authenticatedFetch(API_ENDPOINTS.SEQUENCE.ACTIVATE(companyId), {
      method: 'POST',
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.message || 'Failed to activate sequence');
    }

    // Refetch to get updated enrollments with generated drafts
    await fetchSequence();
  }, [authenticatedFetch, companyId, fetchSequence]);

  const pauseSequence = useCallback(async () => {
    const response = await authenticatedFetch(API_ENDPOINTS.SEQUENCE.PAUSE(companyId), {
      method: 'POST',
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.message || 'Failed to pause sequence');
    }

    const data = await response.json();
    setSequence(data.sequence);
  }, [authenticatedFetch, companyId]);

  const deleteSequence = useCallback(async () => {
    const response = await authenticatedFetch(API_ENDPOINTS.SEQUENCE.DELETE(companyId), {
      method: 'DELETE',
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.message || 'Failed to delete sequence');
    }

    setSequence(null);
    setEnrollments([]);
    setStats(null);
  }, [authenticatedFetch, companyId]);

  const enrollContacts = useCallback(
    async (contactIds: string[]) => {
      const response = await authenticatedFetch(API_ENDPOINTS.SEQUENCE.ENROLL(companyId), {
        method: 'POST',
        body: JSON.stringify({ contact_ids: contactIds }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to enroll contacts');
      }

      // Refetch to get updated enrollments
      await fetchSequence();
    },
    [authenticatedFetch, companyId, fetchSequence]
  );

  const pauseEnrollment = useCallback(
    async (enrollmentId: string) => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.SEQUENCE.PAUSE_ENROLLMENT(companyId, enrollmentId),
        { method: 'POST' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to pause enrollment');
      }

      // Update local state
      setEnrollments((prev) =>
        prev.map((e) => (e.id === enrollmentId ? { ...e, status: 'paused' as const } : e))
      );
    },
    [authenticatedFetch, companyId]
  );

  const resumeEnrollment = useCallback(
    async (enrollmentId: string) => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.SEQUENCE.RESUME_ENROLLMENT(companyId, enrollmentId),
        { method: 'POST' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to resume enrollment');
      }

      // Update local state
      setEnrollments((prev) =>
        prev.map((e) => (e.id === enrollmentId ? { ...e, status: 'active' as const } : e))
      );
    },
    [authenticatedFetch, companyId]
  );

  const unenrollContact = useCallback(
    async (enrollmentId: string) => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.SEQUENCE.UNENROLL(companyId, enrollmentId),
        { method: 'DELETE' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to unenroll contact');
      }

      setEnrollments((prev) => prev.filter((e) => e.id !== enrollmentId));
    },
    [authenticatedFetch, companyId]
  );

  const getDraft = useCallback(
    async (enrollmentId: string): Promise<DraftResponse> => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.SEQUENCE.GET_DRAFT(companyId, enrollmentId)
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to fetch draft');
      }

      return await response.json();
    },
    [authenticatedFetch, companyId]
  );

  const updateDraft = useCallback(
    async (enrollmentId: string, subject: string, body: string) => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.SEQUENCE.UPDATE_DRAFT(companyId, enrollmentId),
        {
          method: 'PUT',
          body: JSON.stringify({ subject, body }),
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to update draft');
      }

      // Update local state
      setEnrollments((prev) =>
        prev.map((e) =>
          e.id === enrollmentId && e.draft
            ? { ...e, draft: { ...e.draft, subject, body_text: body } }
            : e
        )
      );
    },
    [authenticatedFetch, companyId]
  );

  const sendDraft = useCallback(
    async (enrollmentId: string) => {
      // Find the enrollment to get draft_message_id
      const enrollment = enrollments.find(e => e.id === enrollmentId);
      if (!enrollment?.draft_message_id) {
        throw new Error('No draft available to send');
      }

      // Send via unified message endpoint
      const response = await authenticatedFetch(
        API_ENDPOINTS.MESSAGES.SEND_DRAFT(enrollment.draft_message_id),
        { method: 'POST' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to send draft');
      }

      // Refetch to get updated enrollment state
      await fetchSequence();
    },
    [authenticatedFetch, enrollments, fetchSequence]
  );

  const skipStep = useCallback(
    async (enrollmentId: string) => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.SEQUENCE.SKIP_STEP(companyId, enrollmentId),
        { method: 'POST' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to skip step');
      }

      // Refetch to get updated enrollment state
      await fetchSequence();
    },
    [authenticatedFetch, companyId, fetchSequence]
  );

  const regenerateDraft = useCallback(
    async (enrollmentId: string) => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.SEQUENCE.REGENERATE_DRAFT(companyId, enrollmentId),
        { method: 'POST' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to regenerate draft');
      }

      // Refetch to get the new draft
      await fetchSequence();
    },
    [authenticatedFetch, companyId, fetchSequence]
  );

  return {
    sequence,
    enrollments,
    stats,
    isLoading,
    error,
    createSequence,
    activateSequence,
    pauseSequence,
    deleteSequence,
    enrollContacts,
    pauseEnrollment,
    resumeEnrollment,
    unenrollContact,
    getDraft,
    updateDraft,
    sendDraft,
    skipStep,
    regenerateDraft,
    refetch: fetchSequence,
  };
}
