/**
 * Hook for fetching recommended jobs across all tracked companies.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Job } from '@/types';

interface BackendRecommendedJob {
  id: string;
  company_id: string;
  title: string;
  location: string | null;
  department: string | null;
  seniority: string | null;
  employment_type: string | null;
  remote_policy: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  application_url: string;
  source: string | null;
  external_id: string | null;
  is_active: boolean | null;
  posted_at: string | null;
  discovered_at: string | null;
  enrichment: Record<string, unknown> | null;
  enrichment_status: string | null;
  enriched_at: string | null;
  created_at: string;
  updated_at: string;
  // Joined company fields
  company_name: string;
  company_domain: string | null;
  company_logo_url: string | null;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

function transformRecommendedJob(backend: BackendRecommendedJob): Job {
  return {
    id: backend.id,
    company_id: backend.company_id,
    title: backend.title,
    location: backend.location ?? undefined,
    department: backend.department ?? undefined,
    seniority: backend.seniority ?? undefined,
    employment_type: (backend.employment_type as Job['employment_type']) ?? undefined,
    remote_policy: (backend.remote_policy as Job['remote_policy']) ?? undefined,
    salary_min: backend.salary_min ?? undefined,
    salary_max: backend.salary_max ?? undefined,
    salary_currency: backend.salary_currency ?? 'USD',
    application_url: backend.application_url,
    source: backend.source ?? undefined,
    external_id: backend.external_id ?? undefined,
    is_active: backend.is_active ?? true,
    posted_at: backend.posted_at ?? undefined,
    discovered_at: backend.discovered_at ?? undefined,
    enrichment: backend.enrichment as Job['enrichment'],
    enrichment_status: (backend.enrichment_status as Job['enrichment_status']) ?? undefined,
    enriched_at: backend.enriched_at ?? undefined,
    created_at: backend.created_at,
    updated_at: backend.updated_at,
    company: {
      id: backend.company_id,
      name: backend.company_name,
      domain: backend.company_domain ?? '',
    },
  };
}

interface UseRecommendedJobsResult {
  jobs: Job[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useRecommendedJobs(enabled: boolean = true): UseRecommendedJobsResult {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchJobs = useCallback(async () => {
    if (!enabled) return;

    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<BackendRecommendedJob[]>>(
        API_ENDPOINTS.COMPANIES.RECOMMENDED_JOBS
      );

      if (response.status === 'success' && response.data) {
        setJobs(response.data.map(transformRecommendedJob));
      } else {
        setError(response.message ?? 'Failed to fetch recommended jobs');
        setJobs([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch recommended jobs';
      setError(message);
      setJobs([]);
    } finally {
      setIsLoading(false);
    }
  }, [enabled, authenticatedFetch]);

  useEffect(() => {
    if (enabled) {
      fetchJobs();
    }
  }, [fetchJobs, enabled]);

  return {
    jobs,
    isLoading,
    error,
    refetch: fetchJobs,
  };
}
