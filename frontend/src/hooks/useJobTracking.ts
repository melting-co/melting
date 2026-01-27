/**
 * Hook for job tracking operations on the Job Page.
 *
 * Provides:
 * - Fetching full job tracking data (job + tracking + interviews + activities)
 * - Fetching basic job details for untracked jobs (fallback)
 * - Interview scheduling and completion
 * - Offer recording, acceptance, and decline
 * - Timeline/activity management
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  FullTrackedJob,
  Job,
  JobActivity,
  Interview,
  InterviewType,
  InterviewOutcome,
  JobOffer,
  JobTrackingStatus,
} from '@/types';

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

interface RecordOfferParams {
  salary?: number;
  equity?: string;
  bonus?: number;
  deadline?: string;
}

interface AcceptOfferParams {
  start_date?: string;
}

interface DeclineOfferParams {
  reason?: string;
}

interface AddActivityParams {
  activity_type: string;
  title: string;
  notes?: string;
}

// =============================================================================
// useJobTrackingData - Fetch full job tracking data (with fallback for untracked)
// =============================================================================

/**
 * Fetches job data, supporting both tracked and untracked jobs.
 *
 * - First tries to fetch from tracking endpoint (full tracking data)
 * - If job is not tracked, falls back to basic job endpoint
 * - Returns `isTracked` flag to indicate which mode
 */
export function useJobTrackingData(jobId: string | undefined) {
  const [job, setJob] = useState<FullTrackedJob | Job | null>(null);
  const [isTracked, setIsTracked] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchJob = useCallback(async () => {
    if (!jobId) {
      setJob(null);
      setIsTracked(false);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      // First try to fetch tracked job data
      const trackingResponse = await authenticatedFetch<ApiResponse<FullTrackedJob>>(
        API_ENDPOINTS.TRACKING_JOBS.GET(jobId)
      );

      if (trackingResponse.status === 'success' && trackingResponse.data) {
        setJob(trackingResponse.data);
        setIsTracked(true);
        setIsLoading(false);
        return;
      }

      // If tracking endpoint failed, try basic job endpoint (for untracked jobs)
      const jobResponse = await authenticatedFetch<ApiResponse<Job>>(
        API_ENDPOINTS.COMPANIES.GET_JOB(jobId)
      );

      if (jobResponse.status === 'success' && jobResponse.data) {
        setJob(jobResponse.data);
        setIsTracked(false);
      } else {
        setError(jobResponse.message ?? 'Failed to fetch job');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch job');
    } finally {
      setIsLoading(false);
    }
  }, [jobId, authenticatedFetch]);

  useEffect(() => {
    fetchJob();
  }, [fetchJob]);

  return { job, isTracked, isLoading, error, refetch: fetchJob, setJob };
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
        const response = await authenticatedFetch<ApiResponse<Interview>>(
          API_ENDPOINTS.TRACKING_JOBS.SCHEDULE_INTERVIEW(jobId),
          {
            method: 'POST',
            body: params,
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

  return { scheduleInterview, completeInterview, isLoading, error };
}

// =============================================================================
// useJobOffer - Mutation hooks for offers
// =============================================================================

export function useJobOffer(jobId: string, onSuccess?: () => void) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const recordOffer = useCallback(
    async (params: RecordOfferParams): Promise<JobOffer | null> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<JobOffer>>(
          API_ENDPOINTS.TRACKING_JOBS.RECORD_OFFER(jobId),
          {
            method: 'POST',
            body: params,
          }
        );

        if (response.status === 'success' && response.data) {
          onSuccess?.();
          return response.data;
        } else {
          setError(response.message ?? 'Failed to record offer');
          return null;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to record offer');
        return null;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

  const acceptOffer = useCallback(
    async (params?: AcceptOfferParams): Promise<boolean> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.TRACKING_JOBS.ACCEPT_OFFER(jobId),
          {
            method: 'POST',
            body: params ?? {},
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        } else {
          setError(response.message ?? 'Failed to accept offer');
          return false;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to accept offer');
        return false;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

  const declineOffer = useCallback(
    async (params?: DeclineOfferParams): Promise<boolean> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.TRACKING_JOBS.DECLINE_OFFER(jobId),
          {
            method: 'POST',
            body: params ?? {},
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        } else {
          setError(response.message ?? 'Failed to decline offer');
          return false;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to decline offer');
        return false;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

  return { recordOffer, acceptOffer, declineOffer, isLoading, error };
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
// useJobStatus - Update job status
// =============================================================================

export function useJobStatus(jobId: string, onSuccess?: () => void) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const updateStatus = useCallback(
    async (status: JobTrackingStatus): Promise<boolean> => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.TRACKING_JOBS.UPDATE_STATUS(jobId),
          {
            method: 'PATCH',
            body: { status },
          }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        } else {
          setError(response.message ?? 'Failed to update status');
          return false;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to update status');
        return false;
      } finally {
        setIsLoading(false);
      }
    },
    [jobId, authenticatedFetch, onSuccess]
  );

  return { updateStatus, isLoading, error };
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
