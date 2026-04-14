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
      console.log('[SSE] Connection opened');
      if (hasConnectedRef.current) {
        console.log('[SSE] Reconnected — firing onReconnect');
        callbacksRef.current.onReconnect?.();
      }
      hasConnectedRef.current = true;
      setConnected(true);
      backoffRef.current = 1000;
    };

    // Named event listeners for each SSE event type
    es.addEventListener('text_delta', (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log('[SSE] text_delta', data.run_id?.slice(0, 8), data.content?.slice(0, 80));
        callbacksRef.current.onTextDelta(data);
      } catch (e) { console.error('[SSE] text_delta parse error', e); }
    });

    es.addEventListener('tool_call_start', (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log('[SSE] tool_call_start', data.run_id?.slice(0, 8), data.name);
        callbacksRef.current.onToolCallStart(data);
      } catch (e) { console.error('[SSE] tool_call_start parse error', e); }
    });

    es.addEventListener('tool_result', (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log('[SSE] tool_result', data.run_id?.slice(0, 8), data.name);
        callbacksRef.current.onToolResult(data);
      } catch (e) { console.error('[SSE] tool_result parse error', e); }
    });

    es.addEventListener('usage', (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log('[SSE] usage', data.run_id?.slice(0, 8), data.input_tokens, 'in', data.output_tokens, 'out');
        callbacksRef.current.onUsage(data);
      } catch (e) { console.error('[SSE] usage parse error', e); }
    });

    es.addEventListener('done', (event) => {
      try {
        const data = JSON.parse(event.data);
        console.log('[SSE] done', data.run_id?.slice(0, 8), data.status);
        callbacksRef.current.onDone(data);
      } catch (e) { console.error('[SSE] done parse error', e); }
    });

    es.addEventListener('error', (event) => {
      // SSE spec: named 'error' events carry data; connection errors don't
      if (event instanceof MessageEvent && event.data) {
        try {
          const data = JSON.parse(event.data);
          console.error('[SSE] error event', data);
          callbacksRef.current.onError(data);
        } catch (e) { console.error('[SSE] error parse error', e); }
      }
    });

    // Connection error — auto-reconnect with exponential backoff
    es.onerror = (e) => {
      console.warn('[SSE] Connection error, will reconnect in', backoffRef.current, 'ms', e);
      setConnected(false);
      es.close();
      eventSourceRef.current = null;

      const delay = backoffRef.current;
      backoffRef.current = Math.min(backoffRef.current * 2, MAX_BACKOFF_MS);

      reconnectTimerRef.current = setTimeout(() => {
        reconnectTimerRef.current = null;
        console.log('[SSE] Attempting reconnect...');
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
