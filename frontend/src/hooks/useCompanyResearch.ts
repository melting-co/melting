import { useState, useEffect, useCallback, useRef } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { CompanyResearchReport, CompanyResearchResponse } from '@/types/company';

interface UseCompanyResearchReturn {
  report: CompanyResearchReport | null;
  generatedAt: string | null;
  isStale: boolean;
  isLoading: boolean;
  isGenerating: boolean;
  error: string | null;
  generateReport: () => Promise<void>;
  refetch: () => Promise<void>;
}

export function useCompanyResearch(companyId: string): UseCompanyResearchReturn {
  const [report, setReport] = useState<CompanyResearchReport | null>(null);
  const [generatedAt, setGeneratedAt] = useState<string | null>(null);
  const [isStale, setIsStale] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();
  const abortControllerRef = useRef<AbortController | null>(null);

  const fetchReport = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.RESEARCH(companyId));

      if (!response.ok) {
        if (response.status === 404) {
          // No report exists yet - this is not an error
          setReport(null);
          setGeneratedAt(null);
          setIsStale(false);
          return;
        }
        throw new Error('Failed to fetch research report');
      }

      const data = await response.json();

      if (data.status === 'success' && data.data) {
        const researchData = data.data as CompanyResearchResponse;
        // Check if report exists and has content (not an empty object)
        const reportData = researchData.report;
        const hasReport = reportData && Object.keys(reportData).length > 0;

        setReport(hasReport ? reportData : null);
        setGeneratedAt(hasReport ? researchData.generated_at : null);
        setIsStale(researchData.is_stale);
      } else if (data.status === 'success') {
        // No report exists yet
        setReport(null);
        setGeneratedAt(null);
        setIsStale(false);
      } else {
        throw new Error(data.message || 'Failed to fetch research report');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  const generateReport = useCallback(async () => {
    // Cancel any existing generation
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }

    const abortController = new AbortController();
    abortControllerRef.current = abortController;

    setIsGenerating(true);
    setError(null);

    try {
      // First, trigger the generation
      const response = await authenticatedFetch(
        API_ENDPOINTS.COMPANIES.GENERATE_RESEARCH(companyId),
        {
          method: 'POST',
          signal: abortController.signal,
        }
      );

      if (!response.ok) {
        throw new Error('Failed to start research generation');
      }

      const data = await response.json();

      // If we got a cached fresh report, use it immediately
      if (data.status === 'success' && data.data?.report) {
        const researchData = data.data as CompanyResearchResponse;
        setReport(researchData.report);
        setGeneratedAt(researchData.generated_at);
        setIsStale(researchData.is_stale);
        setIsGenerating(false);
        return;
      }

      // Otherwise, connect to SSE for real-time updates
      const sseResponse = await authenticatedFetch(
        API_ENDPOINTS.COMPANIES.RESEARCH_EVENTS(companyId),
        {
          headers: {
            Accept: 'text/event-stream',
          },
          signal: abortController.signal,
        }
      );

      if (!sseResponse.ok) {
        throw new Error('Failed to connect to research events');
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
                const parsedEvent = JSON.parse(eventData);

                if (eventType === 'research') {
                  if (parsedEvent.status === 'success' && parsedEvent.data) {
                    const researchData = parsedEvent.data as CompanyResearchResponse;
                    setReport(researchData.report);
                    setGeneratedAt(researchData.generated_at);
                    setIsStale(researchData.is_stale);
                    setIsGenerating(false);
                    reader.releaseLock();
                    return;
                  } else if (parsedEvent.status === 'failed') {
                    throw new Error(parsedEvent.error || 'Research generation failed');
                  }
                }
              } catch (parseError) {
                // Re-throw actual errors (not JSON parse errors)
                if (parseError instanceof Error && !parseError.message.startsWith('Unexpected')) {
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
    } catch (err) {
      if ((err as Error).name === 'AbortError') {
        return; // Cancelled, don't update state
      }

      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
      setIsGenerating(false);
    } finally {
      abortControllerRef.current = null;
    }
  }, [companyId, authenticatedFetch]);

  const refetch = useCallback(async () => {
    await fetchReport();
  }, [fetchReport]);

  // Fetch report on mount and when companyId changes
  useEffect(() => {
    fetchReport();
  }, [fetchReport]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, []);

  return {
    report,
    generatedAt,
    isStale,
    isLoading,
    isGenerating,
    error,
    generateReport,
    refetch,
  };
}
