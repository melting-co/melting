import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  StudioSession,
  StudioDraft,
  StudioDraftResponse,
  StudioChatMessage
} from '@/types/studio';

interface UseStudioParams {
  contactId: string;
  companyId: string;
  jobId?: string;
}

interface UseStudioReturn {
  session: StudioSession | null;
  isCreatingSession: boolean;
  isGenerating: boolean;
  isChatting: boolean;
  isSaving: boolean;
  isSending: boolean;
  error: string | null;
  needsGmailReauth: boolean;
  chatHistory: StudioChatMessage[];
  createSession: () => Promise<void>;
  generateDraft: () => Promise<StudioDraftResponse | null>;
  chat: (message: string) => Promise<StudioDraftResponse | null>;
  saveDraft: (draft: StudioDraft) => Promise<void>;
  sendEmail: () => Promise<{ to: string } | null>;
  deleteSession: () => Promise<void>;
  clearError: () => void;
}

/**
 * Hook for managing a Personalization Studio session.
 * The messaging agent fetches context via tools - frontend only manages IDs and drafts.
 */
export function useStudio({ contactId, companyId, jobId }: UseStudioParams): UseStudioReturn {
  const authenticatedFetch = useAuthenticatedFetch();

  const [session, setSession] = useState<StudioSession | null>(null);
  const [isCreatingSession, setIsCreatingSession] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isChatting, setIsChatting] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [needsGmailReauth, setNeedsGmailReauth] = useState(false);
  const [chatHistory, setChatHistory] = useState<StudioChatMessage[]>([]);

  const clearError = useCallback(() => {
    setError(null);
    setNeedsGmailReauth(false);
  }, []);

  // Create a new session
  const createSession = useCallback(async () => {
    setIsCreatingSession(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.STUDIO.CREATE_SESSION, {
        method: 'POST',
        body: JSON.stringify({
          contact_id: contactId,
          company_id: companyId,
          job_id: jobId,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to create session');
      }

      const data = await response.json();
      setSession(data);
      setChatHistory([]);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to create session';
      setError(message);
      console.error('Failed to create studio session:', err);
    } finally {
      setIsCreatingSession(false);
    }
  }, [authenticatedFetch, contactId, companyId, jobId]);

  // Generate initial draft
  const generateDraft = useCallback(async (): Promise<StudioDraftResponse | null> => {
    if (!session) {
      setError('No session to generate draft for');
      return null;
    }

    setIsGenerating(true);
    setError(null);

    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.STUDIO.GENERATE_DRAFT(session.id),
        { method: 'POST' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to generate draft');
      }

      const data = await response.json();

      // Update session with new draft
      setSession((prev) => prev ? {
        ...prev,
        draft: data.draft,
        hooks_used: data.hooks_used || [],
      } : prev);

      // Add assistant explanation to chat history
      if (data.explanation) {
        setChatHistory((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: data.explanation,
            timestamp: new Date().toISOString(),
          },
        ]);
      }

      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to generate draft';
      setError(message);
      console.error('Failed to generate draft:', err);
      return null;
    } finally {
      setIsGenerating(false);
    }
  }, [authenticatedFetch, session]);

  // Refine draft via chat
  const chat = useCallback(async (message: string): Promise<StudioDraftResponse | null> => {
    if (!session) {
      setError('No session for chat');
      return null;
    }

    setIsChatting(true);
    setError(null);

    // Add user message to chat history immediately
    setChatHistory((prev) => [
      ...prev,
      {
        role: 'user',
        content: message,
        timestamp: new Date().toISOString(),
      },
    ]);

    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.STUDIO.CHAT(session.id),
        {
          method: 'POST',
          body: JSON.stringify({ message }),
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to refine draft');
      }

      const data = await response.json();

      // Update session with new draft
      setSession((prev) => prev ? {
        ...prev,
        draft: data.draft,
        hooks_used: data.hooks_used || [],
        message_count: prev.message_count + 1,
      } : prev);

      // Add assistant response to chat history
      if (data.explanation) {
        setChatHistory((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: data.explanation,
            timestamp: new Date().toISOString(),
          },
        ]);
      }

      return data;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to refine draft';
      setError(message);
      console.error('Failed to chat:', err);
      return null;
    } finally {
      setIsChatting(false);
    }
  }, [authenticatedFetch, session]);

  // Save draft manually
  const saveDraft = useCallback(async (draft: StudioDraft) => {
    if (!session) {
      setError('No session to save draft');
      return;
    }

    setIsSaving(true);
    setError(null);

    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.STUDIO.SAVE_DRAFT(session.id),
        {
          method: 'PUT',
          body: JSON.stringify(draft),
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to save draft');
      }

      const data = await response.json();

      // Update local session state with draft and draft_id
      setSession((prev) => prev ? { ...prev, draft, draft_id: data.draft_id } : prev);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to save draft';
      setError(message);
      console.error('Failed to save draft:', err);
    } finally {
      setIsSaving(false);
    }
  }, [authenticatedFetch, session]);

  // Send the email
  const sendEmail = useCallback(async (): Promise<{ to: string } | null> => {
    if (!session) {
      setError('No session to send email');
      return null;
    }

    if (!session.draft) {
      setError('No draft to send');
      return null;
    }

    setIsSending(true);
    setError(null);

    try {
      // Ensure draft is saved first to get a draft_id
      let draftId = session.draft_id;
      if (!draftId) {
        const saveResponse = await authenticatedFetch(
          API_ENDPOINTS.STUDIO.SAVE_DRAFT(session.id),
          {
            method: 'PUT',
            body: JSON.stringify(session.draft),
          }
        );
        if (!saveResponse.ok) {
          const errorData = await saveResponse.json();
          throw new Error(errorData.message || 'Failed to save draft before sending');
        }
        const saveData = await saveResponse.json();
        draftId = saveData.draft_id;
        setSession((prev) => prev ? { ...prev, draft_id: draftId } : prev);
      }

      if (!draftId) {
        throw new Error('Failed to get draft ID for sending');
      }

      // Send via unified endpoint
      const response = await authenticatedFetch(
        API_ENDPOINTS.MESSAGES.SEND_DRAFT(draftId),
        { method: 'POST' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        // FastAPI returns errors in { detail: { error_code, message, ... } } format
        const detail = errorData.detail || errorData;

        // Check if this is a Gmail reauth required error
        if (detail.error_code === 'gmail_reauth_required') {
          setNeedsGmailReauth(true);
          setError(detail.message || 'Your Gmail connection has expired. Please reconnect your Gmail account.');
          return null;
        }

        throw new Error(detail.message || 'Failed to send email');
      }

      const data = await response.json();
      return { to: data.to };
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to send email';
      setError(message);
      console.error('Failed to send email:', err);
      return null;
    } finally {
      setIsSending(false);
    }
  }, [authenticatedFetch, session]);

  // Delete session
  const deleteSession = useCallback(async () => {
    if (!session) return;

    try {
      await authenticatedFetch(
        API_ENDPOINTS.STUDIO.DELETE_SESSION(session.id),
        { method: 'DELETE' }
      );
      setSession(null);
      setChatHistory([]);
    } catch (err) {
      console.error('Failed to delete session:', err);
    }
  }, [authenticatedFetch, session]);

  return {
    session,
    isCreatingSession,
    isGenerating,
    isChatting,
    isSaving,
    isSending,
    error,
    needsGmailReauth,
    chatHistory,
    createSession,
    generateDraft,
    chat,
    saveDraft,
    sendEmail,
    deleteSession,
    clearError,
  };
}
