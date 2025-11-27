import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

export interface Conversation {
  id: string;
  title?: string;
  company_id?: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

interface UseConversationsOptions {
  companyId?: string;
}

interface UseConversationsReturn {
  conversations: Conversation[];
  isLoading: boolean;
  error: string | null;
  fetchConversations: () => Promise<void>;
  updateTitle: (id: string, title: string) => Promise<boolean>;
  deleteConversation: (id: string) => Promise<boolean>;
}

export function useConversations({
  companyId,
}: UseConversationsOptions = {}): UseConversationsReturn {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchConversations = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const url = companyId
        ? `${API_ENDPOINTS.AGENTS.CONVERSATIONS}?company_id=${companyId}`
        : API_ENDPOINTS.AGENTS.CONVERSATIONS;

      const response = await authenticatedFetch(url);

      if (!response.ok) {
        throw new Error('Failed to fetch conversations');
      }

      const data = await response.json();

      if (data.status === 'success') {
        setConversations(data.conversations || []);
      } else {
        throw new Error(data.message || 'Failed to fetch conversations');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  const updateTitle = useCallback(async (id: string, title: string): Promise<boolean> => {
    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.AGENTS.UPDATE_CONVERSATION(id),
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title }),
        }
      );

      if (!response.ok) {
        throw new Error('Failed to update title');
      }

      // Update local state
      setConversations((prev) =>
        prev.map((c) => (c.id === id ? { ...c, title } : c))
      );
      return true;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to update';
      setError(message);
      return false;
    }
  }, [authenticatedFetch]);

  const deleteConversation = useCallback(async (id: string): Promise<boolean> => {
    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.AGENTS.DELETE_CONVERSATION(id),
        { method: 'DELETE' }
      );

      if (!response.ok) {
        throw new Error('Failed to delete conversation');
      }

      // Remove from local state
      setConversations((prev) => prev.filter((c) => c.id !== id));
      return true;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to delete';
      setError(message);
      return false;
    }
  }, [authenticatedFetch]);

  return {
    conversations,
    isLoading,
    error,
    fetchConversations,
    updateTitle,
    deleteConversation,
  };
}
