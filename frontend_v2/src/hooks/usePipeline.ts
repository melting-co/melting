/**
 * Hooks for the Pipeline page - fetching tracked jobs and stats.
 *
 * Provides:
 * - useColumnJobs() - Fetch jobs for a single column with pagination
 * - usePipelineStats() - Fetch pipeline summary stats (counts + next event)
 * - useTrackedJobs() - Fetch all tracked jobs (kept for backward compatibility)
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedJob, PipelineSummary, JobTrackingStatus } from '@/types';

/** Default page size for column pagination */
const DEFAULT_PAGE_SIZE = 20;

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

/** Backend response shape from GET /api/tracking/jobs */
interface BackendTrackedJob {
  user_id: string;
  job_id: string;
  status: JobTrackingStatus;
  applied_at: string | null;
  interview_date: string | null;
  notes: string | null;
  offer: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
  // Job fields (joined)
  title: string;
  location: string | null;
  department: string | null;
  seniority: string | null;
  remote_policy: string | null;
  salary_min: number | null;
  salary_max: number | null;
  application_url: string;
  company_id: string;
  // Company fields (joined)
  company_name: string;
  company_logo_url: string | null;
}

/** Backend response shape from GET /api/tracking/jobs/stats */
type BackendStatusCounts = Record<string, number>;

/** Backend response shape from GET /api/tracking/jobs/upcoming-interviews */
interface BackendUpcomingInterview {
  job_id: string;
  title: string;
  company_id: string;
  company_name: string;
  interview_date: string;
}

// =============================================================================
// useTrackedJobs - Fetch all tracked jobs for pipeline
// =============================================================================

interface UseTrackedJobsParams {
  companyId?: string;
  status?: JobTrackingStatus;
}

