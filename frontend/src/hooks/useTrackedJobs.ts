/**
 * Query hook for fetching user's tracked jobs.
 *
 * - useTrackedJobIds: Get set of tracked job IDs for a company
 * - useTrackedJobs: Get full tracked jobs list with filters
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { JobTrackingStatus } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export type ApplicationState = 'draft' | 'submitted' | 'failed' | null;

export interface ApplicationDraftField {
  selector: string;
  value?: string;
  label?: string;
  file_key?: string;
}

export interface ApplicationDraft {
  // Extension format
  fields?: ApplicationDraftField[];
  tab_id?: number;
  results?: Array<{ selector: string; success: boolean }>;
  // Legacy format
  fill_values?: Record<string, unknown>;
  form_structure?: Record<string, unknown>;
  created_at?: string;
  updated_at?: string;
}

export interface TrackedJobRecord {
  job_id: string;
  status: JobTrackingStatus;
  notes?: string | null;
  applied_at?: string | null;
  interview_date?: string | null;
  offer?: Record<string, unknown> | null;
  title?: string;
  company_name?: string;
  created_at?: string;
  updated_at?: string;
  // Application automation fields
  form_url?: string | null;
  application_state?: ApplicationState;
  application_draft?: ApplicationDraft | null;
  application_submitted_at?: string | null;
  application_error?: string | null;
}

interface UseTrackedJobIdsResult {
  trackedJobIds: Set<string>;
  /** Map of job_id -> tracking record for accessing notes, status, etc. */
  trackingData: Map<string, TrackedJobRecord>;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

// =============================================================================
// useTrackedJobIds Hook
// =============================================================================

/**
 * Fetch tracked job IDs and their tracking data for a company.
 * Returns both a Set of IDs (for quick lookup) and a Map of tracking records.
 */
export function useTrackedJobIds(companyId?: string): UseTrackedJobIdsResult {
  const [trackedJobIds, setTrackedJobIds] = useState<Set<string>>(new Set());
  const [trackingData, setTrackingData] = useState<Map<string, TrackedJobRecord>>(new Map());
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTrackedJobs = useCallback(async () => {
    if (!companyId) {
      setTrackedJobIds(new Set());
      setTrackingData(new Map());
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<TrackedJobRecord[] | { jobs: TrackedJobRecord[] }>>(
        `${API_ENDPOINTS.TRACKING_JOBS.LIST}?company_id=${companyId}`
      );

      if (response.status === 'success' && response.data) {
        const jobs: TrackedJobRecord[] = Array.isArray(response.data) ? response.data : response.data.jobs;
        const ids = new Set(jobs.map((job: TrackedJobRecord) => job.job_id));
        const dataMap = new Map(jobs.map((job: TrackedJobRecord) => [job.job_id, job]));
        setTrackedJobIds(ids);
        setTrackingData(dataMap);
      } else {
        setError(response.message ?? 'Failed to fetch tracked jobs');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch tracked jobs';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch]);

  useEffect(() => {
    fetchTrackedJobs();
  }, [fetchTrackedJobs]);

  return {
    trackedJobIds,
    trackingData,
    isLoading,
    error,
    refetch: fetchTrackedJobs,
  };
}
