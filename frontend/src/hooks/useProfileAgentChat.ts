import { useState, useCallback, useRef } from 'react';
import { parseSSEStream, createSSERequest } from '@/lib/sseHandler';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  Message,
  ToolCall,
  ToolCallStatus,
  TokenEventData,
  SSEEvent,
} from '@/types/agent';

interface UseProfileAgentChatOptions {
  onError?: (error: string) => void;
  onProfileUpdated?: () => void;
}

interface UseProfileAgentChatReturn {
  messages: Message[];
  isStreaming: boolean;
  conversationId: string | null;
  currentToolCalls: ToolCall[];
  sendMessage: (prompt: string) => Promise<void>;
  createConversation: (forceNew?: boolean) => Promise<void>;
  loadConversation: (conversationId: string) => Promise<void>;
  clearMessages: () => void;
}

// Tools that modify the profile - trigger a refetch
const PROFILE_WRITE_TOOLS = new Set([
  'update_profile',
  'add_skill',
  'update_skill',
  'remove_skill',
  'add_passion',
  'remove_passion',
  'add_goal',
  'remove_goal',
  'add_value',
  'remove_value',
  'update_summary',
]);

export function useProfileAgentChat({
  onError,
  onProfileUpdated,
}: UseProfileAgentChatOptions): UseProfileAgentChatReturn {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [currentToolCalls, setCurrentToolCalls] = useState<ToolCall[]>([]);

  const currentAssistantContent = useRef('');
  const abortControllerRef = useRef<AbortController | null>(null);
  const pendingProfileUpdate = useRef(false);

  const authenticatedFetch = useAuthenticatedFetch();

  const processSSEStream = useCallback(
    async (response: Response) => {
      currentAssistantContent.current = '';
      setCurrentToolCalls([]);

      for await (const event of parseSSEStream(response)) {
        await handleSSEEvent(event);
      }
    },
    []
  );

  const handleSSEEvent = useCallback(async (event: SSEEvent) => {
    switch (event.event) {
      case 'token': {
        const tokenData = event.data as TokenEventData;
        currentAssistantContent.current += tokenData.content;
        setMessages((prev) => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage?.role === 'assistant' && !lastMessage.tool_calls) {
            return [
              ...prev.slice(0, -1),
              { ...lastMessage, content: currentAssistantContent.current },
            ];
          }
          return [
            ...prev,
            { role: 'assistant', content: currentAssistantContent.current },
          ];
        });
        break;
      }

      case 'tool_calls': {
        const toolCallsData = event.data as { tool_calls: Array<{ id?: string; name: string; args?: Record<string, unknown> }> };
        const newToolCalls: ToolCall[] = toolCallsData.tool_calls.map((tc, index) => ({
          id: tc.id || `tool-${Date.now()}-${index}`,
          name: tc.name,
          arguments: tc.args || {},
          status: 'executing' as const,
        }));
        setCurrentToolCalls(newToolCalls);

        setMessages((prev) => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage?.role === 'assistant') {
            return [
              ...prev.slice(0, -1),
              { ...lastMessage, tool_calls: newToolCalls },
            ];
          }
          return [
            ...prev,
            { role: 'assistant', content: '', tool_calls: newToolCalls },
          ];
        });
        break;
      }

      case 'tool_result': {
        const resultData = event.data as { tool_call_id?: string; content?: unknown; result?: unknown; tool?: string; status?: string };
        const toolCallId = resultData.tool_call_id;
        const toolName = resultData.tool;
        const result = resultData.content ?? resultData.result;
        const newStatus: ToolCallStatus = resultData.status === 'failed' ? 'error' : 'complete';

        const matchesToolCall = (tc: ToolCall, totalCount: number): boolean => {
          if (toolCallId && tc.id === toolCallId) return true;
          if (toolName && tc.name === toolName) return true;
          if (totalCount === 1) return true;
          return false;
        };

        setCurrentToolCalls((prev) =>
          prev.map((tc) =>
            matchesToolCall(tc, prev.length)
              ? { ...tc, status: newStatus, result }
              : tc
          )
        );

        setMessages((prev) => {
          const newMessages = prev.map((msg): Message => {
            if (msg.role === 'assistant' && msg.tool_calls) {
              const hasMatch = msg.tool_calls.some((tc) => matchesToolCall(tc, msg.tool_calls!.length));
              if (hasMatch) {
                const updatedToolCalls = msg.tool_calls.map((tc): ToolCall =>
                  matchesToolCall(tc, msg.tool_calls!.length)
                    ? { ...tc, status: newStatus, result }
                    : tc
                );
                return { ...msg, tool_calls: updatedToolCalls };
              }
            }
            return msg;
          });
          return newMessages;
        });

        // Track profile updates to refresh after streaming completes
        if (toolName && newStatus === 'complete' && PROFILE_WRITE_TOOLS.has(toolName)) {
          pendingProfileUpdate.current = true;
        }
        break;
      }

      case 'final_message': {
        const finalData = event.data as { conversation_id?: string; content?: string };
        if (finalData.conversation_id) {
          setConversationId(finalData.conversation_id);
        }
        break;
      }

      case 'complete': {
        const completeData = event.data as Record<string, unknown>;
        if (completeData.conversation_id) {
          setConversationId(completeData.conversation_id as string);
        }
        if (completeData.content && typeof completeData.content === 'string') {
          const fullContent = completeData.content;
          setMessages((prev) => {
            const lastMessage = prev[prev.length - 1];
            if (lastMessage?.role === 'assistant') {
              return [
                ...prev.slice(0, -1),
                { ...lastMessage, content: fullContent },
              ];
            }
            return [
              ...prev,
              { role: 'assistant', content: fullContent },
            ];
          });
        }
        currentAssistantContent.current = '';
        setCurrentToolCalls([]);
        setIsStreaming(false);

        // Flush pending profile update
        if (pendingProfileUpdate.current) {
          pendingProfileUpdate.current = false;
          onProfileUpdated?.();
        }
        break;
      }

      case 'error': {
        const errorData = event.data as Record<string, unknown>;
        const errorMessage = (errorData.message || errorData.error || 'An error occurred') as string;
        onError?.(errorMessage);
        setIsStreaming(false);
        break;
      }
    }
  }, [onError, onProfileUpdated]);

  const sendMessage = useCallback(
    async (prompt: string) => {
      if (isStreaming || !prompt.trim()) return;

      setMessages((prev) => [...prev, { role: 'user', content: prompt }]);
      setIsStreaming(true);

      try {
        abortControllerRef.current = new AbortController();

        const request = createSSERequest(API_ENDPOINTS.PROFILE_AGENT.PROMPT, {
          prompt,
          conversation_id: conversationId,
        });

        const response = await fetch(request, {
          signal: abortControllerRef.current.signal,
        });

        if (!response.ok) {
          const errorText = await response.text();
          throw new Error(errorText || `HTTP ${response.status}`);
        }

        await processSSEStream(response);
      } catch (error) {
        if (error instanceof Error && error.name === 'AbortError') {
          return;
        }
        const message = error instanceof Error ? error.message : 'Failed to send message';
        onError?.(message);
      } finally {
        setIsStreaming(false);
      }
    },
    [isStreaming, conversationId, processSSEStream, onError]
  );

  const createConversation = useCallback(async (forceNew: boolean = false) => {
    if (isStreaming) return;

    setMessages([]);
    setIsStreaming(true);
    setConversationId(null);

    try {
      abortControllerRef.current = new AbortController();

      const request = createSSERequest(API_ENDPOINTS.PROFILE_AGENT.CREATE_CONVERSATION, {
        force_new: forceNew,
      });

      const response = await fetch(request, {
        signal: abortControllerRef.current.signal,
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(errorText || `HTTP ${response.status}`);
      }

      const contentType = response.headers.get('content-type') || '';

      if (contentType.includes('application/json')) {
        // Existing conversation resumed
        const data = await response.json();
        if (data.status === 'success' && data.data?.conversation_id) {
          const resumedConversationId = data.data.conversation_id;

          const convResponse = await authenticatedFetch(
            API_ENDPOINTS.PROFILE_AGENT.CONVERSATION(resumedConversationId)
          );

          if (convResponse.ok) {
            const convData = await convResponse.json();
            if (convData.status === 'success') {
              setConversationId(resumedConversationId);

              const loadedMessages: Message[] = [];
              for (const msg of convData.messages) {
                if (msg.role === 'user') {
                  loadedMessages.push({ role: 'user', content: msg.content });
                } else if (msg.role === 'assistant') {
                  if (msg.tool_calls && msg.tool_calls.length > 0) {
                    const toolCalls: ToolCall[] = msg.tool_calls.map((tc: { id?: string; name: string; args?: Record<string, unknown> }) => ({
                      id: tc.id || `tool-${Date.now()}`,
                      name: tc.name,
                      arguments: tc.args || {},
                      status: 'complete' as const,
                    }));
                    loadedMessages.push({ role: 'assistant', content: msg.content || '', tool_calls: toolCalls });
                  } else if (msg.content) {
                    loadedMessages.push({ role: 'assistant', content: msg.content });
                  }
                }
              }
              setMessages(loadedMessages);
            }
          }
        }
      } else {
        // New conversation - process welcome message stream
        await processSSEStream(response);
      }
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        return;
      }
      const message = error instanceof Error ? error.message : 'Failed to create conversation';
      onError?.(message);
    } finally {
      setIsStreaming(false);
    }
  }, [isStreaming, processSSEStream, onError, authenticatedFetch]);

  const loadConversation = useCallback(
    async (targetConversationId: string) => {
      if (isStreaming) return;

      setIsStreaming(true);

      try {
        const response = await authenticatedFetch(
          API_ENDPOINTS.PROFILE_AGENT.CONVERSATION(targetConversationId)
        );

        if (!response.ok) {
          throw new Error('Failed to load conversation');
        }

        const data = await response.json();

        if (data.status === 'success') {
          setConversationId(targetConversationId);

          const loadedMessages: Message[] = [];

          for (const msg of data.messages) {
            if (msg.role === 'user') {
              loadedMessages.push({
                role: 'user',
                content: msg.content,
              });
            } else if (msg.role === 'assistant') {
              if (msg.tool_calls && msg.tool_calls.length > 0) {
                const toolCalls: ToolCall[] = msg.tool_calls.map((tc: { id?: string; name: string; args?: Record<string, unknown> }) => ({
                  id: tc.id || `tool-${Date.now()}`,
                  name: tc.name,
                  arguments: tc.args || {},
                  status: 'complete' as const,
                }));
                loadedMessages.push({
                  role: 'assistant',
                  content: msg.content || '',
                  tool_calls: toolCalls,
                });
              } else if (msg.content) {
                loadedMessages.push({
                  role: 'assistant',
                  content: msg.content,
                });
              }
            }
          }

          setMessages(loadedMessages);
        } else {
          throw new Error(data.message || 'Failed to load conversation');
        }
      } catch (error) {
        const message = error instanceof Error ? error.message : 'Failed to load conversation';
        onError?.(message);
      } finally {
        setIsStreaming(false);
      }
    },
    [isStreaming, authenticatedFetch, onError]
  );

  const clearMessages = useCallback(() => {
    abortControllerRef.current?.abort();
    setMessages([]);
    setConversationId(null);
    setCurrentToolCalls([]);
    setIsStreaming(false);
    currentAssistantContent.current = '';
  }, []);

  return {
    messages,
    isStreaming,
    conversationId,
    currentToolCalls,
    sendMessage,
    createConversation,
    loadConversation,
    clearMessages,
  };
}
