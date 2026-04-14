/**
 * Hook for chat session CRUD operations.
 *
 * Fetches the user's chat sessions and provides create/update/delete mutations.
 * Follows the useTrackedCompanies pattern with useAuthenticatedFetch.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { ChatSession } from '@/types';

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export function useChatSessions() {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchSessions = useCallback(async () => {
    setIsLoading(true);
    try {
      const response = await authenticatedFetch<ApiResponse<ChatSession[]>>(
        API_ENDPOINTS.CHAT.LIST
      );
      if (response.status === 'success' && response.data) {
        setSessions(response.data);
      }
    } catch {
      // useAuthenticatedFetch handles 401/429 via toast; just reset loading
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchSessions();
  }, [fetchSessions]);

  const createSession = useCallback(
    async (model?: string): Promise<ChatSession> => {
      const response = await authenticatedFetch<ApiResponse<ChatSession>>(
        API_ENDPOINTS.CHAT.CREATE,
        {
          method: 'POST',
          body: model ? { model } : {},
        }
      );
      if (response.status !== 'success' || !response.data) {
        throw new Error(response.message ?? 'Failed to create session');
      }
      const session = response.data;
      setSessions((prev) => [session, ...prev]);
      return session;
    },
    [authenticatedFetch]
  );

  const updateSession = useCallback(
    async (
      id: string,
      fields: { title?: string; status?: string }
    ): Promise<ChatSession> => {
      const response = await authenticatedFetch<ApiResponse<ChatSession>>(
        API_ENDPOINTS.CHAT.UPDATE(id),
        {
          method: 'PATCH',
          body: fields,
        }
      );
      if (response.status !== 'success' || !response.data) {
        throw new Error(response.message ?? 'Failed to update session');
      }
      const updated = response.data;
      setSessions((prev) =>
        prev.map((s) => (s.id === id ? updated : s))
      );
      return updated;
    },
    [authenticatedFetch]
  );

  const deleteSession = useCallback(
    async (id: string): Promise<void> => {
      await authenticatedFetch(API_ENDPOINTS.CHAT.DELETE(id), {
        method: 'DELETE',
      });
      setSessions((prev) => prev.filter((s) => s.id !== id));
    },
    [authenticatedFetch]
  );

  return {
    sessions,
    isLoading,
    createSession,
    updateSession,
    deleteSession,
    refetch: fetchSessions,
  };
}
