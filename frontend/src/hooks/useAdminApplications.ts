import { useState, useCallback } from 'react';
import { API_ENDPOINTS } from '@/lib/constants';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import type { Application, ApplicationStatus, ApproveResponse } from '@/types/applications';

interface UseAdminApplicationsReturn {
  applications: Application[];
  total: number;
  loading: boolean;
  error: string | null;
  fetchApplications: (status?: ApplicationStatus) => Promise<void>;
  approveApplication: (id: string) => Promise<ApproveResponse>;
  waitlistApplication: (id: string) => Promise<void>;
  resendInvite: (id: string) => Promise<ApproveResponse>;
  updateNotes: (id: string, notes: string) => Promise<void>;
}

export function useAdminApplications(): UseAdminApplicationsReturn {
  const [applications, setApplications] = useState<Application[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentFilter, setCurrentFilter] = useState<ApplicationStatus | undefined>();
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchApplications = useCallback(
    async (status?: ApplicationStatus) => {
      setLoading(true);
      setError(null);
      setCurrentFilter(status);

      try {
        const url = status
          ? `${API_ENDPOINTS.APPLICATIONS.LIST}?status=${status}`
          : API_ENDPOINTS.APPLICATIONS.LIST;
        const response = await authenticatedFetch(url);
        const data = await response.json();

        if (data.status === 'success') {
          setApplications(data.data.applications);
          setTotal(data.data.total);
        } else {
          setError(data.message || 'Failed to fetch applications');
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to fetch applications');
      } finally {
        setLoading(false);
      }
    },
    [authenticatedFetch]
  );

  const approveApplication = useCallback(
    async (id: string): Promise<ApproveResponse> => {
      const response = await authenticatedFetch(API_ENDPOINTS.APPLICATIONS.APPROVE(id), {
        method: 'POST',
      });
      const result = await response.json();

      if (result.status !== 'success') {
        throw new Error(result.message || 'Failed to approve application');
      }

      // Refresh applications list
      await fetchApplications(currentFilter);
      return result.data;
    },
    [authenticatedFetch, fetchApplications, currentFilter]
  );

  const waitlistApplication = useCallback(
    async (id: string): Promise<void> => {
      const response = await authenticatedFetch(API_ENDPOINTS.APPLICATIONS.WAITLIST(id), {
        method: 'POST',
      });
      const result = await response.json();

      if (result.status !== 'success') {
        throw new Error(result.message || 'Failed to waitlist application');
      }

      // Refresh applications list
      await fetchApplications(currentFilter);
    },
    [authenticatedFetch, fetchApplications, currentFilter]
  );

  const resendInvite = useCallback(
    async (id: string): Promise<ApproveResponse> => {
      const response = await authenticatedFetch(API_ENDPOINTS.APPLICATIONS.RESEND_INVITE(id), {
        method: 'POST',
      });
      const result = await response.json();

      if (result.status !== 'success') {
        throw new Error(result.message || 'Failed to resend invite');
      }

      return result.data;
    },
    [authenticatedFetch]
  );

  const updateNotes = useCallback(
    async (id: string, notes: string): Promise<void> => {
      const response = await authenticatedFetch(API_ENDPOINTS.APPLICATIONS.UPDATE(id), {
        method: 'PATCH',
        body: JSON.stringify({ admin_notes: notes }),
      });
      const result = await response.json();

      if (result.status !== 'success') {
        throw new Error(result.message || 'Failed to update notes');
      }

      // Refresh applications list
      await fetchApplications(currentFilter);
    },
    [authenticatedFetch, fetchApplications, currentFilter]
  );

  return {
    applications,
    total,
    loading,
    error,
    fetchApplications,
    approveApplication,
    waitlistApplication,
    resendInvite,
    updateNotes,
  };
}
