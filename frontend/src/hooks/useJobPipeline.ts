import { useState, useCallback, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedJob, JobActivity, JobStatus, JobPriority } from '@/types/pursuit';

interface UseJobPipelineReturn {
  jobs: TrackedJob[];
  isLoading: boolean;
  error: string | null;
  updateJobStatus: (jobId: string, status: JobStatus) => Promise<void>;
  updateJobPriority: (jobId: string, priority: JobPriority) => Promise<void>;
  addJobs: (jobIds: string[], source?: string) => Promise<void>;
  removeJob: (jobId: string) => Promise<void>;
  addActivity: (
    jobId: string,
    activityType: string,
    details?: Record<string, unknown>
  ) => Promise<void>;
  getTimeline: (jobId: string) => Promise<JobActivity[]>;
  refetch: () => Promise<void>;
}

export function useJobPipeline(companyId: string): UseJobPipelineReturn {
  const [jobs, setJobs] = useState<TrackedJob[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchJobs = useCallback(async () => {
    if (!companyId) return;

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.PIPELINE.GET_JOBS(companyId));
      if (response.ok) {
        const data = await response.json();
        if (data.status === 'success' && data.jobs) {
          // Map API response to TrackedJob interface
          const mappedJobs = data.jobs.map((job: Record<string, unknown>) => ({
            ...job,
            job_id: job.id, // API returns id, component expects job_id
            status: job.tracking_status, // API returns tracking_status, component expects status
          }));
          setJobs(mappedJobs);
        }
      } else {
        throw new Error('Failed to fetch jobs');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch jobs';
      setError(message);
      console.error('Failed to fetch jobs:', err);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, companyId]);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  const updateJobStatus = useCallback(
    async (jobId: string, status: JobStatus) => {
      const response = await authenticatedFetch(
        `${API_ENDPOINTS.PIPELINE.UPDATE_JOB(companyId, jobId)}?status=${status}`,
        { method: 'PATCH' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to update job status');
      }

      // Optimistically update local state
      setJobs((prev) =>
        prev.map((job) => (job.job_id === jobId ? { ...job, status } : job))
      );
    },
    [authenticatedFetch, companyId]
  );

  const updateJobPriority = useCallback(
    async (jobId: string, priority: JobPriority) => {
      const response = await authenticatedFetch(
        `${API_ENDPOINTS.PIPELINE.UPDATE_JOB(companyId, jobId)}?priority=${priority}`,
        { method: 'PATCH' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to update job priority');
      }

      setJobs((prev) =>
        prev.map((job) => (job.job_id === jobId ? { ...job, priority } : job))
      );
    },
    [authenticatedFetch, companyId]
  );

  const addJobs = useCallback(
    async (jobIds: string[], source = 'manual') => {
      const response = await authenticatedFetch(API_ENDPOINTS.PIPELINE.ADD_JOBS(companyId), {
        method: 'POST',
        body: JSON.stringify({ job_ids: jobIds, source }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to add jobs to pipeline');
      }

      // Refetch to get the full job data
      await fetchJobs();
    },
    [authenticatedFetch, companyId, fetchJobs]
  );

  const removeJob = useCallback(
    async (jobId: string) => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.PIPELINE.REMOVE_JOB(companyId, jobId),
        { method: 'DELETE' }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to remove job');
      }

      setJobs((prev) => prev.filter((job) => job.job_id !== jobId));
    },
    [authenticatedFetch, companyId]
  );

  const addActivity = useCallback(
    async (jobId: string, activityType: string, details?: Record<string, unknown>) => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.PIPELINE.ADD_ACTIVITY(companyId, jobId),
        {
          method: 'POST',
          body: JSON.stringify({ activity_type: activityType, details }),
        }
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to add activity');
      }
    },
    [authenticatedFetch, companyId]
  );

  const getTimeline = useCallback(
    async (jobId: string): Promise<JobActivity[]> => {
      const response = await authenticatedFetch(
        API_ENDPOINTS.PIPELINE.GET_TIMELINE(companyId, jobId)
      );

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to fetch timeline');
      }

      const data = await response.json();
      return data.activities || [];
    },
    [authenticatedFetch, companyId]
  );

  return {
    jobs,
    isLoading,
    error,
    updateJobStatus,
    updateJobPriority,
    addJobs,
    removeJob,
    addActivity,
    getTimeline,
    refetch: fetchJobs,
  };
}
