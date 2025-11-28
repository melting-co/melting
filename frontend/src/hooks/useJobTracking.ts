import { useState, useCallback, useEffect } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { JobStatus } from '@/components/shared/StatusBadge';

interface TrackedJobData {
  job_id: string;
  status: JobStatus;
  applied_at?: string;
  notes?: string;
  created_at: string;
  updated_at: string;
}

interface TrackingStatusMap {
  [jobId: string]: TrackedJobData;
}

interface UseJobTrackingReturn {
  trackingStatus: TrackingStatusMap;
  isLoading: boolean;
  trackJob: (jobId: string, status: JobStatus) => Promise<void>;
  untrackJob: (jobId: string) => Promise<void>;
  updateJobStatus: (jobId: string, status: JobStatus) => Promise<void>;
  getJobStatus: (jobId: string) => JobStatus | null;
  isTracked: (jobId: string) => boolean;
  refetch: () => Promise<void>;
}

export function useJobTracking(companyId?: string): UseJobTrackingReturn {
  const [trackingStatus, setTrackingStatus] = useState<TrackingStatusMap>({});
  const [isLoading, setIsLoading] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTrackedJobs = useCallback(async () => {
    setIsLoading(true);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.JOBS.TRACKED);
      if (response.ok) {
        const data = await response.json();
        if (data.status === 'success' && Array.isArray(data.data)) {
          const statusMap: TrackingStatusMap = {};
          for (const item of data.data) {
            // If companyId filter is provided, only include jobs from that company
            if (!companyId || item.company_id === companyId) {
              statusMap[item.job_id] = {
                job_id: item.job_id,
                status: item.status,
                applied_at: item.applied_at,
                notes: item.notes,
                created_at: item.created_at,
                updated_at: item.updated_at,
              };
            }
          }
          setTrackingStatus(statusMap);
        }
      }
    } catch (error) {
      console.error('Failed to fetch tracked jobs:', error);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, companyId]);

  useEffect(() => {
    fetchTrackedJobs();
  }, [fetchTrackedJobs]);

  const trackJob = useCallback(
    async (jobId: string, status: JobStatus) => {
      const response = await authenticatedFetch(API_ENDPOINTS.JOBS.TRACK(jobId), {
        method: 'POST',
        body: JSON.stringify({ status }),
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message || 'Failed to track job');
      }
      const data = await response.json();
      if (data.status === 'success') {
        setTrackingStatus((prev) => ({
          ...prev,
          [jobId]: {
            job_id: jobId,
            status,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          },
        }));
      }
    },
    [authenticatedFetch]
  );

  const untrackJob = useCallback(
    async (jobId: string) => {
      const response = await authenticatedFetch(API_ENDPOINTS.JOBS.TRACK(jobId), {
        method: 'DELETE',
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message || 'Failed to untrack job');
      }
      setTrackingStatus((prev) => {
        const next = { ...prev };
        delete next[jobId];
        return next;
      });
    },
    [authenticatedFetch]
  );

  const updateJobStatus = useCallback(
    async (jobId: string, status: JobStatus) => {
      const response = await authenticatedFetch(API_ENDPOINTS.JOBS.TRACK(jobId), {
        method: 'PUT',
        body: JSON.stringify({ status }),
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.message || 'Failed to update job status');
      }
      const data = await response.json();
      if (data.status === 'success') {
        setTrackingStatus((prev) => {
          const existing = prev[jobId];
          if (!existing) return prev;
          return {
            ...prev,
            [jobId]: {
              ...existing,
              status,
              updated_at: new Date().toISOString(),
            },
          };
        });
      }
    },
    [authenticatedFetch]
  );

  const getJobStatus = useCallback(
    (jobId: string): JobStatus | null => {
      return trackingStatus[jobId]?.status || null;
    },
    [trackingStatus]
  );

  const isTracked = useCallback(
    (jobId: string): boolean => {
      return jobId in trackingStatus;
    },
    [trackingStatus]
  );

  return {
    trackingStatus,
    isLoading,
    trackJob,
    untrackJob,
    updateJobStatus,
    getJobStatus,
    isTracked,
    refetch: fetchTrackedJobs,
  };
}
