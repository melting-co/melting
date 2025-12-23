import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedCompany } from '@/types/company';
import type { Job } from '@/components/company/JobsList';
import type { Contact } from '@/components/company/ContactsList';

interface UseCompanyDetailsReturn {
  company: TrackedCompany | null;
  jobs: Job[];
  contacts: Contact[];
  messagesCount: number;
  isLoading: boolean;
  isLoadingJobs: boolean;
  isLoadingContacts: boolean;
  isLoadingMessages: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useCompanyDetails(companyId: string): UseCompanyDetailsReturn {
  const [company, setCompany] = useState<TrackedCompany | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [messagesCount, setMessagesCount] = useState<number>(0);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingJobs] = useState(false);
  const [isLoadingContacts] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchCompany = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.GET(companyId));

      if (!response.ok) {
        throw new Error('Failed to fetch company details');
      }

      const data = await response.json();

      if (data.status === 'success' && data.data) {
        // Normalize the company data
        const companyData: TrackedCompany = {
          ...data.data,
          source: 'local' as const,
        };
        setCompany(companyData);

        // Extract jobs and contacts if present in the response
        if (data.data.jobs) {
          setJobs(data.data.jobs);
        }
        if (data.data.contacts) {
          setContacts(data.data.contacts);
        }

        // Extract messages count (not full messages array)
        if (typeof data.data.messages_count === 'number') {
          setMessagesCount(data.data.messages_count);
        }
      } else {
        throw new Error(data.message || 'Failed to fetch company');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  const refetch = useCallback(async () => {
    await fetchCompany();
  }, [fetchCompany]);

  // Fetch company on mount and when companyId changes
  useEffect(() => {
    fetchCompany();
  }, [fetchCompany]);

  // TODO: Add SSE subscription for real-time updates when scrape completes

  return {
    company,
    jobs,
    contacts,
    messagesCount,
    isLoading,
    isLoadingJobs,
    isLoadingContacts,
    isLoadingMessages: isLoading,
    error,
    refetch,
  };
}
