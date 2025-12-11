import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedCompany, CompanyStatus } from '@/types/company';

export function useTrackedCompanies() {
  const authenticatedFetch = useAuthenticatedFetch();
  const [trackedCompanies, setTrackedCompanies] = useState<TrackedCompany[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchTrackedCompanies = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.TRACKED);
      const data = await response.json();

      if (data.status === 'success' && Array.isArray(data.data)) {
        setTrackedCompanies(data.data);
      } else {
        setTrackedCompanies([]);
      }
    } catch (err) {
      setError('Failed to fetch tracked companies');
      setTrackedCompanies([]);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  // Fetch on mount
  useEffect(() => {
    fetchTrackedCompanies();
  }, [fetchTrackedCompanies]);

  const trackCompany = useCallback(
    async (companyId: string, status: CompanyStatus = 'researching') => {
      try {
        const response = await authenticatedFetch(
          API_ENDPOINTS.COMPANIES.TRACK(companyId),
          {
            method: 'POST',
            body: JSON.stringify({ status }),
          }
        );

        const data = await response.json();

        if (data.status === 'success') {
          // Refetch to get updated list
          await fetchTrackedCompanies();
          return true;
        }
        return false;
      } catch (err) {
        setError('Failed to track company');
        return false;
      }
    },
    [authenticatedFetch, fetchTrackedCompanies]
  );

  const untrackCompany = useCallback(
    async (companyId: string) => {
      try {
        const response = await authenticatedFetch(
          API_ENDPOINTS.COMPANIES.TRACK(companyId),
          {
            method: 'DELETE',
          }
        );

        const data = await response.json();

        if (data.status === 'success') {
          // Optimistically remove from local state
          setTrackedCompanies((prev) =>
            prev.filter((c) => c.id !== companyId)
          );
          return true;
        }
        return false;
      } catch (err) {
        setError('Failed to untrack company');
        return false;
      }
    },
    [authenticatedFetch]
  );

  const isTracked = useCallback(
    (companyId: string) => {
      return trackedCompanies.some((c) => c.id === companyId);
    },
    [trackedCompanies]
  );

  return {
    trackedCompanies,
    isLoading,
    error,
    refetch: fetchTrackedCompanies,
    trackCompany,
    untrackCompany,
    isTracked,
  };
}
