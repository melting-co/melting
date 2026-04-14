/**
 * Hook for fetching chat messages for a session.
 *
 * Fetches on mount and when sessionId changes. Provides refetch() that
 * merges by message ID to prevent duplicates on SSE reconnect.
 *
 * Note: sendMessage is NOT on this hook — it lives in AgentSessionContext only.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { ChatMessage } from '@/types';

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export function useChatMessages(sessionId: string | null) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();
  const sessionIdRef = useRef(sessionId);

  // Track current sessionId to avoid stale fetches
  useEffect(() => {
    sessionIdRef.current = sessionId;
  }, [sessionId]);

  const fetchMessages = useCallback(async () => {
    if (!sessionId) {
      setMessages([]);
      return;
    }

    setIsLoading(true);
    try {
      const response = await authenticatedFetch<ApiResponse<ChatMessage[]>>(
        API_ENDPOINTS.CHAT.MESSAGES(sessionId)
      );

      // Bail if sessionId changed during fetch
      if (sessionIdRef.current !== sessionId) return;

      if (response.status === 'success' && response.data) {
        // Merge by message ID to dedup on reconnect
        setMessages((prev) => {
          if (prev.length === 0) return response.data!;
          const existingIds = new Set(prev.map((m) => m.id));
          const newMessages = response.data!.filter(
            (m) => !existingIds.has(m.id)
          );
          if (newMessages.length === 0) return prev;
          return [...prev, ...newMessages];
        });
      }
    } catch {
      // useAuthenticatedFetch handles 401/429 via toast
    } finally {
      if (sessionIdRef.current === sessionId) {
        setIsLoading(false);
      }
    }
  }, [sessionId, authenticatedFetch]);

  // Fetch on mount and sessionId change
  useEffect(() => {
    if (sessionId) {
      // Reset messages when switching sessions
      setMessages([]);
      fetchMessages();
    } else {
      setMessages([]);
    }
  }, [sessionId]); // eslint-disable-line react-hooks/exhaustive-deps

  return {
    messages,
    setMessages,
    isLoading,
    refetch: fetchMessages,
  };
}
