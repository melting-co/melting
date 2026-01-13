/**
 * Hook for Gmail OAuth connection management.
 *
 * - useGmailStatus: Check if Gmail is connected
 * - useGmailConnect: Initiate OAuth flow
 * - useGmailDisconnect: Disconnect Gmail account
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

interface GmailStatus {
  connected: boolean;
  email: string | null;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// useGmailStatus Hook
// =============================================================================

interface UseGmailStatusResult {
  isConnected: boolean;
  email: string | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useGmailStatus(): UseGmailStatusResult {
  const [status, setStatus] = useState<GmailStatus>({ connected: false, email: null });
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchStatus = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<GmailStatus>>(
        API_ENDPOINTS.GMAIL.STATUS
      );

      if (response.status === 'success' && response.data) {
        setStatus(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch Gmail status');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch Gmail status';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  return {
    isConnected: status.connected,
    email: status.email,
    isLoading,
    error,
    refetch: fetchStatus,
  };
}

// =============================================================================
// useGmailConnect Hook
// =============================================================================

interface UseGmailConnectResult {
  connect: () => Promise<void>;
  isConnecting: boolean;
  error: string | null;
}

export function useGmailConnect(): UseGmailConnectResult {
  const [isConnecting, setIsConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const connect = useCallback(async () => {
    setIsConnecting(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<{ authorization_url: string }>>(
        API_ENDPOINTS.GMAIL.AUTHORIZE
      );

      if (response.status === 'success' && response.data?.authorization_url) {
        // Redirect to Google OAuth
        window.location.href = response.data.authorization_url;
      } else {
        setError(response.message ?? 'Failed to get authorization URL');
        setIsConnecting(false);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to connect Gmail';
      setError(message);
      setIsConnecting(false);
    }
    // Note: Don't set isConnecting to false on success - we're redirecting away
  }, [authenticatedFetch]);

  return {
    connect,
    isConnecting,
    error,
  };
}

// =============================================================================
// useGmailDisconnect Hook
// =============================================================================

interface UseGmailDisconnectResult {
  disconnect: () => Promise<boolean>;
  isDisconnecting: boolean;
  error: string | null;
}

export function useGmailDisconnect(): UseGmailDisconnectResult {
  const [isDisconnecting, setIsDisconnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const disconnect = useCallback(async (): Promise<boolean> => {
    setIsDisconnecting(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<null>>(
        API_ENDPOINTS.GMAIL.DISCONNECT,
        { method: 'DELETE' }
      );

      if (response.status === 'success') {
        return true;
      } else {
        setError(response.message ?? 'Failed to disconnect Gmail');
        return false;
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to disconnect Gmail';
      setError(message);
      return false;
    } finally {
      setIsDisconnecting(false);
    }
  }, [authenticatedFetch]);

  return {
    disconnect,
    isDisconnecting,
    error,
  };
}