interface UseTrackedJobsResult {
  jobs: TrackedJob[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

/**
 * Transforms backend job data to frontend TrackedJob type.
 */
function transformJob(backend: BackendTrackedJob): TrackedJob {
  return {
    // Job ID fields
    id: backend.job_id,
    company_id: backend.company_id,

    // Job content
    title: backend.title,
    location: backend.location ?? undefined,
    department: backend.department ?? undefined,
    seniority: backend.seniority ?? undefined,
    remote_policy: backend.remote_policy as TrackedJob['remote_policy'],
    salary_min: backend.salary_min ?? undefined,
    salary_max: backend.salary_max ?? undefined,
    application_url: backend.application_url,

    // Timestamps
    created_at: backend.created_at,
    updated_at: backend.updated_at,

    // Company info
    company: {
      id: backend.company_id,
      name: backend.company_name,
      domain: '', // Not returned by this endpoint, empty is fine for pipeline display
    },

    // Tracking info
    tracking: {
      status: backend.status,
      applied_at: backend.applied_at,
      interview_date: backend.interview_date,
      notes: backend.notes,
      offer: backend.offer,
      created_at: backend.created_at,
    },

    // Next interview (populated from interview_date if status is interviewing)
    next_interview:
      backend.status === 'interviewing' && backend.interview_date
        ? {
            date: backend.interview_date,
            type: 'Interview', // Default type, could be enriched later
          }
        : undefined,
  };
}

// =============================================================================
// useColumnJobs - Fetch jobs for a single pipeline column with pagination
// =============================================================================

interface UseColumnJobsParams {
  status: JobTrackingStatus;
  pageSize?: number;
  /** Total count from stats (used to calculate "N more" without extra query) */
  totalCount?: number;
  /** Increment to trigger a refetch (useful after drag-and-drop) */
  refetchKey?: number;
}

interface UseColumnJobsResult {
  jobs: TrackedJob[];
  isLoading: boolean;
  isLoadingMore: boolean;
  error: string | null;
  hasMore: boolean;
  remainingCount: number;
  loadMore: () => Promise<void>;
  refetch: () => Promise<void>;
}

/**
 * Fetch jobs for a single column with "load more" pagination.
 *
 * Uses the stats totalCount to show accurate "N more" count.
 * Fetches pageSize items at a time with offset-based pagination.
 */
export function useColumnJobs(params: UseColumnJobsParams): UseColumnJobsResult {
  const { status, pageSize = DEFAULT_PAGE_SIZE, totalCount = 0, refetchKey = 0 } = params;

  const [jobs, setJobs] = useState<TrackedJob[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  // Track previous values to avoid unnecessary refetches
  const prevStatusRef = useRef(status);
  const prevRefetchKeyRef = useRef(refetchKey);
  const isFetchingRef = useRef(false);

  const fetchJobs = useCallback(
    async (offset: number = 0, append: boolean = false) => {
      // Prevent concurrent fetches
      if (isFetchingRef.current && !append) return;
      isFetchingRef.current = true;

      if (append) {
        setIsLoadingMore(true);
      } else {
        setIsLoading(true);
      }
      setError(null);

      try {
        const queryParams = new URLSearchParams({
          status,
          limit: String(pageSize),
          offset: String(offset),
        });

        const url = `${API_ENDPOINTS.TRACKING_JOBS.LIST}?${queryParams}`;
        const response = await authenticatedFetch<ApiResponse<BackendTrackedJob[]>>(url);

        if (response.status === 'success' && response.data) {
          const transformed = response.data.map(transformJob);
          if (append) {
            setJobs((prev) => [...prev, ...transformed]);
          } else {
            setJobs(transformed);
          }
        } else {
          setError(response.message ?? 'Failed to fetch jobs');
          if (!append) setJobs([]);
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to fetch jobs';
        setError(message);
        if (!append) setJobs([]);
      } finally {
        setIsLoading(false);
        setIsLoadingMore(false);
        isFetchingRef.current = false;
      }
    },
    [authenticatedFetch, status, pageSize]
  );

  // Initial fetch on mount
  useEffect(() => {
    fetchJobs(0, false);
    // Only run once on mount - deps intentionally empty
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Refetch when status or refetchKey actually changes (not on mount)
  useEffect(() => {
    const statusChanged = prevStatusRef.current !== status;
    const refetchKeyChanged = prevRefetchKeyRef.current !== refetchKey;

    if (statusChanged || refetchKeyChanged) {
      prevStatusRef.current = status;
      prevRefetchKeyRef.current = refetchKey;
      fetchJobs(0, false);
    }
  }, [status, refetchKey, fetchJobs]);

  const loadMore = useCallback(async () => {
    if (isLoadingMore || jobs.length >= totalCount) return;
    await fetchJobs(jobs.length, true);
  }, [fetchJobs, jobs.length, totalCount, isLoadingMore]);

  const refetch = useCallback(async () => {
    await fetchJobs(0, false);
  }, [fetchJobs]);

  const hasMore = totalCount > jobs.length;
  const remainingCount = Math.max(0, totalCount - jobs.length);

  return {
    jobs,
    isLoading,
    isLoadingMore,
    error,
    hasMore,
    remainingCount,
    loadMore,
    refetch,
  };
}

// =============================================================================
// useTrackedJobs - Fetch all tracked jobs (legacy, kept for compatibility)
// =============================================================================

export function useTrackedJobs(
  params: UseTrackedJobsParams = {}
): UseTrackedJobsResult {
  const { companyId, status } = params;

  const [jobs, setJobs] = useState<TrackedJob[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchJobs = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      // Build query params
      const queryParams = new URLSearchParams();
      if (companyId) queryParams.set('company_id', companyId);
      if (status) queryParams.set('status', status);

      const url = queryParams.toString()
        ? `${API_ENDPOINTS.TRACKING_JOBS.LIST}?${queryParams}`
        : API_ENDPOINTS.TRACKING_JOBS.LIST;

      const response = await authenticatedFetch<ApiResponse<BackendTrackedJob[]>>(url);

      if (response.status === 'success' && response.data) {
        const transformed = response.data.map(transformJob);
        setJobs(transformed);
      } else {
        setError(response.message ?? 'Failed to fetch jobs');
        setJobs([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch jobs';
      setError(message);
      setJobs([]);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, companyId, status]);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  return {
    jobs,
    isLoading,
    error,
    refetch: fetchJobs,
  };
}

// =============================================================================
// usePipelineStats - Fetch pipeline status counts
// =============================================================================

interface UsePipelineStatsResult {
  stats: PipelineSummary | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function usePipelineStats(): UsePipelineStatsResult {
  const [stats, setStats] = useState<PipelineSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchStats = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      // Fetch both stats and upcoming interviews in parallel
      const [statsResponse, interviewsResponse] = await Promise.all([
        authenticatedFetch<ApiResponse<BackendStatusCounts>>(
          API_ENDPOINTS.TRACKING_JOBS.STATS
        ),
        authenticatedFetch<ApiResponse<BackendUpcomingInterview[]>>(
          API_ENDPOINTS.TRACKING_JOBS.UPCOMING_INTERVIEWS
        ),
      ]);

      if (statsResponse.status === 'success' && statsResponse.data) {
        const counts = statsResponse.data;

        // Find next interview for next_event
        let nextEvent: PipelineSummary['next_event'];
        const upcomingInterviews = interviewsResponse.data ?? [];
        if (
          interviewsResponse.status === 'success' &&
          upcomingInterviews.length > 0
        ) {
          const nextInterview = upcomingInterviews[0]!;
          nextEvent = {
            type: 'interview',
            date: nextInterview.interview_date,
            company_name: nextInterview.company_name,
            description: nextInterview.title,
          };
        }

        setStats({
          saved: counts['saved'] ?? 0,
          applied: counts['applied'] ?? 0,
          interviewing: counts['interviewing'] ?? 0,
          offer: counts['offer'] ?? 0,
          rejected: counts['rejected'] ?? 0,
          next_event: nextEvent,
        });
      } else {
        setError(statsResponse.message ?? 'Failed to fetch pipeline stats');
        setStats(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch pipeline stats';
      setError(message);
      setStats(null);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  return {
    stats,
    isLoading,
    error,
    refetch: fetchStats,
  };
}
