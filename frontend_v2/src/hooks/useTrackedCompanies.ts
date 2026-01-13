/**
 * Hook for fetching user's tracked companies from the API.
 *
 * Uses the /with-stats endpoint for efficient batch loading of activity data.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { TrackedCompany, CompanyTrackingStatus, CompanyPriority } from '@/types';

/** Backend response shape from GET /api/tracking/companies/with-stats */
interface BackendTrackedCompanyWithStats {
  user_id: string;
  company_id: string;
  interest_level: 'interested' | 'priority' | 'paused' | 'not_interested';
  notes: string | null;
  tracked_at: string;
  updated_at: string;
  // Company fields (joined)
  name: string;
  domain: string;
  website: string | null;
  industry: string | null;
  company_size: string | null;
  location: string | null;
  logo_url: string | null;
  description: string | null;
  // Stats fields (from with-stats endpoint)
  jobs_count: number;
  jobs_active: number;
  contacts_count: number;
  contacts_enrolled: number;
  drafts_pending: number;
  activity_score: number;
}

interface ApiResponse {
  status: 'success' | 'failed';
  data?: BackendTrackedCompanyWithStats[];
  message?: string;
}

interface UseTrackedCompaniesResult {
  companies: TrackedCompany[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

/**
 * Maps backend interest_level to frontend tracking status and priority.
 *
 * Backend uses single field: interested, priority, paused, not_interested
 * Frontend uses status + priority combination
 */
function mapInterestLevel(
  interestLevel: BackendTrackedCompanyWithStats['interest_level']
): { status: CompanyTrackingStatus; priority: CompanyPriority } {
  switch (interestLevel) {
    case 'priority':
      return { status: 'pursuing', priority: 'high' };
    case 'interested':
      return { status: 'interested', priority: 'medium' };
    case 'paused':
      return { status: 'interested', priority: 'low' };
    case 'not_interested':
      return { status: 'archived', priority: 'low' };
    default:
      return { status: 'interested', priority: 'medium' };
  }
}

/**
 * Transforms backend company data to frontend TrackedCompany type.
 */
function transformCompany(backend: BackendTrackedCompanyWithStats): TrackedCompany {
  const { status, priority } = mapInterestLevel(backend.interest_level);

  return {
    // Company fields
    id: backend.company_id,
    name: backend.name,
    domain: backend.domain,
    description: backend.description ?? undefined,
    industry: backend.industry ?? undefined,
    location: backend.location ?? undefined,
    employee_count: undefined, // Not in v2 response
    founded_year: undefined,
    funding_stage: undefined,
    total_funding: undefined,
    linkedin_url: undefined,
    careers_page_url: backend.website ?? undefined,
    logo_url: backend.logo_url ?? undefined,
    created_at: backend.tracked_at,
    updated_at: backend.updated_at,

    // Tracking info
    tracking: {
      status,
      priority,
      notes: backend.notes ?? undefined,
    },

    // Stats from backend
    stats: {
      jobs_saved: backend.jobs_count,
      contacts_enrolled: backend.contacts_enrolled,
      drafts_pending: backend.drafts_pending,
    },

    // Activity score from backend (1-5, computed based on actual activity)
    activityScore: backend.activity_score,

    // No signals yet - would need separate endpoint
    latestSignal: undefined,
  };
}

export function useTrackedCompanies(): UseTrackedCompaniesResult {
  const [companies, setCompanies] = useState<TrackedCompany[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchCompanies = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse>(
        API_ENDPOINTS.TRACKING_COMPANIES.LIST_WITH_STATS
      );

      if (response.status === 'success' && response.data) {
        const transformed = response.data.map(transformCompany);
        setCompanies(transformed);
      } else {
        setError(response.message ?? 'Failed to fetch companies');
        setCompanies([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch companies';
      setError(message);
      setCompanies([]);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchCompanies();
  }, [fetchCompanies]);

  return {
    companies,
    isLoading,
    error,
    refetch: fetchCompanies,
  };
}
