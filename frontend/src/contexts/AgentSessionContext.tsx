/**
 * Agent Session Context (StudioPage level)
 *
 * Manages tabs, per-session messages, card IDs, and streaming text.
 * Uses useReducer for batched state updates. Subscribes to SSE events
 * from AgentConnectionContext.
 *
 * Performance: Only cardIds (string arrays) and messages (on done/error)
 * trigger context re-renders. Token deltas and card data updates never
 * touch context state — streaming text lives in a useRef, card data is
 * local to each card component.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useReducer,
  useRef,
  type ReactNode,
} from 'react';
import { useAgentConnection, type SSESubscriber } from './AgentConnectionContext';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useChatSessions } from '@/hooks/useChatSessions';
import { API_ENDPOINTS } from '@/lib/constants';
import { getToolTier, getToolConfig } from '@/components/studio/toolRegistry';
import type {
  AgentRun,
  ChatMessage,
  ChatSession,
  CanvasCardData,
  SSETextDelta,
  SSEToolCallStart,
  SSEToolResult,
  SSEDone,
  SSEError,
} from '@/types';

// =============================================================================
// Types
// =============================================================================

interface Tab {
  id: string;          // Same as session_id
  title: string;
  isRunning: boolean;
}

interface AgentSessionState {
  tabs: Tab[];
  activeTabId: string | null;
  sessions: Record<string, ChatSession>;
  messages: Record<string, ChatMessage[]>;
  cardIds: Record<string, string[]>;
}

interface InlineToolChipData {
  id: string;
  toolName: string;
  label: string;
}

export type RunPhase = 'thinking' | 'tool' | 'responding';

export interface ToolActivity {
  name: string;
  label: string;
  done: boolean;
  success?: boolean;
  input?: Record<string, unknown>;
  summary?: string;
}

export interface RunStatus {
  phase: RunPhase;
  tools: ToolActivity[];
}

interface AgentSessionContextType extends AgentSessionState {
  // Tab management
  openTab: (sessionId: string, title: string) => void;
  closeTab: (sessionId: string) => void;
  switchTab: (sessionId: string) => void;

  // Chat
  sendMessage: (sessionId: string, content: string) => Promise<AgentRun>;
  stopSession: (sessionId: string) => void;

  // Data loading
  loadSession: (sessionId: string) => Promise<void>;
  createSession: (model?: string) => Promise<ChatSession>;
  deleteSession: (sessionId: string) => Promise<void>;
  recentSessions: ChatSession[];
  isLoadingSessions: boolean;
  refetchSessions: () => Promise<void>;
  updateSession: (id: string, fields: { title?: string; status?: string }) => Promise<ChatSession>;

  // Streaming (ref, not state — read via rAF in StreamingText component)
  streamingTextRef: React.RefObject<Record<string, string>>;

  // Card data callbacks (for card components to register)
  cardDataCallbacksRef: React.RefObject<Record<string, (data: CanvasCardData) => void>>;

  // Inline tool chips (per session, for chat display)
  inlineToolChipsRef: React.RefObject<Record<string, InlineToolChipData[]>>;

  // Run status (ref, not state — read via rAF in AgentActivity component)
  runStatusRef: React.RefObject<Record<string, RunStatus>>;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// Reducer
// =============================================================================

type Action =
  | { type: 'OPEN_TAB'; sessionId: string; title: string }
  | { type: 'CLOSE_TAB'; sessionId: string }
  | { type: 'SWITCH_TAB'; sessionId: string }
  | { type: 'SET_SESSION'; session: ChatSession }
  | { type: 'SET_MESSAGES'; sessionId: string; messages: ChatMessage[] }
  | { type: 'APPEND_MESSAGE'; sessionId: string; message: ChatMessage }
  | { type: 'ADD_CARD_ID'; sessionId: string; cardId: string }
  | { type: 'SET_TAB_RUNNING'; sessionId: string; isRunning: boolean }
  | { type: 'SET_TAB_TITLE'; sessionId: string; title: string }
  | { type: 'MERGE_MESSAGES'; sessionId: string; messages: ChatMessage[] };

function sessionReducer(state: AgentSessionState, action: Action): AgentSessionState {
  switch (action.type) {
    case 'OPEN_TAB': {
      if (state.tabs.some((t) => t.id === action.sessionId)) {
        // Already open — just switch
        return { ...state, activeTabId: action.sessionId };
      }
      return {
        ...state,
        tabs: [
          ...state.tabs,
          { id: action.sessionId, title: action.title, isRunning: false },
        ],
        activeTabId: action.sessionId,
      };
    }

    case 'CLOSE_TAB': {
      const newTabs = state.tabs.filter((t) => t.id !== action.sessionId);
      let newActiveTabId = state.activeTabId;
      if (state.activeTabId === action.sessionId) {
        // Switch to last tab, or null if no tabs left
        newActiveTabId = newTabs.length > 0 ? newTabs[newTabs.length - 1]!.id : null;
      }
      // Clean up per-session state
      const { [action.sessionId]: _s, ...restSessions } = state.sessions;
      const { [action.sessionId]: _m, ...restMessages } = state.messages;
      const { [action.sessionId]: _c, ...restCardIds } = state.cardIds;
      return {
        ...state,
        tabs: newTabs,
        activeTabId: newActiveTabId,
        sessions: restSessions,
        messages: restMessages,
        cardIds: restCardIds,
      };
    }

    case 'SWITCH_TAB':
      return { ...state, activeTabId: action.sessionId };

    case 'SET_SESSION':
      return {
        ...state,
        sessions: { ...state.sessions, [action.session.id]: action.session },
      };

    case 'SET_MESSAGES':
      return {
        ...state,
        messages: { ...state.messages, [action.sessionId]: action.messages },
      };

    case 'APPEND_MESSAGE': {
      const existing = state.messages[action.sessionId] ?? [];
      // Dedup by ID
      if (existing.some((m) => m.id === action.message.id)) return state;
      return {
        ...state,
        messages: {
          ...state.messages,
          [action.sessionId]: [...existing, action.message],
        },
      };
    }

    case 'MERGE_MESSAGES': {
      const prev = state.messages[action.sessionId] ?? [];
      if (prev.length === 0) {
        return { ...state, messages: { ...state.messages, [action.sessionId]: action.messages } };
      }
      const existingIds = new Set(prev.map((m) => m.id));
      const newMsgs = action.messages.filter((m) => !existingIds.has(m.id));
      if (newMsgs.length === 0) return state;
      return {
        ...state,
        messages: { ...state.messages, [action.sessionId]: [...prev, ...newMsgs] },
      };
    }

    case 'ADD_CARD_ID': {
      const existing = state.cardIds[action.sessionId] ?? [];
      if (existing.includes(action.cardId)) return state;
      return {
        ...state,
        cardIds: {
          ...state.cardIds,
          [action.sessionId]: [...existing, action.cardId],
        },
      };
    }

    case 'SET_TAB_RUNNING':
      return {
        ...state,
        tabs: state.tabs.map((t) =>
          t.id === action.sessionId ? { ...t, isRunning: action.isRunning } : t
        ),
      };

    case 'SET_TAB_TITLE':
      return {
        ...state,
        tabs: state.tabs.map((t) =>
          t.id === action.sessionId ? { ...t, title: action.title } : t
        ),
      };

    default:
      return state;
  }
}

const initialState: AgentSessionState = {
  tabs: [],
  activeTabId: null,
  sessions: {},
  messages: {},
  cardIds: {},
};

// =============================================================================
// Context
// =============================================================================

const AgentSessionContext = createContext<AgentSessionContextType | undefined>(undefined);

// =============================================================================
// Provider
// =============================================================================

export function AgentSessionProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(sessionReducer, initialState);
  const connection = useAgentConnection();
  const authenticatedFetch = useAuthenticatedFetch();
  const {
    sessions: recentSessions,
    isLoading: isLoadingSessions,
    createSession: createSessionApi,
    updateSession: updateSessionApi,
    deleteSession: deleteSessionApi,
    refetch: refetchSessions,
  } = useChatSessions();

  // Streaming text: ref not state — StreamingText reads via rAF
  const streamingTextRef = useRef<Record<string, string>>({});

  // Run status: ref not state — AgentActivity component reads via rAF
  const runStatusRef = useRef<Record<string, RunStatus>>({});

  // Card data callbacks: card components register here to receive data
  const cardDataCallbacksRef = useRef<Record<string, (data: CanvasCardData) => void>>({});

  // Inline tool chips: per session, for chat display
  const inlineToolChipsRef = useRef<Record<string, InlineToolChipData[]>>({});

  // Track runs cancelled locally so we suppress the later SSE error event
  const cancelledRunsRef = useRef<Set<string>>(new Set());

  // Track which run maps to which session (local mirror for event routing)
  const runSessionMapRef = useRef<Record<string, string>>({});

  // Helper: get session ID for a run
  const getSessionForRun = useCallback(
    (runId: string): string | undefined => {
      return runSessionMapRef.current[runId] ?? connection.runToSession[runId];
    },
    [connection.runToSession]
  );

  // ---------------------------------------------------------------------------
  // SSE event subscriber — wired to AgentConnectionContext
  //
  // Uses refs for all closure variables so the subscriber is created once and
  // never torn down on state changes. Previously, state.tabs and getSessionForRun
  // were in the dependency array, causing unsubscribe/subscribe churn on every
  // tab switch — SSE events arriving during the gap were silently dropped.
  // ---------------------------------------------------------------------------

  const getSessionForRunRef = useRef(getSessionForRun);
  getSessionForRunRef.current = getSessionForRun;

  const tabsRef = useRef(state.tabs);
  tabsRef.current = state.tabs;

  // Initialized below after fetchMessagesForSession is defined; kept current
  // via a sync assignment after the useCallback.
  const fetchMessagesRef = useRef<typeof fetchMessagesForSession>(null!);

  // Initialized below after recoverActiveRuns is defined.
  const recoverActiveRunsRef = useRef<() => void>(() => {});

  // Track sessions already being recovered to prevent redundant fetches
  // when multiple SSE events arrive before the first dispatch processes.
  const recoveringSessionsRef = useRef<Set<string>>(new Set());

  /**
   * Resolve session ID for an SSE event. Falls back to session_id from the
   * event payload (added so page reloads can route events without a local
   * run-to-session mapping). Auto-registers the mapping for future events.
   */
  const resolveSession = (runId: string, eventSessionId?: string): string | undefined => {
    const local = getSessionForRunRef.current(runId);
    if (local) return local;
    if (eventSessionId) {
      // Auto-register so subsequent events for this run route instantly
      runSessionMapRef.current[runId] = eventSessionId;

      // Ensure the tab exists and shows as running. Only fetch messages
      // once per session to avoid redundant requests from rapid events.
      if (!recoveringSessionsRef.current.has(eventSessionId)) {
        recoveringSessionsRef.current.add(eventSessionId);
        const tabs = tabsRef.current;
        if (!tabs.some((t) => t.id === eventSessionId)) {
          dispatch({ type: 'OPEN_TAB', sessionId: eventSessionId, title: 'Chat' });
          fetchMessagesRef.current(eventSessionId);
        }
        // Always dispatch SET_TAB_RUNNING — the stale tabs snapshot may not
        // include the tab we just opened, so find() would miss it.
        dispatch({ type: 'SET_TAB_RUNNING', sessionId: eventSessionId, isRunning: true });
        if (!runStatusRef.current[eventSessionId]) {
          runStatusRef.current[eventSessionId] = { phase: 'thinking', tools: [] };
        }
      }
      return eventSessionId;
    }
    return undefined;
  };

  useEffect(() => {
    const subscriber: SSESubscriber = {
      onTextDelta: (event: SSETextDelta) => {
        const sessionId = resolveSession(event.run_id, event.session_id);
        if (!sessionId) return;

        // Append to streaming text ref (no state update = no re-render)
        const prevText = streamingTextRef.current[sessionId] ?? '';
        streamingTextRef.current[sessionId] = prevText + event.content;
        const prevStatus = runStatusRef.current[sessionId];
        runStatusRef.current[sessionId] = {
          phase: 'responding',
          tools: prevStatus?.tools ?? [],
        };
      },

      onToolCallStart: (event: SSEToolCallStart) => {
        const sessionId = resolveSession(event.run_id, event.session_id);
        if (!sessionId) return;

        const tier = getToolTier(event.name);
        const config = getToolConfig(event.name);
        const current = runStatusRef.current[sessionId];
        const tools = current?.tools ?? [];
        // Add this tool to the list (skip silent tools)
        if (tier !== 'silent') {
          tools.push({
            name: event.name,
            label: config?.label ?? event.name,
            done: false,
            input: event.input,
          });
        }
        runStatusRef.current[sessionId] = { phase: 'tool', tools };

        if (tier === 'card') {
          // Add card ID to context (triggers re-render for card grid)
          dispatch({ type: 'ADD_CARD_ID', sessionId, cardId: event.id });

          // Notify card component via callback (card mounts in loading state)
          const cardData: CanvasCardData = {
            id: event.id,
            toolName: event.name,
            runId: event.run_id,
            label: config?.label ?? event.name,
            data: null,
            isLoading: true,
            timestamp: Date.now(),
          };
          cardDataCallbacksRef.current[event.id]?.(cardData);
        }
        // Inline and silent: no action on tool_call_start
      },

      onToolResult: (event: SSEToolResult) => {
        const sessionId = resolveSession(event.run_id, event.session_id);
        if (!sessionId) return;

        // Mark tool as done in the activity list with result info
        const currentStatus = runStatusRef.current[sessionId];
        if (currentStatus?.tools) {
          const tool = currentStatus.tools.find((t) => t.name === event.name && !t.done);
          if (tool) {
            tool.done = true;
            tool.summary = event.summary;
            // Detect success from result content
            if (event.result) {
              try {
                const parsed = JSON.parse(event.result);
                tool.success = parsed.success !== false && !parsed.error;
              } catch {
                tool.success = !event.result.startsWith('Error:');
              }
            } else {
              tool.success = true;
            }
          }
        }

        const tier = getToolTier(event.name);

        if (tier === 'card') {
          // Parse result data
          let parsedData: unknown = null;
          if (event.result) {
            try {
              parsedData = JSON.parse(event.result);
            } catch {
              parsedData = event.summary ?? event.result;
            }
          } else if (event.summary) {
            parsedData = event.summary;
          }

          const config = getToolConfig(event.name);
          const cardData: CanvasCardData = {
            id: event.id,
            toolName: event.name,
            runId: event.run_id,
            label: config?.label ?? event.name,
            data: parsedData,
            isLoading: false,
            timestamp: Date.now(),
          };
          cardDataCallbacksRef.current[event.id]?.(cardData);
        } else if (tier === 'inline') {
          const config = getToolConfig(event.name);
          const chips = inlineToolChipsRef.current[sessionId] ?? [];
          inlineToolChipsRef.current[sessionId] = [
            ...chips,
            { id: event.id, toolName: event.name, label: config?.label ?? event.name },
          ];
        }
        // Silent: no action
      },

      onUsage: () => {
        // Usage tracking — could aggregate later, no UI action now
      },

      onDone: (event: SSEDone) => {
        // Skip if already handled by local cancel
        if (cancelledRunsRef.current.has(event.run_id)) {
          cancelledRunsRef.current.delete(event.run_id);
          delete runSessionMapRef.current[event.run_id];
          return;
        }

        const sessionId = resolveSession(event.run_id, event.session_id);
        if (!sessionId) return;

        // Move streaming text to a final assistant message
        const streamedContent = streamingTextRef.current[sessionId];
        if (streamedContent) {
          const inlineChips = inlineToolChipsRef.current[sessionId] ?? [];
          const toolResults = inlineChips.map((chip) => ({
            id: chip.id,
            name: chip.toolName,
            summary: chip.label,
          }));

          const finalMessage: ChatMessage = {
            id: `streamed-${event.run_id}`,
            session_id: sessionId,
            agent_run_id: event.run_id,
            role: 'assistant',
            content: streamedContent,
            tool_calls: null,
            tool_results: toolResults.length > 0 ? toolResults : null,
            model: null,
            input_tokens: null,
            output_tokens: null,
            cost_cents: null,
            created_at: new Date().toISOString(),
          };
          dispatch({ type: 'APPEND_MESSAGE', sessionId, message: finalMessage });

          // Clear streaming state
          delete streamingTextRef.current[sessionId];
          delete inlineToolChipsRef.current[sessionId];
        }

        delete runStatusRef.current[sessionId];
        dispatch({ type: 'SET_TAB_RUNNING', sessionId, isRunning: false });
        delete runSessionMapRef.current[event.run_id];
      },

      onError: (event: SSEError) => {
        // Skip if already handled by local cancel
        if (cancelledRunsRef.current.has(event.run_id)) {
          cancelledRunsRef.current.delete(event.run_id);
          delete runSessionMapRef.current[event.run_id];
          return;
        }

        const sessionId = resolveSession(event.run_id, event.session_id);
        if (!sessionId) return;

        // Add error message to chat
        const errorMessage: ChatMessage = {
          id: `error-${event.run_id}`,
          session_id: sessionId,
          agent_run_id: event.run_id,
          role: 'assistant',
          content: `Error: ${event.message}`,
          tool_calls: null,
          tool_results: null,
          model: null,
          input_tokens: null,
          output_tokens: null,
          cost_cents: null,
          created_at: new Date().toISOString(),
        };
        dispatch({ type: 'APPEND_MESSAGE', sessionId, message: errorMessage });

        // Clear streaming state
        delete streamingTextRef.current[sessionId];
        delete inlineToolChipsRef.current[sessionId];
        delete runStatusRef.current[sessionId];
        dispatch({ type: 'SET_TAB_RUNNING', sessionId, isRunning: false });
        delete runSessionMapRef.current[event.run_id];
      },

      onReconnect: () => {
        // Clear stuck running state — if a run completed while disconnected,
        // we won't receive the done event again (SSE cache may have evicted it).
        // Reset isRunning so the input is unblocked; refetching messages will
        // surface any completed assistant response.
        for (const tab of tabsRef.current) {
          if (tab.isRunning) {
            dispatch({ type: 'SET_TAB_RUNNING', sessionId: tab.id, isRunning: false });
            delete runStatusRef.current[tab.id];
            delete streamingTextRef.current[tab.id];
            delete inlineToolChipsRef.current[tab.id];
          }
        }
        // Refetch messages for all open tabs to fill gaps
        for (const tab of tabsRef.current) {
          fetchMessagesRef.current(tab.id);
        }
        // Recover active runs from backend (e.g., after page reload)
        recoverActiveRunsRef.current();
      },
    };

    connection.subscribe(subscriber);
    return () => connection.unsubscribe();
  }, [connection.subscribe, connection.unsubscribe]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------------------------------------------------------------------
  // Data fetching
  // ---------------------------------------------------------------------------

  const fetchMessagesForSession = useCallback(
    async (sessionId: string) => {
      try {
        const response = await authenticatedFetch<ApiResponse<ChatMessage[]>>(
          API_ENDPOINTS.CHAT.MESSAGES(sessionId)
        );
        if (response.status === 'success' && response.data) {
          dispatch({ type: 'MERGE_MESSAGES', sessionId, messages: response.data });
        }
      } catch {
        // Handled by useAuthenticatedFetch
      }
    },
    [authenticatedFetch]
  );
  fetchMessagesRef.current = fetchMessagesForSession;

  /**
   * Fetch active runs from backend and restore run-to-session mappings.
   * Called on SSE reconnect (including page reload) so in-flight runs
   * can be tracked and their SSE events routed correctly.
   */
  const recoverActiveRuns = useCallback(async () => {
    try {
      const response = await authenticatedFetch<ApiResponse<AgentRun[]>>(
        `${API_ENDPOINTS.AGENTS.RUNS}?status=running`
      );
      if (response.status === 'success' && response.data) {
        for (const run of response.data) {
          if (!run.session_id) continue;
          // Restore run-to-session mapping
          runSessionMapRef.current[run.id] = run.session_id;
          connection.registerRun(run, run.session_id);
          // Open tab if needed and mark as running
          dispatch({ type: 'OPEN_TAB', sessionId: run.session_id, title: 'Chat' });
          dispatch({ type: 'SET_TAB_RUNNING', sessionId: run.session_id, isRunning: true });
          if (!runStatusRef.current[run.session_id]) {
            runStatusRef.current[run.session_id] = { phase: 'thinking', tools: [] };
          }
          // Fetch messages so the conversation is visible
          fetchMessagesForSession(run.session_id);
        }
      }
    } catch (err) {
      // Best-effort — SSE events with session_id will still route correctly
      console.warn('[AgentSession] Failed to recover active runs:', err);
    }
  }, [authenticatedFetch, connection, fetchMessagesForSession]);
  recoverActiveRunsRef.current = recoverActiveRuns;

  // Recover active runs on mount — handles navigating away from /studio and back.
  // The SSE connection never drops in that case, so onReconnect doesn't fire.
  useEffect(() => {
    recoverActiveRuns();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------------------------------------------------------------------
  // Actions
  // ---------------------------------------------------------------------------

  const openTab = useCallback((sessionId: string, title: string) => {
    dispatch({ type: 'OPEN_TAB', sessionId, title });
  }, []);

  const closeTab = useCallback((sessionId: string) => {
    // Clean up streaming/chip/status state
    delete streamingTextRef.current[sessionId];
    delete inlineToolChipsRef.current[sessionId];
    delete runStatusRef.current[sessionId];
    recoveringSessionsRef.current.delete(sessionId);
    dispatch({ type: 'CLOSE_TAB', sessionId });
  }, []);

  const switchTab = useCallback((sessionId: string) => {
    dispatch({ type: 'SWITCH_TAB', sessionId });
  }, []);

  const loadSession = useCallback(
    async (sessionId: string) => {
      try {
        const response = await authenticatedFetch<ApiResponse<ChatSession>>(
          API_ENDPOINTS.CHAT.GET(sessionId)
        );
        if (response.status === 'success' && response.data) {
          dispatch({ type: 'SET_SESSION', session: response.data });
        }
      } catch {
        // Handled by useAuthenticatedFetch
      }
      await fetchMessagesForSession(sessionId);
    },
    [authenticatedFetch, fetchMessagesForSession]
  );

  const createSession = useCallback(
    async (model?: string): Promise<ChatSession> => {
      const session = await createSessionApi(model);
      dispatch({ type: 'SET_SESSION', session });
      dispatch({
        type: 'OPEN_TAB',
        sessionId: session.id,
        title: session.title ?? 'New Chat',
      });
      return session;
    },
    [createSessionApi]
  );

  const deleteSession = useCallback(
    async (sessionId: string): Promise<void> => {
      closeTab(sessionId);
      try {
        await deleteSessionApi(sessionId);
      } catch {
        // API returns 204 No Content — response parsing may fail.
        // Refetch to ensure sidebar is in sync with backend.
      }
      await refetchSessions();
    },
    [closeTab, deleteSessionApi, refetchSessions]
  );

  const sendMessage = useCallback(
    async (
      sessionId: string,
      content: string,
    ): Promise<AgentRun> => {
      const userMessage: ChatMessage = {
        id: `pending-${Date.now()}`,
        session_id: sessionId,
        agent_run_id: null,
        role: 'user',
        content,
        tool_calls: null,
        tool_results: null,
        model: null,
        input_tokens: null,
        output_tokens: null,
        cost_cents: null,
        created_at: new Date().toISOString(),
      };
      dispatch({ type: 'APPEND_MESSAGE', sessionId, message: userMessage });

      const body: Record<string, unknown> = { content };

      const response = await authenticatedFetch<ApiResponse<AgentRun>>(
        API_ENDPOINTS.CHAT.SEND(sessionId),
        { method: 'POST', body }
      );

      if (response.status !== 'success' || !response.data) {
        throw new Error(response.message ?? 'Failed to send message');
      }

      const run = response.data;

      // Register run for SSE event routing
      connection.registerRun(run, sessionId);
      runSessionMapRef.current[run.id] = sessionId;

      // Update tab state
      dispatch({ type: 'SET_TAB_RUNNING', sessionId, isRunning: true });
      runStatusRef.current[sessionId] = { phase: 'thinking', tools: [] };

      // Auto-set tab title from first message
      const tab = tabsRef.current.find((t) => t.id === sessionId);
      if (tab && tab.title === 'New Chat') {
        const title = content.length > 40 ? content.slice(0, 40) + '...' : content;
        dispatch({ type: 'SET_TAB_TITLE', sessionId, title });
        // Sync sidebar — sessions list is stale after server sets title
        void refetchSessions();
      }

      return run;
    },
    [authenticatedFetch, connection, refetchSessions]
  );

  const stopSession = useCallback(
    (sessionId: string) => {
      // Find the active run for this session
      const runId = Object.entries(connection.runToSession).find(
        ([, sid]) => sid === sessionId
      )?.[0];

      if (runId) {
        // Mark as locally cancelled so later SSE events are suppressed
        cancelledRunsRef.current.add(runId);
        // Fire-and-forget backend cancel
        connection.cancelRun(runId);
      }

      // Immediately update UI — no waiting for SSE round-trip
      dispatch({ type: 'SET_TAB_RUNNING', sessionId, isRunning: false });

      // Save partial streamed text (if any) and mark the message as cancelled
      const streamedContent = streamingTextRef.current[sessionId] ?? '';
      const inlineChips = inlineToolChipsRef.current[sessionId] ?? [];
      const toolResults = inlineChips.map((chip) => ({
        id: chip.id,
        name: chip.toolName,
        summary: chip.label,
      }));

      const partialMessage: ChatMessage = {
        id: `cancelled-${runId ?? Date.now()}`,
        session_id: sessionId,
        agent_run_id: runId ?? null,
        role: 'assistant',
        content: streamedContent,
        tool_calls: null,
        tool_results: toolResults.length > 0 ? toolResults : null,
        model: null,
        input_tokens: null,
        output_tokens: null,
        cost_cents: null,
        created_at: new Date().toISOString(),
      };
      dispatch({ type: 'APPEND_MESSAGE', sessionId, message: partialMessage });

      // Clean up streaming state
      delete streamingTextRef.current[sessionId];
      delete inlineToolChipsRef.current[sessionId];
      delete runStatusRef.current[sessionId];
      if (runId) {
        delete runSessionMapRef.current[runId];
      }
    },
    [connection]
  );

  return (
    <AgentSessionContext.Provider
      value={{
        ...state,
        openTab,
        closeTab,
        switchTab,
        sendMessage,
        stopSession,
        loadSession,
        createSession,
        deleteSession,
        updateSession: updateSessionApi,
        recentSessions,
        isLoadingSessions,
        refetchSessions,
        streamingTextRef,
        cardDataCallbacksRef,
        inlineToolChipsRef,
        runStatusRef,
      }}
    >
      {children}
    </AgentSessionContext.Provider>
  );
}

// =============================================================================
// Hook
// =============================================================================

export function useAgentSession() {
  const context = useContext(AgentSessionContext);
  if (context === undefined) {
    throw new Error('useAgentSession must be used within an AgentSessionProvider');
  }
  return context;
}
