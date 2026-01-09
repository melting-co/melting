import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Message } from '@/types/message';

interface UseConversationReturn {
  messages: Message[];
  isLoading: boolean;
  isSending: boolean;
  error: string | null;
  sendReply: (
    subject: string,
    body: string,
    companyId?: string,
    receivedMessageId?: string
  ) => Promise<boolean>;
  refetch: () => Promise<void>;
}

export function useConversation(contactId: string | null): UseConversationReturn {
  const authenticatedFetch = useAuthenticatedFetch();
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchConversation = useCallback(async () => {
    if (!contactId) {
      setMessages([]);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.MESSAGES.CONVERSATION(contactId)
      );
      const data = await response.json();

      if (data.status === 'success') {
        setMessages(data.data.messages || []);
      } else {
        setError(data.message || 'Failed to load conversation');
      }
    } catch (err) {
      setError('Failed to load conversation');
    } finally {
      setIsLoading(false);
    }
  }, [contactId, authenticatedFetch]);

  // Fetch on mount and when contactId changes
  useEffect(() => {
    fetchConversation();
  }, [fetchConversation]);

  const sendReply = useCallback(
    async (
      subject: string,
      body: string,
      companyId?: string,
      receivedMessageId?: string
    ): Promise<boolean> => {
      if (!contactId) {
        setError('No contact selected');
        return false;
      }

      if (!subject.trim() || !body.trim()) {
        setError('Subject and body are required');
        return false;
      }

      setIsSending(true);
      setError(null);

      try {
        // Get the gmail_thread_id from the most recent message for threading
        const lastMessage = messages.length > 0 ? messages[messages.length - 1] : null;
        const gmailThreadId = lastMessage?.gmail_thread_id;

        const response = await authenticatedFetch(API_ENDPOINTS.MESSAGES.SEND, {
          method: 'POST',
          body: JSON.stringify({
            contact_id: contactId,
            subject: subject.trim(),
            body: body.trim(),
            company_id: companyId,
            gmail_thread_id: gmailThreadId,
            received_message_id: receivedMessageId,
          }),
        });

        const data = await response.json();

        if (data.status === 'success') {
          // Refetch to get the new message in the thread
          await fetchConversation();
          return true;
        } else {
          setError(data.message || 'Failed to send message');
          return false;
        }
      } catch (err) {
        setError('Failed to send message');
        return false;
      } finally {
        setIsSending(false);
      }
    },
    [contactId, messages, authenticatedFetch, fetchConversation]
  );

  return {
    messages,
    isLoading,
    isSending,
    error,
    sendReply,
    refetch: fetchConversation,
  };
}
