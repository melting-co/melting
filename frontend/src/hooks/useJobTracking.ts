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
  company_id: string;
  job_id?: string;
  scheduled_at: string;
  interview_type: InterviewType;
  contact_id?: string;
  duration_minutes?: number;
  location?: string;
  round_number?: number;
  prep_notes?: string;
}

interface CompleteInterviewParams {
  interview_id: string;
  outcome: InterviewOutcome;
  outcome_notes?: string;
  notes?: string;
}

interface CancelInterviewParams {
  interview_id: string;
  reason?: string;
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
// useInterviews - Mutation hooks for the dedicated interview API
// =============================================================================

export function useInterviews(onSuccess?: () => void) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const scheduleInterview = useCallback(
    async (params: ScheduleInterviewParams): Promise<Interview | null> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<Interview>>(
          API_ENDPOINTS.INTERVIEWS.SCHEDULE,
          {
            method: 'POST',
            body: {
              company_id: params.company_id,
              job_id: params.job_id,
              scheduled_at: params.scheduled_at,
              interview_type: params.interview_type,
              contact_id: params.contact_id,
              duration_minutes: params.duration_minutes ?? 60,
              location: params.location,
              round_number: params.round_number ?? 1,
              prep_notes: params.prep_notes,
            },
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
    [authenticatedFetch, onSuccess]
  );

  const completeInterview = useCallback(
    async (params: CompleteInterviewParams): Promise<Interview | null> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<Interview>>(
          API_ENDPOINTS.INTERVIEWS.COMPLETE(params.interview_id),
          {
            method: 'POST',
            body: {
              outcome: params.outcome,
              outcome_notes: params.outcome_notes,
              notes: params.notes,
            },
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
    [authenticatedFetch, onSuccess]
  );

  const cancelInterview = useCallback(
    async (params: CancelInterviewParams): Promise<boolean> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.INTERVIEWS.CANCEL(params.interview_id),
          {
            method: 'POST',
            body: { reason: params.reason },
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        } else {
          setError(response.message ?? 'Failed to cancel interview');
          return false;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to cancel interview');
        return false;
      } finally {
        setIsLoading(false);
      }
    },
    [authenticatedFetch, onSuccess]
  );

  const cancelAllInterviews = useCallback(
    async (jobId: string): Promise<boolean> => {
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
    [authenticatedFetch, onSuccess]
  );

  return { scheduleInterview, completeInterview, cancelInterview, cancelAllInterviews, isLoading, error };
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
