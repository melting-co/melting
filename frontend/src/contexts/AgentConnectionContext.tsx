/**
 * Agent Connection Context (app level)
 *
 * Manages the SSE connection and active run tracking. Lives in SmartLayout
 * so the SSE stream stays connected when the user navigates away from /studio.
 *
 * AgentSessionContext (StudioPage level) subscribes to events via a ref-based
 * callback. If no subscriber is registered (user navigated away), events are
 * no-oped but runs are still tracked.
 */

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { useAgentSSE, type SSECallbacks } from '@/hooks/useAgentSSE';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  AgentRun,
  SSETextDelta,
  SSEToolCallStart,
  SSEToolResult,
  SSEUsage,
  SSEDone,
  SSEError,
} from '@/types';

// =============================================================================
// Types
// =============================================================================

/** Subscriber callback — registered by AgentSessionContext */
export interface SSESubscriber {
  onTextDelta: (event: SSETextDelta) => void;
  onToolCallStart: (event: SSEToolCallStart) => void;
  onToolResult: (event: SSEToolResult) => void;
  onUsage: (event: SSEUsage) => void;
  onDone: (event: SSEDone) => void;
  onError: (event: SSEError) => void;
  onReconnect: () => void;
}

interface AgentConnectionContextType {
  sseConnected: boolean;
  activeRuns: Record<string, AgentRun>;
  runToSession: Record<string, string>;
  registerRun: (run: AgentRun, sessionId: string) => void;
  cancelRun: (runId: string) => Promise<void>;
  subscribe: (subscriber: SSESubscriber) => void;
  unsubscribe: () => void;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// Context
// =============================================================================

const AgentConnectionContext = createContext<AgentConnectionContextType | undefined>(undefined);

// =============================================================================
// Provider
// =============================================================================

export function AgentConnectionProvider({ children }: { children: ReactNode }) {
  const [activeRuns, setActiveRuns] = useState<Record<string, AgentRun>>({});
  const [runToSession, setRunToSession] = useState<Record<string, string>>({});
  const subscriberRef = useRef<SSESubscriber | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  // SSE callbacks — forward to subscriber if present, always track runs
  const sseCallbacks: SSECallbacks = {
    onTextDelta: (event) => {
      subscriberRef.current?.onTextDelta(event);
    },

    onToolCallStart: (event) => {
      subscriberRef.current?.onToolCallStart(event);
    },

    onToolResult: (event) => {
      subscriberRef.current?.onToolResult(event);
    },

    onUsage: (event) => {
      subscriberRef.current?.onUsage(event);
    },

    onDone: (event) => {
      // Update run status (respect cancelled status from backend)
      const status = event.status === 'cancelled' ? 'cancelled' : 'completed';
      setActiveRuns((prev) => {
        const run = prev[event.run_id];
        if (!run) return prev;
        const { [event.run_id]: _, ...rest } = prev;
        return { ...rest, [event.run_id]: { ...run, status } };
      });

      // Clean up completed run after a short delay (let session context process first)
      setTimeout(() => {
        setActiveRuns((prev) => {
          const { [event.run_id]: _, ...rest } = prev;
          return rest;
        });
        setRunToSession((prev) => {
          const { [event.run_id]: _, ...rest } = prev;
          return rest;
        });
      }, 1000);

      subscriberRef.current?.onDone(event);
    },

    onError: (event) => {
      // Update run status
      setActiveRuns((prev) => {
        const run = prev[event.run_id];
        if (!run) return prev;
        const { [event.run_id]: _, ...rest } = prev;
        return { ...rest, [event.run_id]: { ...run, status: 'failed', error: event.message } };
      });

      // Clean up failed run
      setTimeout(() => {
        setActiveRuns((prev) => {
          const { [event.run_id]: _, ...rest } = prev;
          return rest;
        });
        setRunToSession((prev) => {
          const { [event.run_id]: _, ...rest } = prev;
          return rest;
        });
      }, 1000);

      subscriberRef.current?.onError(event);
    },

    onReconnect: () => {
      subscriberRef.current?.onReconnect();
    },
  };

  const { connected } = useAgentSSE(sseCallbacks);

  const registerRun = useCallback((run: AgentRun, sessionId: string) => {
    setActiveRuns((prev) => ({ ...prev, [run.id]: run }));
    setRunToSession((prev) => ({ ...prev, [run.id]: sessionId }));
  }, []);

  const cancelRun = useCallback(
    async (runId: string) => {
      try {
        await authenticatedFetch<ApiResponse<AgentRun>>(
          API_ENDPOINTS.AGENTS.CANCEL(runId),
          { method: 'POST' }
        );
        setActiveRuns((prev) => {
          const run = prev[runId];
          if (!run) return prev;
          return { ...prev, [runId]: { ...run, status: 'cancelled' } };
        });
      } catch {
        // Cancel failed — run may have already completed
      }
    },
    [authenticatedFetch]
  );

  const subscribe = useCallback((subscriber: SSESubscriber) => {
    subscriberRef.current = subscriber;
  }, []);

  const unsubscribe = useCallback(() => {
    subscriberRef.current = null;
  }, []);

  const contextValue = useMemo(
    () => ({
      sseConnected: connected,
      activeRuns,
      runToSession,
      registerRun,
      cancelRun,
      subscribe,
      unsubscribe,
    }),
    [connected, activeRuns, runToSession, registerRun, cancelRun, subscribe, unsubscribe]
  );

  return (
    <AgentConnectionContext.Provider value={contextValue}>
      {children}
    </AgentConnectionContext.Provider>
  );
}

// =============================================================================
// Hook
// =============================================================================

export function useAgentConnection() {
  const context = useContext(AgentConnectionContext);
  if (context === undefined) {
    throw new Error('useAgentConnection must be used within an AgentConnectionProvider');
  }
  return context;
}
