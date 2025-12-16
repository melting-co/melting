import { useState, useCallback, useEffect, useMemo } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Message } from '@/types/message';

interface BatchSendResult {
  message_id: string;
  status: 'sent' | 'failed';
  error?: string;
}

interface BatchSendResponse {
  results: BatchSendResult[];
  sent: number;
  failed: number;
}

interface UseMessagesReturn {
  messages: Message[];
  drafts: Message[];
  sentMessages: Message[];
  receivedMessages: Message[];
  isLoading: boolean;
  error: string | null;
  updateMessage: (messageId: string, data: { subject?: string; body_text?: string }) => Promise<void>;
  deleteMessage: (messageId: string) => Promise<void>;
  sendMessage: (messageId: string) => Promise<void>;
  batchSendMessages: (messageIds: string[]) => Promise<BatchSendResponse>;
  refetch: () => Promise<void>;
}

export function useMessages(companyId: string): UseMessagesReturn {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchMessages = useCallback(async () => {
    if (!companyId) return;

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.MESSAGES.LIST_FOR_COMPANY(companyId));
      if (response.ok) {
        const data = await response.json();
        if (data.status === 'success' && data.data?.messages) {
          setMessages(data.data.messages);
        }
      } else {
        throw new Error('Failed to fetch messages');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch messages';
      setError(message);
      console.error('Failed to fetch messages:', err);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, companyId]);

  useEffect(() => {
    fetchMessages();
  }, [fetchMessages]);

  const updateMessage = useCallback(
    async (messageId: string, data: { subject?: string; body_text?: string }) => {
      const response = await authenticatedFetch(API_ENDPOINTS.MESSAGES.UPDATE(messageId), {
        method: 'PUT',
        body: JSON.stringify(data),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to update message');
      }

      const result = await response.json();
      if (result.status === 'success' && result.data) {
        setMessages((prev) =>
          prev.map((msg) => (msg.id === messageId ? { ...msg, ...result.data } : msg))
        );
      }
    },
    [authenticatedFetch]
  );

  const deleteMessage = useCallback(
    async (messageId: string) => {
      const response = await authenticatedFetch(API_ENDPOINTS.MESSAGES.DELETE(messageId), {
        method: 'DELETE',
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to delete message');
      }

      setMessages((prev) => prev.filter((msg) => msg.id !== messageId));
    },
    [authenticatedFetch]
  );

  const sendMessage = useCallback(
    async (messageId: string) => {
      const response = await authenticatedFetch(API_ENDPOINTS.MESSAGES.SEND_DRAFT(messageId), {
        method: 'POST',
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to send message');
      }

      const result = await response.json();
      if (result.status === 'success' && result.data) {
        // Update the message in state - it's now sent
        setMessages((prev) =>
          prev.map((msg) => (msg.id === messageId ? { ...msg, ...result.data } : msg))
        );
      }
    },
    [authenticatedFetch]
  );

  const batchSendMessages = useCallback(
    async (messageIds: string[]): Promise<BatchSendResponse> => {
      const response = await authenticatedFetch(API_ENDPOINTS.MESSAGES.BATCH_SEND, {
        method: 'POST',
        body: JSON.stringify({ message_ids: messageIds }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to send messages');
      }

      const result = await response.json();
      if (result.status === 'success' && result.data) {
        // Update all successfully sent messages in state
        const sentIds = new Set(
          result.data.results
            .filter((r: BatchSendResult) => r.status === 'sent')
            .map((r: BatchSendResult) => r.message_id)
        );

        setMessages((prev) =>
          prev.map((msg) =>
            sentIds.has(msg.id) ? { ...msg, status: 'sent' as const } : msg
          )
        );

        return result.data;
      }

      throw new Error('Unexpected response format');
    },
    [authenticatedFetch]
  );

  const drafts = useMemo(() => messages.filter((msg) => msg.status === 'draft'), [messages]);
  const sentMessages = useMemo(
    () => messages.filter((msg) => msg.status === 'sent' && msg.direction !== 'received'),
    [messages]
  );
  const receivedMessages = useMemo(
    () => messages.filter((msg) => msg.direction === 'received'),
    [messages]
  );

  return {
    messages,
    drafts,
    sentMessages,
    receivedMessages,
    isLoading,
    error,
    updateMessage,
    deleteMessage,
    sendMessage,
    batchSendMessages,
    refetch: fetchMessages,
  };
}
