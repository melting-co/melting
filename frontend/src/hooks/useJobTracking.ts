/**
 * Hooks for job tracking operations.
 *
 * Used by company/JobsTab for inline job management.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { JobActivity, Interview, InterviewType, InterviewOutcome } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface ScheduleInterviewParams {
  scheduled_at: string;
  interview_type: InterviewType;
  interviewer_name?: string;
  notes?: string;
}

interface CompleteInterviewParams {
  outcome: InterviewOutcome;
  notes?: string;
}

interface AddActivityParams {
  activity_type: string;
  title: string;
  notes?: string;
}

// =============================================================================
// useJobTimeline - Fetch job timeline/activities
// =============================================================================

export function useJobTimeline(jobId: string | undefined) {
  const [activities, setActivities] = useState<JobActivity[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTimeline = useCallback(async () => {
    if (!jobId) {
      setActivities([]);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<JobActivity[]>>(
        API_ENDPOINTS.TRACKING_JOBS.TIMELINE(jobId)
      );

      if (response.status === 'success' && response.data) {
        setActivities(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch timeline');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch timeline');
    } finally {
      setIsLoading(false);
    }
  }, [jobId, authenticatedFetch]);

  useEffect(() => {
    fetchTimeline();
  }, [fetchTimeline]);

  return { activities, isLoading, error, refetch: fetchTimeline };
}

// =============================================================================
// useJobInterviews - Mutation hooks for interviews
// =============================================================================

export function useJobInterviews(jobId: string, onSuccess?: () => void) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const scheduleInterview = useCallback(
    async (params: ScheduleInterviewParams): Promise<Interview | null> => {
      setIsLoading(true);
      setError(null);

      try {
        // Map frontend field names to backend API field names
        const backendPayload = {
          interview_date: params.scheduled_at,
          interview_type: params.interview_type,
          interviewer: params.interviewer_name,
          notes: params.notes,
        };

        const response = await authenticatedFetch<ApiResponse<Interview>>(
          API_ENDPOINTS.TRACKING_JOBS.SCHEDULE_INTERVIEW(jobId),
          {
            method: 'POST',
            body: backendPayload,
          }
        );

        if (response.status === 'success' && response.data) {
          onSuccess?.();
          return response.data;
        } else {
          setError(response.message ?? 'Failed to schedule interview');
          return null;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to schedule interview');
        return null;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

  const completeInterview = useCallback(
    async (params: CompleteInterviewParams): Promise<Interview | null> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<Interview>>(
          API_ENDPOINTS.TRACKING_JOBS.COMPLETE_INTERVIEW(jobId),
          {
            method: 'POST',
            body: params,
          }
        );

        if (response.status === 'success' && response.data) {
          onSuccess?.();
          return response.data;
        } else {
          setError(response.message ?? 'Failed to complete interview');
          return null;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to complete interview');
        return null;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

<<<<<<< HEAD
  return { scheduleInterview, completeInterview, isLoading, error };
=======
  const clearInterview = useCallback(
    async (): Promise<boolean> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.TRACKING_JOBS.CLEAR_INTERVIEW(jobId),
          { method: 'DELETE' }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        } else {
          setError(response.message ?? 'Failed to clear interview');
          return false;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to clear interview');
        return false;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

  return { scheduleInterview, completeInterview, clearInterview, isLoading, error };
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
}

// =============================================================================
// useJobActivity - Add custom activities
// =============================================================================

export function useJobActivity(jobId: string, onSuccess?: () => void) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const addActivity = useCallback(
    async (params: AddActivityParams): Promise<JobActivity | null> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<JobActivity>>(
          API_ENDPOINTS.TRACKING_JOBS.ADD_ACTIVITY(jobId),
          {
            method: 'POST',
            body: params,
          }
        );

        if (response.status === 'success' && response.data) {
          onSuccess?.();
          return response.data;
        } else {
          setError(response.message ?? 'Failed to add activity');
          return null;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to add activity');
        return null;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

  return { addActivity, isLoading, error };
}

// =============================================================================
// useJobNotes - Update job notes
// =============================================================================

export function useJobNotes(jobId: string, onSuccess?: () => void) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const updateNotes = useCallback(
    async (notes: string): Promise<boolean> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.TRACKING_JOBS.UPDATE_NOTES(jobId),
          {
            method: 'PATCH',
            body: { notes },
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        } else {
          setError(response.message ?? 'Failed to update notes');
          return false;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to update notes');
        return false;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

  return { updateNotes, isLoading, error };
}
