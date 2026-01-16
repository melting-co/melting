/**
 * Hook for managing MCP API tokens.
 *
 * - useMcpToken: Generate, list, and revoke MCP API keys
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

interface McpApiKey {
  id: string;
  name: string;
  prefix: string;
  created_at: string;
  last_used_at: string | null;
}

interface CreateKeyResponse {
  id: string;
  name: string;
  key: string; // Full key - only shown once
  prefix: string;
  created_at: string;
}

interface ApiResponse<T> {
  status: 'success' | 'error';
  data?: T;
  message?: string;
}

// =============================================================================
// useMcpToken Hook
// =============================================================================

interface UseMcpTokenResult {
  // Current token state (the most recent generated token)
  token: string | null;
  hasToken: boolean;
  keys: McpApiKey[];
  isLoading: boolean;
  error: string | null;
  // Actions
  generateToken: () => Promise<string | null>;
  revokeToken: (keyId: string) => Promise<boolean>;
  refetch: () => Promise<void>;
  isGenerating: boolean;
}

export function useMcpToken(): UseMcpTokenResult {
  const [keys, setKeys] = useState<McpApiKey[]>([]);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  // Fetch existing keys
  const fetchKeys = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<McpApiKey[]>>(
        API_ENDPOINTS.USERS.MCP_API_KEYS
      );

      if (response.status === 'success' && response.data) {
        setKeys(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch API keys');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch API keys';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  // Generate new token
  const generateToken = useCallback(async (): Promise<string | null> => {
    setIsGenerating(true);
    setError(null);

    try {
      // First, revoke any existing keys (we only want one active key for simplicity)
      for (const key of keys) {
        await authenticatedFetch<ApiResponse<null>>(
          API_ENDPOINTS.USERS.MCP_API_KEY(key.id),
          { method: 'DELETE' }
        );
      }

      // Create new key
      const response = await authenticatedFetch<ApiResponse<CreateKeyResponse>>(
        API_ENDPOINTS.USERS.MCP_API_KEYS,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: 'Claude Desktop' }),
        }
      );

      if (response.status === 'success' && response.data) {
        setToken(response.data.key);
        await fetchKeys(); // Refresh the list
        return response.data.key;
      } else {
        setError(response.message ?? 'Failed to generate API key');
        return null;
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to generate API key';
      setError(message);
      return null;
    } finally {
      setIsGenerating(false);
    }
  }, [authenticatedFetch, keys, fetchKeys]);

  // Revoke token
  const revokeToken = useCallback(
    async (keyId: string): Promise<boolean> => {
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<null>>(
          API_ENDPOINTS.USERS.MCP_API_KEY(keyId),
          { method: 'DELETE' }
        );

        if (response.status === 'success') {
          setToken(null);
          await fetchKeys();
          return true;
        } else {
          setError(response.message ?? 'Failed to revoke API key');
          return false;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to revoke API key';
        setError(message);
        return false;
      }
    },
    [authenticatedFetch, fetchKeys]
  );

  // Initial fetch
  useEffect(() => {
    fetchKeys();
  }, [fetchKeys]);

  return {
    token,
    hasToken: keys.length > 0,
    keys,
    isLoading,
    error,
    generateToken,
    revokeToken,
    refetch: fetchKeys,
    isGenerating,
  };
}
