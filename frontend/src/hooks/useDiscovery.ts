/**
 * Discovery hooks for triggering job and contact population.
 *
 * - useDiscoverJobs: Trigger job discovery via scraper, subscribe to SSE for results
 * - useSearchContacts: Search for contacts via Apollo
 */

import { useState, useCallback, useRef, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface DiscoveryResult {
  queued?: boolean;
  status?: string;
  job_id?: string;
  [key: string]: unknown;
}

interface ContactSearchResult {
  contacts_found?: number;
  contacts_created?: number;
  [key: string]: unknown;
}

interface MutationState {
  isLoading: boolean;
  error: string | null;
}

interface SSEJobScrapeEvent {
  status: 'success' | 'failed';
  job_count?: number;
  ats_type?: string;
  error?: string;
}

// =============================================================================
// useDiscoverJobs Hook
// =============================================================================

export function useDiscoverJobs(onComplete?: () => void) {
  const [state, setState] = useState<MutationState>({
    isLoading: false,
    error: null,
  });

  const eventSourceRef = useRef<EventSource | null>(null);
  const onCompleteRef = useRef(onComplete);

  // Keep onComplete ref up to date
  useEffect(() => {
    onCompleteRef.current = onComplete;
  }, [onComplete]);

  // Cleanup SSE on unmount
  useEffect(() => {
    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, []);

  const authenticatedFetch = useAuthenticatedFetch();

  /**
   * Subscribe to SSE for job scrape completion events.
   */
  const subscribeToSSE = useCallback((companyId: string) => {
    // Close any existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const eventSource = new EventSource(API_ENDPOINTS.COMPANIES.JOBS_EVENTS(companyId), {
      withCredentials: true,
    });
    eventSourceRef.current = eventSource;

    eventSource.addEventListener('job_scrape', (event) => {
      try {
        const data: SSEJobScrapeEvent = JSON.parse(event.data);

        if (data.status === 'success') {
          setState({ isLoading: false, error: null });
          // Call onComplete callback to refresh jobs list
          if (onCompleteRef.current) {
            onCompleteRef.current();
          }
        } else {
          setState({
            isLoading: false,
            error: data.error || 'Job discovery failed',
          });
        }

        // Close connection after receiving completion event
        eventSource.close();
        eventSourceRef.current = null;
      } catch {
        // Ignore parse errors
      }
    });

    eventSource.onerror = () => {
      // Don't set error state for SSE connection issues - the jobs may still complete
      eventSource.close();
      eventSourceRef.current = null;
    };
  }, []);

  /**
   * Trigger job discovery for a company.
   * Scrapes career page and populates jobs table.
   * Subscribes to SSE for real-time results.
   */
  const discoverJobs = useCallback(
    async (companyId: string): Promise<DiscoveryResult | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<DiscoveryResult>>(
          API_ENDPOINTS.COMPANIES.DISCOVER_JOBS(companyId),
          { method: 'POST' }
        );

        if (response.status === 'success') {
          // Check if already pending (duplicate request)
          if (response.data?.status === 'pending') {
            setState({ isLoading: false, error: null });
            return response.data;
          }

          // Subscribe to SSE for results
          subscribeToSSE(companyId);

          // Keep isLoading true until SSE completes
          return response.data ?? {};
        } else {
          const errorMessage = response.message ?? 'Failed to discover jobs';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to discover jobs';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch, subscribeToSSE]
  );

  return {
    discoverJobs,
    isDiscovering: state.isLoading,
    error: state.error,
  };
}

// =============================================================================
// useSearchContacts Hook
// =============================================================================

export function useSearchContacts() {
  const [state, setState] = useState<MutationState>({
    isLoading: false,
    error: null,
  });

  const authenticatedFetch = useAuthenticatedFetch();

  /**
   * Search for contacts at a company via Apollo.
   * Populates contacts table with discovered contacts.
   */
  const searchContacts = useCallback(
    async (companyId: string, titleKeywords?: string[]): Promise<ContactSearchResult | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<ContactSearchResult>>(
          API_ENDPOINTS.COMPANIES.SEARCH_CONTACTS(companyId),
          {
            method: 'POST',
            body: titleKeywords ? { title_keywords: titleKeywords } : {},
          }
        );

        if (response.status === 'success') {
          setState({ isLoading: false, error: null });
          return response.data ?? {};
        } else {
          const errorMessage = response.message ?? 'Failed to search contacts';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to search contacts';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  return {
    searchContacts,
    isSearching: state.isLoading,
    error: state.error,
  };
}
