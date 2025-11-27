import { useCallback } from 'react';
import { useAuth } from '@/contexts/AuthContext';

interface FetchOptions extends RequestInit {
  skipAuthCheck?: boolean;
}

export function useAuthenticatedFetch() {
  const { logout } = useAuth();

  return useCallback(
    async (url: string, options: FetchOptions = {}) => {
      const { skipAuthCheck = false, ...fetchOptions } = options;

      // Don't set Content-Type for FormData - browser sets it with boundary
      const isFormData = fetchOptions.body instanceof FormData;
      const headers: HeadersInit = isFormData
        ? { ...fetchOptions.headers }
        : { 'Content-Type': 'application/json', ...fetchOptions.headers };

      const response = await fetch(url, {
        ...fetchOptions,
        credentials: 'include',
        headers,
      });

      // Auto-logout on 401 responses (unless skipped)
      if (response.status === 401 && !skipAuthCheck) {
        logout();
        throw new Error('Session expired');
      }

      return response;
    },
    [logout]
  );
}
