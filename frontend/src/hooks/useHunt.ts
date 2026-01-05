import { useState, useCallback, useRef, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  HuntStatus,
  HuntStepEvent,
  JobMatch,
  ContactMatch,
} from '@/types/hunt';

interface UseHuntOptions {
  companyId?: string;
}

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface UseHuntReturn {
  // State
  status: HuntStatus;
  currentStep: HuntStepEvent | null;
  jobMatches: JobMatch[];
  contactMatches: ContactMatch[];
  error: string | null;
  lastHuntedAt: string | null;
  conversationId: string | null;
  chatMessages: ChatMessage[];

  // Actions
  startHunt: (companyId: string) => Promise<void>;
  sendMessage: (prompt: string) => Promise<void>;
  clearChat: () => void;
  reset: () => void;

  // Derived
  isProcessing: boolean;
  isFollowUp: boolean;
  hasResults: boolean;
}

export function useHunt(options: UseHuntOptions = {}): UseHuntReturn {
  const { companyId: initialCompanyId } = options;

  const [status, setStatus] = useState<HuntStatus>('idle');
  const [currentStep, setCurrentStep] = useState<HuntStepEvent | null>(null);
  const [jobMatches, setJobMatches] = useState<JobMatch[]>([]);
  const [contactMatches, setContactMatches] = useState<ContactMatch[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [lastHuntedAt, setLastHuntedAt] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [isFollowUp, setIsFollowUp] = useState(false);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);

  const authenticatedFetch = useAuthenticatedFetch();
  const eventSourceRef = useRef<EventSource | null>(null);
  const currentCompanyIdRef = useRef<string | null>(initialCompanyId ?? null);

  // Load persisted results from API on mount
  useEffect(() => {
    if (!initialCompanyId) return;

    const loadResults = async () => {
      try {
        const response = await authenticatedFetch(
          API_ENDPOINTS.HUNT.RESULTS(initialCompanyId)
        );

        if (!response.ok) return;

        const data = await response.json();

        if (data.data) {
          const jobMatchesData = data.data.job_matches || [];
          const contactMatchesData = data.data.contact_matches || [];
          setJobMatches(jobMatchesData);
          setContactMatches(contactMatchesData);
          setConversationId(data.data.conversation_id);
          setLastHuntedAt(data.data.updated_at);
          if (jobMatchesData.length > 0 || contactMatchesData.length > 0) {
            setStatus('complete');
          }
        }
      } catch (e) {
        console.warn('Failed to load hunt results:', e);
      }
    };

    loadResults();
  }, [initialCompanyId, authenticatedFetch]);

  const reset = useCallback(() => {
    setStatus('idle');
    setCurrentStep(null);
    setJobMatches([]);
    setContactMatches([]);
    setError(null);
    setConversationId(null);
    setIsFollowUp(false);
    setChatMessages([]);

    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  const clearChat = useCallback(() => {
    setChatMessages([]);
    setError(null);
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  const subscribeToHuntEvents = useCallback((companyId: string) => {
    // Close existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const eventSource = new EventSource(API_ENDPOINTS.HUNT.EVENTS(companyId));
    eventSourceRef.current = eventSource;

    eventSource.addEventListener('hunt_started', () => {
      setStatus('hunting');
    });

    eventSource.addEventListener('step', (event) => {
      try {
        const data = JSON.parse(event.data);
        setCurrentStep(data);
      } catch (e) {
        console.warn('Failed to parse step event:', e);
      }
    });

    eventSource.addEventListener('job_match', (event) => {
      try {
        const data = JSON.parse(event.data);
        setJobMatches((prev) => [...prev, data]);
      } catch (e) {
        console.warn('Failed to parse job_match event:', e);
      }
    });

    eventSource.addEventListener('contact_match', (event) => {
      try {
        const data = JSON.parse(event.data);
        setContactMatches((prev) => [...prev, data]);
      } catch (e) {
        console.warn('Failed to parse contact_match event:', e);
      }
    });

    eventSource.addEventListener('hunt_complete', () => {
      setStatus('complete');
      setCurrentStep(null);
      const completedAt = new Date().toISOString();
      setLastHuntedAt(completedAt);
      eventSource.close();
      eventSourceRef.current = null;
    });

    eventSource.addEventListener('error', (event) => {
      try {
        // SSE error events may have data
        const messageEvent = event as MessageEvent;
        if (messageEvent.data) {
          const data = JSON.parse(messageEvent.data);
          setError(data.error || 'Hunt failed');
        } else {
          setError('Hunt failed');
        }
      } catch {
        setError('Hunt failed');
      }
      setStatus('error');
      eventSource.close();
      eventSourceRef.current = null;
    });

    eventSource.onerror = () => {
      // Connection error - close silently if already complete
      if (status !== 'complete') {
        eventSource.close();
        eventSourceRef.current = null;
      }
    };
  }, [status]);

  const startHunt = useCallback(async (companyId: string) => {
    // Track current company ID
    currentCompanyIdRef.current = companyId;

    // Reset state for new hunt
    setStatus('hunting');
    setCurrentStep(null);
    setJobMatches([]);
    setContactMatches([]);
    setError(null);
    setLastHuntedAt(null);
    setConversationId(null);
    setIsFollowUp(false);

    try {
      // Start the hunt
      const response = await authenticatedFetch(
        API_ENDPOINTS.HUNT.START(companyId),
        { method: 'POST' }
      );

      if (!response.ok) {
        throw new Error('Failed to start hunt');
      }

      const data = await response.json();

      if (data.status === 'started') {
        // Subscribe to SSE events
        subscribeToHuntEvents(companyId);
      } else {
        throw new Error(data.message || 'Failed to start hunt');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
      setStatus('error');
    }
  }, [authenticatedFetch, subscribeToHuntEvents]);

  const subscribeToChatEvents = useCallback((companyId: string, prompt: string) => {
    // Close existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const eventSource = new EventSource(
      `${API_ENDPOINTS.HUNT.CHAT_EVENTS(companyId)}?prompt=${encodeURIComponent(prompt)}`
    );
    eventSourceRef.current = eventSource;

    eventSource.addEventListener('job_match', (event) => {
      try {
        const data = JSON.parse(event.data);
        setJobMatches((prev) => [...prev, data]);
      } catch (e) {
        console.warn('Failed to parse job_match event:', e);
      }
    });

    eventSource.addEventListener('contact_match', (event) => {
      try {
        const data = JSON.parse(event.data);
        setContactMatches((prev) => [...prev, data]);
      } catch (e) {
        console.warn('Failed to parse contact_match event:', e);
      }
    });

    eventSource.addEventListener('message', (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.content) {
          setChatMessages((prev) => {
            const lastMessage = prev[prev.length - 1];
            if (lastMessage?.role === 'assistant') {
              // Append to existing assistant message (streaming)
              return [
                ...prev.slice(0, -1),
                { ...lastMessage, content: lastMessage.content + data.content },
              ];
            } else {
              // Start new assistant message
              return [...prev, { role: 'assistant', content: data.content }];
            }
          });
        }
      } catch (e) {
        console.warn('Failed to parse message event:', e);
      }
    });

    eventSource.addEventListener('complete', () => {
      setStatus('complete');
      eventSource.close();
      eventSourceRef.current = null;
    });

    eventSource.addEventListener('error', (event) => {
      try {
        const messageEvent = event as MessageEvent;
        if (messageEvent.data) {
          const data = JSON.parse(messageEvent.data);
          setError(data.error || 'Chat failed');
        } else {
          setError('Chat failed');
        }
      } catch {
        setError('Chat failed');
      }
      setStatus('error');
      eventSource.close();
      eventSourceRef.current = null;
    });

    eventSource.onerror = () => {
      if (status !== 'complete') {
        eventSource.close();
        eventSourceRef.current = null;
      }
    };
  }, [status]);

  const sendMessage = useCallback(async (prompt: string) => {
    if (!currentCompanyIdRef.current) {
      setError('No company selected');
      return;
    }

    const companyId = currentCompanyIdRef.current;
    setIsFollowUp(true);
    setStatus('hunting');
    setError(null);

    // Add user message to chat
    setChatMessages((prev) => [...prev, { role: 'user', content: prompt }]);

    try {
      // Start chat (creates conversation if needed)
      const response = await authenticatedFetch(
        API_ENDPOINTS.HUNT.CHAT(companyId),
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            prompt,
            conversation_id: conversationId,
          }),
        }
      );

      if (!response.ok) {
        throw new Error('Failed to start chat');
      }

      const data = await response.json();
      setConversationId(data.conversation_id);

      // Subscribe to SSE for follow-up results
      subscribeToChatEvents(companyId, prompt);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
      setStatus('error');
    }
  }, [authenticatedFetch, conversationId, subscribeToChatEvents]);

  // Ensure arrays for safety during state transitions
  const safeJobMatches = Array.isArray(jobMatches) ? jobMatches : [];
  const safeContactMatches = Array.isArray(contactMatches) ? contactMatches : [];

  return {
    status,
    currentStep,
    jobMatches: safeJobMatches,
    contactMatches: safeContactMatches,
    error,
    lastHuntedAt,
    conversationId,
    chatMessages,
    startHunt,
    sendMessage,
    clearChat,
    reset,
    isProcessing: status === 'hunting',
    isFollowUp,
    hasResults: safeJobMatches.length > 0 || safeContactMatches.length > 0,
  };
}
