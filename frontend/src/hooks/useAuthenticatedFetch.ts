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

interface FetchOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
}

export function useAuthenticatedFetch() {
  const { logout } = useAuth();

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
        throw new Error(data.message || data.error || `Request failed with status ${response.status}`);
      }

      return data as T;
    },
    [logout]
  );

  return authenticatedFetch;
}
