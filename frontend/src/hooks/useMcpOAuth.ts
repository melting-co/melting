/**
 * Hook for managing MCP OAuth consents.
 *
 * OAuth 2.1 flow for Claude MCP integration:
 * 1. User clicks "Connect" in Claude Desktop
 * 2. Claude redirects to /api/mcp/authorize
 * 3. User sees consent page and approves
 * 4. Claude receives OAuth token automatically
 *
 * This hook manages the list of authorized clients (consents).
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

export interface McpOAuthConsent {
  client_id: string;
  client_name: string;
  scopes: string[];
  granted_at: string;
}

interface ConsentsResponse {
  consents: McpOAuthConsent[];
}

interface ApiResponse<T> {
  status: 'success' | 'error';
  data?: T;
  message?: string;
}

// =============================================================================
// useMcpOAuthConsents Hook
// =============================================================================

interface UseMcpOAuthConsentsResult {
  consents: McpOAuthConsent[];
  isLoading: boolean;
  error: string | null;
  revokeConsent: (clientId: string) => Promise<boolean>;
  refetch: () => Promise<void>;
  isRevoking: boolean;
}

export function useMcpOAuthConsents(): UseMcpOAuthConsentsResult {
  const [consents, setConsents] = useState<McpOAuthConsent[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRevoking, setIsRevoking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  // Fetch existing consents
  const fetchConsents = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ConsentsResponse>(
        API_ENDPOINTS.MCP.CONSENTS
      );

      // Response format: { consents: [...] }
      if (response.consents) {
        setConsents(response.consents);
      } else {
        setConsents([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch OAuth consents';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  // Revoke consent for a client
  const revokeConsent = useCallback(
    async (clientId: string): Promise<boolean> => {
      setIsRevoking(true);
      setError(null);

      try {
        await authenticatedFetch<ApiResponse<null>>(
          API_ENDPOINTS.MCP.REVOKE_CONSENT(clientId),
          { method: 'DELETE' }
        );

        // Refresh the list after revocation
        await fetchConsents();
        return true;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to revoke consent';
        setError(message);
        return false;
      } finally {
        setIsRevoking(false);
      }
    },
    [authenticatedFetch, fetchConsents]
  );

  // Initial fetch
  useEffect(() => {
    fetchConsents();
  }, [fetchConsents]);

  return {
    consents,
    isLoading,
    error,
    revokeConsent,
    refetch: fetchConsents,
    isRevoking,
  };
}
