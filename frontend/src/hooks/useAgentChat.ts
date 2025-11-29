import { useState, useCallback, useRef } from 'react';
import { parseSSEStream, createSSERequest } from '@/lib/sseHandler';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  Message,
  ToolCall,
  ToolCallStatus,
  ApprovalRequest,
  TokenEventData,
  InterruptEventData,
  SSEEvent,
} from '@/types/agent';

interface UseAgentChatOptions {
  companyId: string;
  onError?: (error: string) => void;
  onDataChanged?: (dataType: 'jobs' | 'contacts' | 'messages') => void;
}

interface UseAgentChatReturn {
  messages: Message[];
  isStreaming: boolean;
  conversationId: string | null;
  currentToolCalls: ToolCall[];
  approvalRequest: ApprovalRequest | null;
  sendMessage: (prompt: string) => Promise<void>;
  createConversation: (forceNew?: boolean) => Promise<void>;
  loadConversation: (conversationId: string) => Promise<void>;
  respondToApproval: (approved: boolean, comment?: string) => Promise<void>;
  clearMessages: () => void;
}

// Tools that write data and should trigger a refetch
const DATA_WRITE_TOOLS: Record<string, 'jobs' | 'contacts' | 'messages'> = {
  find_jobs: 'jobs',
  find_contacts: 'contacts',
  enrich_contacts: 'contacts',
  draft_email: 'messages',
  send_email: 'messages',
};

