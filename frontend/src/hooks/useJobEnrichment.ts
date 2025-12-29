import { useState, useCallback, useRef } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Job } from '@/types/company';

interface EnrichmentState {
  [jobId: string]: {
    isEnriching: boolean;
    error?: string;
  };
}

interface UseJobEnrichmentReturn {
  enrichmentState: EnrichmentState;
  enrichJob: (jobId: string, onJobUpdated: (job: Job) => void) => Promise<void>;
  isEnriching: (jobId: string) => boolean;
  getError: (jobId: string) => string | undefined;
}

export function useJobEnrichment(): UseJobEnrichmentReturn {
  const [enrichmentState, setEnrichmentState] = useState<EnrichmentState>({});
  const authenticatedFetch = useAuthenticatedFetch();
  const abortControllersRef = useRef<Map<string, AbortController>>(new Map());

  const enrichJob = useCallback(
    async (jobId: string, onJobUpdated: (job: Job) => void) => {
      // Cancel any existing enrichment for this job
      const existingController = abortControllersRef.current.get(jobId);
      if (existingController) {
        existingController.abort();
      }

      const abortController = new AbortController();
      abortControllersRef.current.set(jobId, abortController);

      // Set loading state
      setEnrichmentState((prev) => ({
        ...prev,
        [jobId]: { isEnriching: true, error: undefined },
      }));

      try {
        // First, trigger the enrichment
        const enrichResponse = await authenticatedFetch(
          API_ENDPOINTS.JOBS.ENRICH(jobId),
          {
            method: 'POST',
            signal: abortController.signal,
          }
        );

        if (!enrichResponse.ok) {
          const errorData = await enrichResponse.json();
          throw new Error(errorData.message || 'Failed to start enrichment');
        }

        const enrichData = await enrichResponse.json();

        // If already enriched, update immediately
        if (enrichData.data?.job?.enrichment_status === 'completed') {
          onJobUpdated(enrichData.data.job);
          setEnrichmentState((prev) => ({
            ...prev,
            [jobId]: { isEnriching: false },
          }));
          return;
        }

        // Otherwise, connect to SSE for real-time updates
        const sseResponse = await authenticatedFetch(
          API_ENDPOINTS.JOBS.ENRICH_EVENTS(jobId),
          {
            headers: {
              Accept: 'text/event-stream',
            },
            signal: abortController.signal,
          }
        );

        if (!sseResponse.ok) {
          throw new Error('Failed to connect to enrichment events');
        }

        const reader = sseResponse.body?.getReader();
        if (!reader) {
          throw new Error('Response body is not readable');
        }

        const decoder = new TextDecoder();
        let buffer = '';
        let eventType = '';
        let eventData = '';

        while (true) {
          const { done, value } = await reader.read();

          if (done) {
            break;
          }

          const chunk = decoder.decode(value, { stream: true });
          buffer += chunk;
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            if (line.trim() === '') {
              // End of message
              if (eventType && eventData) {
                try {
                  const data = JSON.parse(eventData);

                  if (eventType === 'job_enrich') {
                    if (data.status === 'success' && data.job) {
                      onJobUpdated(data.job);
                      setEnrichmentState((prev) => ({
                        ...prev,
                        [jobId]: { isEnriching: false },
                      }));
                      reader.releaseLock();
                      return;
                    } else if (data.status === 'failed') {
                      throw new Error(data.error || 'Enrichment failed');
                    }
                  }
                } catch (parseError) {
                  // Skip malformed JSON, but re-throw actual errors
                  if (parseError instanceof Error && parseError.message !== 'Unexpected token') {
                    throw parseError;
                  }
                }
              }
              eventType = '';
              eventData = '';
            } else if (line.startsWith('event:')) {
              eventType = line.substring(6).trim();
            } else if (line.startsWith('data:')) {
              eventData = line.substring(5).trim();
            }
          }
        }
      } catch (error) {
        if ((error as Error).name === 'AbortError') {
          return; // Cancelled, don't update state
        }

        const message = error instanceof Error ? error.message : 'Enrichment failed';
        setEnrichmentState((prev) => ({
          ...prev,
          [jobId]: { isEnriching: false, error: message },
        }));
      } finally {
        abortControllersRef.current.delete(jobId);
      }
    },
    [authenticatedFetch]
  );

  const isEnriching = useCallback(
    (jobId: string): boolean => {
      return enrichmentState[jobId]?.isEnriching ?? false;
    },
    [enrichmentState]
  );

  const getError = useCallback(
    (jobId: string): string | undefined => {
      return enrichmentState[jobId]?.error;
    },
    [enrichmentState]
  );

  return {
    enrichmentState,
    enrichJob,
    isEnriching,
    getError,
  };
}
