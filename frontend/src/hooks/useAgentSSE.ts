/**
 * Hook for multiplexed SSE connection to the agent streaming endpoint.
 *
 * Connects directly to the backend API (not through Vite proxy) because
 * Vite's http-proxy buffers SSE responses, preventing real-time streaming.
 *
 * Manages a single EventSource that receives all agent events for the user.
 * Events are demuxed by run_id at the consumer level (AgentSessionContext).
 * Auto-reconnects with exponential backoff on disconnect.
 */

import { useEffect, useRef, useState, useCallback } from 'react';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  SSETextDelta,
  SSEToolCallStart,
  SSEToolResult,
  SSEUsage,
  SSEDone,
  SSEError,
} from '@/types';

export interface SSECallbacks {
  onTextDelta: (event: SSETextDelta) => void;
  onToolCallStart: (event: SSEToolCallStart) => void;
  onToolResult: (event: SSEToolResult) => void;
  onUsage: (event: SSEUsage) => void;
  onDone: (event: SSEDone) => void;
  onError: (event: SSEError) => void;
  onReconnect?: () => void;
}

const MAX_BACKOFF_MS = 30_000;

/**
 * Build the SSE URL. In development, connects directly to the backend
 * to bypass Vite proxy buffering. In production, uses relative path.
 */
function getSSEUrl(): string {
  const path = API_ENDPOINTS.AGENTS.STREAM;
  if (import.meta.env.DEV) {
    const apiPort = import.meta.env.VITE_API_PORT || '8000';
    return `http://localhost:${apiPort}${path}`;
  }
  return path;
}

export function useAgentSSE(callbacks: SSECallbacks) {
  const [connected, setConnected] = useState(false);
  const eventSourceRef = useRef<EventSource | null>(null);
  const backoffRef = useRef(1000);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const hasConnectedRef = useRef(false);

  // Store callbacks in refs to avoid stale closures (same pattern as useEnrichJob)
  const callbacksRef = useRef(callbacks);
  useEffect(() => {
    callbacksRef.current = callbacks;
  }, [callbacks]);

  const connect = useCallback(() => {
    // Clean up existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const es = new EventSource(getSSEUrl(), { withCredentials: true });
    eventSourceRef.current = es;

    es.onopen = () => {
      if (hasConnectedRef.current) {
        callbacksRef.current.onReconnect?.();
      }
      hasConnectedRef.current = true;
      setConnected(true);
      backoffRef.current = 1000;
    };

    // Named event listeners for each SSE event type
    es.addEventListener('text_delta', (event) => {
      try {
        callbacksRef.current.onTextDelta(JSON.parse(event.data));
      } catch { /* ignore parse errors */ }
    });

    es.addEventListener('tool_call_start', (event) => {
      try {
        callbacksRef.current.onToolCallStart(JSON.parse(event.data));
      } catch { /* ignore parse errors */ }
    });

    es.addEventListener('tool_result', (event) => {
      try {
        callbacksRef.current.onToolResult(JSON.parse(event.data));
      } catch { /* ignore parse errors */ }
    });

    es.addEventListener('usage', (event) => {
      try {
        callbacksRef.current.onUsage(JSON.parse(event.data));
      } catch { /* ignore parse errors */ }
    });

    es.addEventListener('done', (event) => {
      try {
        callbacksRef.current.onDone(JSON.parse(event.data));
      } catch { /* ignore parse errors */ }
    });

    es.addEventListener('error', (event) => {
      // SSE spec: named 'error' events carry data; connection errors don't
      if (event instanceof MessageEvent && event.data) {
        try {
          callbacksRef.current.onError(JSON.parse(event.data));
        } catch { /* ignore parse errors */ }
      }
    });

    // Connection error — auto-reconnect with exponential backoff
    es.onerror = () => {
      setConnected(false);
      es.close();
      eventSourceRef.current = null;

      const delay = backoffRef.current;
      backoffRef.current = Math.min(backoffRef.current * 2, MAX_BACKOFF_MS);

      reconnectTimerRef.current = setTimeout(() => {
        reconnectTimerRef.current = null;
        connect();
      }, delay);
    };
  }, []);

  // Connect on mount, cleanup on unmount
  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
    };
  }, [connect]);

  const reconnect = useCallback(() => {
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
    backoffRef.current = 1000;
    connect();
  }, [connect]);

  return { connected, reconnect };
}
