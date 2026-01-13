/**
 * Hook for job enrichment with SSE subscription.
 *
 * Triggers job enrichment via scraper microservice and subscribes
 * to SSE for real-time results.
 */

import { useState, useCallback, useRef, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Job } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface EnrichmentResult {
  status: string;
  job_id?: string;
}

interface SSEEnrichEvent {
  status: 'success' | 'failed';
  job?: Job;
  error?: string;
}

interface MutationState {
  isEnriching: boolean;
  error: string | null;
}

// =============================================================================
// Hook
// =============================================================================

export function useEnrichJob(onComplete?: (job: Job) => void) {
  const [state, setState] = useState<MutationState>({
    isEnriching: false,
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
   * Subscribe to SSE for job enrichment completion events.
   */
  const subscribeToSSE = useCallback((jobId: string) => {
    // Close any existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const eventSource = new EventSource(API_ENDPOINTS.COMPANIES.ENRICH_JOB_EVENTS(jobId), {
      withCredentials: true,
    });
    eventSourceRef.current = eventSource;

    eventSource.addEventListener('job_enrich', (event) => {
      try {
        const data: SSEEnrichEvent = JSON.parse(event.data);

        if (data.status === 'success' && data.job) {
          setState({ isEnriching: false, error: null });
          // Call onComplete callback with enriched job
          if (onCompleteRef.current) {
            onCompleteRef.current(data.job);
          }
        } else {
          setState({
            isEnriching: false,
            error: data.error || 'Job enrichment failed',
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
      // Don't set error state for SSE connection issues - enrichment may still complete
      eventSource.close();
      eventSourceRef.current = null;
    };
  }, []);

  /**
   * Trigger job enrichment.
   * Scrapes the job posting page and extracts detailed information.
   * Subscribes to SSE for real-time results.
   */
  const enrichJob = useCallback(
    async (jobId: string): Promise<EnrichmentResult | null> => {
      setState({ isEnriching: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<EnrichmentResult>>(
          API_ENDPOINTS.COMPANIES.ENRICH_JOB(jobId),
          { method: 'POST' }
        );

        if (response.status === 'success') {
          // Subscribe to SSE for results
          subscribeToSSE(jobId);

          // Keep isEnriching true until SSE completes
          return response.data ?? { status: 'queued' };
        } else {
          const errorMessage = response.message ?? 'Failed to enrich job';
          setState({ isEnriching: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to enrich job';
        setState({ isEnriching: false, error: message });
        return null;
      }
    },
    [authenticatedFetch, subscribeToSSE]
  );

  return {
    enrichJob,
    isEnriching: state.isEnriching,
    error: state.error,
  };
}
