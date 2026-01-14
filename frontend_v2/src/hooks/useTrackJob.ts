/**
 * Mutation hooks for job tracking operations.
 *
 * - trackJob: Add job to user's pipeline
 * - untrackJob: Remove job from pipeline
 * - updateStatus: Change job status (saved, applied, interviewing, offer, rejected, withdrawn)
 * - updateNotes: Update notes for a tracked job
 */

import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

type JobStatus = 'saved' | 'applied' | 'interviewing' | 'offer' | 'rejected' | 'withdrawn';

interface TrackJobParams {
  jobId: string;
  notes?: string;
}

interface UpdateStatusParams {
  jobId: string;
  status: JobStatus;
}

interface UpdateNotesParams {
  jobId: string;
  notes: string;
}

interface JobTrackingRecord {
  id: string;
  user_id: string;
  job_id: string;
  status: JobStatus;
  notes: string | null;
  applied_at: string | null;
  next_interview_at: string | null;
  offer_details: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface MutationState {
  isLoading: boolean;
  error: string | null;
}

// =============================================================================
// Hook
// =============================================================================

export function useTrackJob() {
  const [state, setState] = useState<MutationState>({
    isLoading: false,
    error: null,
  });

  const authenticatedFetch = useAuthenticatedFetch();

  /**
   * Track a job (add to user's pipeline with 'saved' status)
   */
  const trackJob = useCallback(
    async ({ jobId, notes }: TrackJobParams): Promise<JobTrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<JobTrackingRecord>>(
          API_ENDPOINTS.TRACKING_JOBS.TRACK,
          {
            method: 'POST',
            body: {
              job_id: jobId,
              notes,
            },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to track job';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to track job';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Untrack a job (remove from pipeline)
   */
  const untrackJob = useCallback(
    async (jobId: string): Promise<boolean> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.TRACKING_JOBS.UNTRACK(jobId),
          { method: 'DELETE' }
        );

        if (response.status === 'success') {
          setState({ isLoading: false, error: null });
          return true;
        } else {
          const errorMessage = response.message ?? 'Failed to untrack job';
          setState({ isLoading: false, error: errorMessage });
          return false;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to untrack job';
        setState({ isLoading: false, error: message });
        return false;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Update job status (saved/applied/interviewing/offer/rejected/withdrawn)
   */
  const updateStatus = useCallback(
    async ({ jobId, status }: UpdateStatusParams): Promise<JobTrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<JobTrackingRecord>>(
          API_ENDPOINTS.TRACKING_JOBS.UPDATE_STATUS(jobId),
          {
            method: 'PATCH',
            body: { status },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to update job status';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to update job status';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Update notes for a tracked job
   */
  const updateNotes = useCallback(
    async ({ jobId, notes }: UpdateNotesParams): Promise<JobTrackingRecord | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<JobTrackingRecord>>(
          API_ENDPOINTS.TRACKING_JOBS.UPDATE_NOTES(jobId),
          {
            method: 'PATCH',
            body: { notes },
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to update notes';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to update notes';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  return {
    trackJob,
    untrackJob,
    updateStatus,
    updateNotes,
    isLoading: state.isLoading,
    error: state.error,
  };
}
