import { useState, useCallback, useRef, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  HuntStatus,
  HuntStepEvent,
  JobMatch,
  ContactMatch,
  HuntResults,
} from '@/types/hunt';

const STORAGE_KEY = 'melting_hunt_results';

// Helper functions for localStorage persistence
function loadPersistedResults(companyId: string): HuntResults | null {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      const allResults = JSON.parse(stored) as Record<string, HuntResults>;
      return allResults[companyId] ?? null;
    }
  } catch (e) {
    console.warn('Failed to load persisted hunt results:', e);
  }
  return null;
}

function savePersistedResults(companyId: string, results: HuntResults): void {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    const allResults = stored ? JSON.parse(stored) : {};
    allResults[companyId] = results;
    localStorage.setItem(STORAGE_KEY, JSON.stringify(allResults));
  } catch (e) {
    console.warn('Failed to save hunt results:', e);
  }
}

interface UseHuntOptions {
  companyId?: string;
  persistResults?: boolean;
}

interface UseHuntReturn {
  // State
  status: HuntStatus;
  currentStep: HuntStepEvent | null;
  jobMatches: JobMatch[];
  contactMatches: ContactMatch[];
  error: string | null;
  lastHuntedAt: string | null;

  // Actions
  startHunt: (companyId: string) => Promise<void>;
  reset: () => void;
}

export function useHunt(options: UseHuntOptions = {}): UseHuntReturn {
  const { companyId: initialCompanyId, persistResults = true } = options;

  const [status, setStatus] = useState<HuntStatus>('idle');
  const [currentStep, setCurrentStep] = useState<HuntStepEvent | null>(null);
  const [jobMatches, setJobMatches] = useState<JobMatch[]>([]);
  const [contactMatches, setContactMatches] = useState<ContactMatch[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [lastHuntedAt, setLastHuntedAt] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();
  const eventSourceRef = useRef<EventSource | null>(null);
  const currentCompanyIdRef = useRef<string | null>(initialCompanyId ?? null);

  // Load persisted results on mount if companyId is provided
  useEffect(() => {
    if (initialCompanyId && persistResults) {
      const cached = loadPersistedResults(initialCompanyId);
      if (cached) {
        setJobMatches(cached.jobMatches);
        setContactMatches(cached.contactMatches);
        setLastHuntedAt(cached.completedAt ?? null);
        if (cached.jobMatches.length > 0 || cached.contactMatches.length > 0) {
          setStatus('complete');
        }
      }
    }
  }, [initialCompanyId, persistResults]);

  const reset = useCallback(() => {
    setStatus('idle');
    setCurrentStep(null);
    setJobMatches([]);
    setContactMatches([]);
    setError(null);

    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  const subscribeToHuntEvents = useCallback((companyId: string) => {
    // Close existing connection
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const eventSource = new EventSource(API_ENDPOINTS.HUNT.EVENTS(companyId));
    eventSourceRef.current = eventSource;

    eventSource.addEventListener('hunt_started', () => {
      setStatus('hunting');
    });

    eventSource.addEventListener('step', (event) => {
      try {
        const data = JSON.parse(event.data);
        setCurrentStep(data);
      } catch (e) {
        console.warn('Failed to parse step event:', e);
      }
    });

    eventSource.addEventListener('job_match', (event) => {
      try {
        const data = JSON.parse(event.data);
        setJobMatches((prev) => [...prev, data]);
      } catch (e) {
        console.warn('Failed to parse job_match event:', e);
      }
    });

    eventSource.addEventListener('contact_match', (event) => {
      try {
        const data = JSON.parse(event.data);
        setContactMatches((prev) => [...prev, data]);
      } catch (e) {
        console.warn('Failed to parse contact_match event:', e);
      }
    });

    eventSource.addEventListener('hunt_complete', () => {
      setStatus('complete');
      setCurrentStep(null);
      const completedAt = new Date().toISOString();
      setLastHuntedAt(completedAt);

      // Persist results
      if (persistResults && currentCompanyIdRef.current) {
        // We need to get the current matches from state, but since this is async
        // we'll use a setTimeout to ensure state is updated
        setTimeout(() => {
          setJobMatches(currentJobMatches => {
            setContactMatches(currentContactMatches => {
              if (currentCompanyIdRef.current) {
                savePersistedResults(currentCompanyIdRef.current, {
                  jobMatches: currentJobMatches,
                  contactMatches: currentContactMatches,
                  completedAt,
                });
              }
              return currentContactMatches;
            });
            return currentJobMatches;
          });
        }, 0);
      }

      eventSource.close();
      eventSourceRef.current = null;
    });

    eventSource.addEventListener('error', (event) => {
      try {
        // SSE error events may have data
        const messageEvent = event as MessageEvent;
        if (messageEvent.data) {
          const data = JSON.parse(messageEvent.data);
          setError(data.error || 'Hunt failed');
        } else {
          setError('Hunt failed');
        }
      } catch {
        setError('Hunt failed');
      }
      setStatus('error');
      eventSource.close();
      eventSourceRef.current = null;
    });

    eventSource.onerror = () => {
      // Connection error - close silently if already complete
      if (status !== 'complete') {
        eventSource.close();
        eventSourceRef.current = null;
      }
    };
  }, [status, persistResults]);

  const startHunt = useCallback(async (companyId: string) => {
    // Track current company ID for persistence
    currentCompanyIdRef.current = companyId;

    // Reset state for new hunt
    setStatus('hunting');
    setCurrentStep(null);
    setJobMatches([]);
    setContactMatches([]);
    setError(null);
    setLastHuntedAt(null);

    try {
      // Start the hunt
      const response = await authenticatedFetch(
        API_ENDPOINTS.HUNT.START(companyId),
        { method: 'POST' }
      );

      if (!response.ok) {
        throw new Error('Failed to start hunt');
      }

      const data = await response.json();

      if (data.status === 'started') {
        // Subscribe to SSE events
        subscribeToHuntEvents(companyId);
      } else {
        throw new Error(data.message || 'Failed to start hunt');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'An error occurred';
      setError(message);
      setStatus('error');
    }
  }, [authenticatedFetch, subscribeToHuntEvents]);

  return {
    status,
    currentStep,
    jobMatches,
    contactMatches,
    error,
    lastHuntedAt,
    startHunt,
    reset,
  };
}

