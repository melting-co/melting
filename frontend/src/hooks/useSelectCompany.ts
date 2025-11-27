import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Company } from '@/types/company';

export function useSelectCompany() {
  const authenticatedFetch = useAuthenticatedFetch();
  const [selectedCompany, setSelectedCompany] = useState<Company | null>(null);
  const [isSelecting, setIsSelecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /**
   * Select an Apollo company result - enriches and saves to DB
   */
  const selectApolloCompany = useCallback(
    async (apolloId: string, domain: string): Promise<Company | null> => {
      setIsSelecting(true);
      setError(null);

      try {
        const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.APOLLO_SELECT, {
          method: 'POST',
          body: JSON.stringify({ apollo_id: apolloId, domain }),
        });

        const data = await response.json();

        if (data.status === 'success' && data.data) {
          const company = data.data as Company;
          setSelectedCompany(company);
          return company;
        } else {
          setError(data.message || 'Failed to select company');
          return null;
        }
      } catch (err) {
        setError('Failed to select company');
        return null;
      } finally {
        setIsSelecting(false);
      }
    },
    [authenticatedFetch]
  );

  /**
   * Select a local company (already in DB)
   */
  const selectLocalCompany = useCallback((company: Company) => {
    setSelectedCompany(company);
  }, []);

  /**
   * Clear the selected company
   */
  const clearSelection = useCallback(() => {
    setSelectedCompany(null);
    setError(null);
  }, []);

  return {
    selectedCompany,
    isSelecting,
    error,
    selectApolloCompany,
    selectLocalCompany,
    clearSelection,
  };
}