export function useAgentChat({
  companyId,
  onError,
  onDataChanged,
}: UseAgentChatOptions): UseAgentChatReturn {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [currentToolCalls, setCurrentToolCalls] = useState<ToolCall[]>([]);
  const [approvalRequest, setApprovalRequest] = useState<ApprovalRequest | null>(null);

  const currentAssistantContent = useRef('');
  const abortControllerRef = useRef<AbortController | null>(null);
  const pendingDataChanges = useRef<Set<'jobs' | 'contacts' | 'messages'>>(new Set());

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
        // Update the last assistant message or create new one
        // BUT: if last message has tool_calls, create a NEW message for the text response
        setMessages((prev) => {
          const lastMessage = prev[prev.length - 1];
          // Only update existing assistant message if it has NO tool_calls
          // (messages with tool_calls are for showing tool execution, not text response)
          if (lastMessage?.role === 'assistant' && !lastMessage.tool_calls) {
            return [
              ...prev.slice(0, -1),
              { ...lastMessage, content: currentAssistantContent.current },
            ];
          }
          // Create new assistant message for text response (after tool calls)
          return [
            ...prev,
            { role: 'assistant', content: currentAssistantContent.current },
          ];
        });
        break;
      }

      case 'tool_calls': {
        // Backend sends {name, args}, we need {id, name, arguments, status}
        const toolCallsData = event.data as { tool_calls: Array<{ id?: string; name: string; args?: Record<string, unknown> }> };
        const newToolCalls: ToolCall[] = toolCallsData.tool_calls.map((tc, index) => ({
          id: tc.id || `tool-${Date.now()}-${index}`,
          name: tc.name,
          arguments: tc.args || {},
          status: 'executing' as const,
        }));
        setCurrentToolCalls(newToolCalls);

        // Update the last assistant message with tool calls, or create one if none exists
        setMessages((prev) => {
          const lastMessage = prev[prev.length - 1];
          if (lastMessage?.role === 'assistant') {
            // Update existing assistant message
            return [
              ...prev.slice(0, -1),
              { ...lastMessage, tool_calls: newToolCalls },
            ];
          }
          // Create new assistant message with tool calls (tool_calls can arrive before tokens)
          return [
            ...prev,
            { role: 'assistant', content: '', tool_calls: newToolCalls },
          ];
        });
        break;
      }

      case 'tool_result': {
        // Backend sends {tool_call_id, content, status, tool}, we need {tool_call_id, result}
        const resultData = event.data as { tool_call_id?: string; content?: unknown; result?: unknown; tool?: string; status?: string };
        const toolCallId = resultData.tool_call_id;
        const toolName = resultData.tool;
        const result = resultData.content ?? resultData.result;
        const newStatus: ToolCallStatus = resultData.status === 'failed' ? 'error' : 'complete';

        // Helper to check if a tool call matches (by id, name, or single tool fallback)
        const matchesToolCall = (tc: ToolCall, totalCount: number): boolean => {
          if (toolCallId && tc.id === toolCallId) return true;
          if (toolName && tc.name === toolName) return true;
          if (totalCount === 1) return true; // Single tool call, must be this one
          return false;
        };

        setCurrentToolCalls((prev) =>
          prev.map((tc) =>
            matchesToolCall(tc, prev.length)
              ? { ...tc, status: newStatus, result }
              : tc
          )
        );

        // Update tool calls in messages - find the message with matching tool call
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

        // Track data changes to refresh after streaming completes
        if (toolName && newStatus === 'complete') {
          const dataType = DATA_WRITE_TOOLS[toolName];
          if (dataType) {
            pendingDataChanges.current.add(dataType);
          }
        }
        break;
      }

      case 'interrupt': {
        const interruptData = event.data as InterruptEventData;
        setApprovalRequest({
          interrupt_id: interruptData.interrupt_id,
          tool_name: interruptData.tool_name,
          tool_args: interruptData.tool_args,
          message: interruptData.message,
        });
        setIsStreaming(false);
        break;
      }

      case 'final_message': {
        // Backend sends final_message with conversation_id and full content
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
        // If complete event includes full content, use it (backend sends full response here)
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

        // Flush pending data changes now that streaming is complete
        if (pendingDataChanges.current.size > 0) {
          pendingDataChanges.current.forEach((dataType) => {
            onDataChanged?.(dataType);
          });
          pendingDataChanges.current.clear();
        }
        break;
      }

      case 'error': {
        const errorData = event.data as Record<string, unknown>;
        // Backend sends 'error' field, frontend type expects 'message'
        const errorMessage = (errorData.message || errorData.error || 'An error occurred') as string;
        onError?.(errorMessage);
        setIsStreaming(false);
        break;
      }

      case 'approval_decision': {
        // Approval was processed, streaming continues
        setApprovalRequest(null);
        setIsStreaming(true);
        break;
      }
    }
  }, [onError, onDataChanged]);

  const sendMessage = useCallback(
    async (prompt: string) => {
      if (isStreaming || !prompt.trim()) return;

      // Add user message
      setMessages((prev) => [...prev, { role: 'user', content: prompt }]);
      setIsStreaming(true);
      setApprovalRequest(null);

      try {
        abortControllerRef.current = new AbortController();

        const request = createSSERequest(API_ENDPOINTS.AGENTS.PROMPT, {
          prompt,
          conversation_id: conversationId,
          company_id: companyId,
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
        // Always reset streaming state when done
        setIsStreaming(false);
      }
    },
    [isStreaming, conversationId, companyId, processSSEStream, onError]
  );

  const createConversation = useCallback(async (forceNew: boolean = false) => {
    if (isStreaming) return;

    setMessages([]);
    setIsStreaming(true);
    setConversationId(null);
    setApprovalRequest(null);

    try {
      abortControllerRef.current = new AbortController();

      const request = createSSERequest(API_ENDPOINTS.AGENTS.CREATE_CONVERSATION, {
        company_id: companyId,
        force_new: forceNew,
      });

      const response = await fetch(request, {
        signal: abortControllerRef.current.signal,
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(errorText || `HTTP ${response.status}`);
      }

      // Check if response is JSON (resumed conversation) or SSE (new conversation)
      const contentType = response.headers.get('content-type') || '';

      if (contentType.includes('application/json')) {
        // Existing conversation resumed - load its messages
        const data = await response.json();
        if (data.status === 'success' && data.data?.conversation_id) {
          const resumedConversationId = data.data.conversation_id;

          // Fetch the conversation messages
          const convResponse = await authenticatedFetch(
            API_ENDPOINTS.AGENTS.CONVERSATION(resumedConversationId)
          );

          if (convResponse.ok) {
            const convData = await convResponse.json();
            if (convData.status === 'success') {
              setConversationId(resumedConversationId);

              // Transform backend messages to frontend Message format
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
      // Always reset streaming state when done
      setIsStreaming(false);
    }
  }, [isStreaming, companyId, processSSEStream, onError, authenticatedFetch]);

  const loadConversation = useCallback(
    async (targetConversationId: string) => {
      if (isStreaming) return;

      setIsStreaming(true);
      setApprovalRequest(null);

      try {
        const response = await authenticatedFetch(
          API_ENDPOINTS.AGENTS.CONVERSATION(targetConversationId)
        );

        if (!response.ok) {
          throw new Error('Failed to load conversation');
        }

        const data = await response.json();

        if (data.status === 'success') {
          setConversationId(targetConversationId);

          // Transform backend messages to frontend Message format
          const loadedMessages: Message[] = [];

          for (const msg of data.messages) {
            if (msg.role === 'user') {
              loadedMessages.push({
                role: 'user',
                content: msg.content,
              });
            } else if (msg.role === 'assistant') {
              // Check if this message has tool_calls
              if (msg.tool_calls && msg.tool_calls.length > 0) {
                const toolCalls: ToolCall[] = msg.tool_calls.map((tc: { id?: string; name: string; args?: Record<string, unknown> }) => ({
                  id: tc.id || `tool-${Date.now()}`,
                  name: tc.name,
                  arguments: tc.args || {},
                  status: 'complete' as const, // Historical tool calls are complete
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
            // Skip tool result messages - they're represented in tool_calls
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

  const respondToApproval = useCallback(
    async (approved: boolean, comment?: string) => {
      if (!approvalRequest || !conversationId) return;

      setIsStreaming(true);

      try {
        abortControllerRef.current = new AbortController();

        const request = createSSERequest(API_ENDPOINTS.AGENTS.APPROVAL, {
          conversation_id: conversationId,
          interrupt_id: approvalRequest.interrupt_id,
          approved,
          user_comment: comment,
        });

        const response = await fetch(request, {
          signal: abortControllerRef.current.signal,
        });

        if (!response.ok) {
          const errorText = await response.text();
          throw new Error(errorText || `HTTP ${response.status}`);
        }

        setApprovalRequest(null);
        await processSSEStream(response);
      } catch (error) {
        if (error instanceof Error && error.name === 'AbortError') {
          return;
        }
        const message = error instanceof Error ? error.message : 'Failed to process approval';
        onError?.(message);
      } finally {
        // Always reset streaming state when done
        setIsStreaming(false);
      }
    },
    [approvalRequest, conversationId, processSSEStream, onError]
  );

  const clearMessages = useCallback(() => {
    abortControllerRef.current?.abort();
    setMessages([]);
    setConversationId(null);
    setCurrentToolCalls([]);
    setApprovalRequest(null);
    setIsStreaming(false);
    currentAssistantContent.current = '';
  }, []);

  return {
    messages,
    isStreaming,
    conversationId,
    currentToolCalls,
    approvalRequest,
    sendMessage,
    createConversation,
    loadConversation,
    respondToApproval,
    clearMessages,
  };
}
