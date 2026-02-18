/**
 * Authenticated Fetch Hook
 *
 * Wraps fetch with:
 * - credentials: 'include' for cookie-based auth
 * - Auto-logout on 401 responses
 * - FormData handling for file uploads
 *
 * Pattern matches v1 frontend for consistency.
 */

import { useCallback } from 'react';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';

interface FetchOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
}

export function useAuthenticatedFetch() {
  const { logout } = useAuth();
  const { toast } = useToast();

  const authenticatedFetch = useCallback(
    async <T>(url: string, options: FetchOptions = {}): Promise<T> => {
      const { body, headers: customHeaders, ...restOptions } = options;

      // Build headers
      const headers: Record<string, string> = {
        ...(customHeaders as Record<string, string>),
      };

      // Don't set Content-Type for FormData (browser sets it with boundary)
      if (!(body instanceof FormData)) {
        headers['Content-Type'] = 'application/json';
      }

      // Build fetch options
      const fetchOptions: RequestInit = {
        ...restOptions,
        headers,
        credentials: 'include', // Include cookies (session_id)
      };

      // Handle body
      if (body !== undefined) {
        if (body instanceof FormData) {
          fetchOptions.body = body;
        } else {
          fetchOptions.body = JSON.stringify(body);
        }
      }

      const response = await fetch(url, fetchOptions);

      // Auto-logout on 401
      if (response.status === 401) {
        await logout();
        throw new Error('Session expired. Please log in again.');
      }

      // Show toast for rate limiting (429)
      if (response.status === 429) {
        const data = await response.json();
        const retryAfter = data.retry_after;
        toast({
          title: 'Too many requests',
          description: retryAfter
            ? `Please wait ${retryAfter} seconds before trying again.`
            : 'Please wait a moment before trying again.',
          variant: 'error',
        });
        throw new Error(data.message || 'Rate limit exceeded');
      }

      // Handle non-JSON responses
      const contentType = response.headers.get('content-type');
      if (!contentType?.includes('application/json')) {
        if (!response.ok) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        return {} as T;
      }

      const data = await response.json();

      if (!response.ok) {
        // FastAPI wraps HTTPException details in a "detail" key
        const detail = data.detail || data;
        const message = detail.message || detail;

        // Handle external service auth errors (e.g., Gmail disconnected)
        if (detail.error_code?.endsWith('_reauth_required')) {
          const service = detail.service || 'external service';
          toast({
            title: `${service.charAt(0).toUpperCase() + service.slice(1)} disconnected`,
            description: `Please reconnect ${service} in your settings to continue.`,
            variant: 'error',
          });
          throw new Error(typeof message === 'string' ? message : `${service} authentication required`);
        }

        // Handle quota exceeded errors (show toast for visibility)
        const messageStr = typeof message === 'string' ? message : '';
        if (messageStr.toLowerCase().includes('quota') ||
            messageStr.toLowerCase().includes('limit reached')) {
          toast({
            title: 'Limit reached',
            description: messageStr,
            variant: 'error',
          });
          throw new Error(messageStr);
        }

        const errorMessage = typeof message === 'string' ? message : detail.error || `Request failed with status ${response.status}`;
        throw new Error(errorMessage);
      }

      return data as T;
    },
    [logout, toast]
  );

  return authenticatedFetch;
}
