/**
 * Hook for enriching a contact via Apollo (get email, phone, etc.)
 */

import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Contact } from '@/types';
import type { ApiResponse } from '@/types/api';

interface UseEnrichContactResult {
  enrichContact: (contactId: string) => Promise<Contact | null>;
  isEnriching: boolean;
  error: string | null;
}

export function useEnrichContact(): UseEnrichContactResult {
  const [isEnriching, setIsEnriching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const enrichContact = useCallback(
    async (contactId: string): Promise<Contact | null> => {
      setIsEnriching(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<Contact>>(
          API_ENDPOINTS.COMPANIES.ENRICH_CONTACT(contactId),
          { method: 'POST' }
        );

        if (response.status === 'success' && response.data) {
          setIsEnriching(false);
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to enrich contact';
          setError(errorMessage);
          setIsEnriching(false);
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to enrich contact';
        setError(message);
        setIsEnriching(false);
        return null;
      }
    },
    [authenticatedFetch]
  );

  return {
    enrichContact,
    isEnriching,
    error,
  };
}
