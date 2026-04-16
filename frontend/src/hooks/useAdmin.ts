/**
 * Admin Hooks
 *
 * Hooks for admin functionality: users, applications, and platform stats.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { AdminUser, PlatformStats, UsageStats } from '@/types/admin';
import type { Application, ApplicationStatus } from '@/types/application';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

// =============================================================================
// useAdminUsers Hook
// =============================================================================

interface UseAdminUsersResult {
  users: AdminUser[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  updateUser: (userId: string, data: { is_active?: boolean; is_admin?: boolean }) => Promise<boolean>;
  deleteUser: (userId: string) => Promise<boolean>;
  resetPassword: (userId: string) => Promise<{ temporary_password: string } | null>;
  isUpdating: boolean;
}

export function useAdminUsers(): UseAdminUsersResult {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isUpdating, setIsUpdating] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchUsers = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<AdminUser[]>>(
        API_ENDPOINTS.ADMIN.USERS
      );

      if (response.status === 'success' && response.data) {
        setUsers(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch users');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch users');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const updateUser = useCallback(
    async (userId: string, data: { is_active?: boolean; is_admin?: boolean }): Promise<boolean> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<AdminUser>>(
          API_ENDPOINTS.ADMIN.USER(userId),
          { method: 'PATCH', body: data }
        );

        if (response.status === 'success') {
          await fetchUsers();
          return true;
        }
        setError(response.message ?? 'Failed to update user');
        return false;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to update user');
        return false;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch, fetchUsers]
  );

  const deleteUser = useCallback(
    async (userId: string): Promise<boolean> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<{ deleted: boolean }>>(
          API_ENDPOINTS.ADMIN.USER(userId),
          { method: 'DELETE' }
        );

        if (response.status === 'success') {
          await fetchUsers();
          return true;
        }
        setError(response.message ?? 'Failed to delete user');
        return false;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to delete user');
        return false;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch, fetchUsers]
  );

  const resetPassword = useCallback(
    async (userId: string): Promise<{ temporary_password: string } | null> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<{ temporary_password: string }>>(
          API_ENDPOINTS.ADMIN.RESET_PASSWORD(userId),
          { method: 'POST' }
        );

        if (response.status === 'success' && response.data) {
          return response.data;
        }
        setError(response.message ?? 'Failed to reset password');
        return null;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to reset password');
        return null;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch]
  );

  return {
    users,
    isLoading,
    error,
    refetch: fetchUsers,
    updateUser,
    deleteUser,
    resetPassword,
    isUpdating,
  };
}

// =============================================================================
// useAdminApplications Hook
// =============================================================================

interface UseAdminApplicationsResult {
  applications: Application[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  approveApplication: (applicationId: string) => Promise<{ user_id: string; temporary_password: string } | null>;
  rejectApplication: (applicationId: string, reason?: string) => Promise<boolean>;
  updateNotes: (applicationId: string, notes: string) => Promise<boolean>;
  isUpdating: boolean;
  filter: ApplicationStatus | null;
  setFilter: (status: ApplicationStatus | null) => void;
}

export function useAdminApplications(): UseAdminApplicationsResult {
  const [applications, setApplications] = useState<Application[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isUpdating, setIsUpdating] = useState(false);
  const [filter, setFilter] = useState<ApplicationStatus | null>('pending');
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchApplications = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const url = filter
        ? `${API_ENDPOINTS.ADMIN.APPLICATIONS}?status=${filter}`
        : API_ENDPOINTS.ADMIN.APPLICATIONS;

      const response = await authenticatedFetch<ApiResponse<Application[]>>(url);

      if (response.status === 'success' && response.data) {
        setApplications(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch applications');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch applications');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, filter]);

  useEffect(() => {
    fetchApplications();
  }, [fetchApplications]);

  const approveApplication = useCallback(
    async (applicationId: string): Promise<{ user_id: string; temporary_password: string } | null> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<{ user_id: string; temporary_password: string }>>(
          API_ENDPOINTS.ADMIN.APPROVE_APPLICATION(applicationId),
          { method: 'POST' }
        );

        if (response.status === 'success' && response.data) {
          await fetchApplications();
          return response.data;
        }
        setError(response.message ?? 'Failed to approve application');
        return null;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to approve application');
        return null;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch, fetchApplications]
  );

  const rejectApplication = useCallback(
    async (applicationId: string, reason?: string): Promise<boolean> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<Application>>(
          API_ENDPOINTS.ADMIN.REJECT_APPLICATION(applicationId),
          { method: 'POST', body: { reason } }
        );

        if (response.status === 'success') {
          await fetchApplications();
          return true;
        }
        setError(response.message ?? 'Failed to reject application');
        return false;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to reject application');
        return false;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch, fetchApplications]
  );

  const updateNotes = useCallback(
    async (applicationId: string, notes: string): Promise<boolean> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<Application>>(
          API_ENDPOINTS.ADMIN.APPLICATION(applicationId),
          { method: 'PATCH', body: { admin_notes: notes } }
        );

        if (response.status === 'success') {
          await fetchApplications();
          return true;
        }
        setError(response.message ?? 'Failed to update notes');
        return false;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to update notes');
        return false;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch, fetchApplications]
  );

  return {
    applications,
    isLoading,
    error,
    refetch: fetchApplications,
    approveApplication,
    rejectApplication,
    updateNotes,
    isUpdating,
    filter,
    setFilter,
  };
}

// =============================================================================
// useAdminStats Hook
// =============================================================================

interface UseAdminStatsResult {
  stats: PlatformStats | null;
  usage: UsageStats | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  usageDays: number;
  setUsageDays: (days: number) => void;
}

export function useAdminStats(): UseAdminStatsResult {
  const [stats, setStats] = useState<PlatformStats | null>(null);
  const [usage, setUsage] = useState<UsageStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [usageDays, setUsageDays] = useState(30);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchStats = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      // Fetch both stats and usage in parallel
      const [statsResponse, usageResponse] = await Promise.all([
        authenticatedFetch<ApiResponse<PlatformStats>>(API_ENDPOINTS.ADMIN.STATS),
        authenticatedFetch<ApiResponse<UsageStats>>(`${API_ENDPOINTS.ADMIN.USAGE}?days=${usageDays}`),
      ]);

      if (statsResponse.status === 'success' && statsResponse.data) {
        setStats(statsResponse.data);
      } else {
        setError(statsResponse.message ?? 'Failed to fetch stats');
      }

      if (usageResponse.status === 'success' && usageResponse.data) {
        setUsage(usageResponse.data);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch stats');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, usageDays]);

  useEffect(() => {
    fetchStats();
  }, [fetchStats]);

  return {
    stats,
    usage,
    isLoading,
    error,
    refetch: fetchStats,
    usageDays,
    setUsageDays,
  };
}

// =============================================================================
// useAdminCredits Hook
// =============================================================================

interface ApolloOperationUsage {
  operation_type: string;
  units_used: number;
  request_count: number;
}

interface ApolloUserUsage {
  user_id: string;
  username: string;
  units_used: number;
  request_count: number;
}

export interface ApolloCreditStats {
  credits_used: number;
  credits_limit: number;
  credits_remaining: number;
  percent_used: number;
  period: string;
  by_operation: ApolloOperationUsage[];
  by_user: ApolloUserUsage[];
}

interface OpenAIOperationUsage {
  operation_type: string;
  units_used: number;
  request_count: number;
  total_cost_cents: number;
}

interface OpenAIUserUsage {
  user_id: string;
  username: string;
  units_used: number;
  request_count: number;
  total_cost_cents: number;
}

export interface OpenAIUsageStats {
  tokens_used: number;
  cost_cents: number;
  budget_cents: number;
  budget_remaining_cents: number;
  percent_used: number;
  period: string;
  by_operation: OpenAIOperationUsage[];
  by_user: OpenAIUserUsage[];
}

interface UseAdminCreditsResult {
  apolloCredits: ApolloCreditStats | null;
  openaiUsage: OpenAIUsageStats | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useAdminCredits(): UseAdminCreditsResult {
  const [apolloCredits, setApolloCredits] = useState<ApolloCreditStats | null>(null);
  const [openaiUsage, setOpenaiUsage] = useState<OpenAIUsageStats | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchCredits = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const [apolloResponse, openaiResponse] = await Promise.all([
        authenticatedFetch<ApiResponse<ApolloCreditStats>>(
          API_ENDPOINTS.ADMIN.CREDITS_APOLLO
        ),
        authenticatedFetch<ApiResponse<OpenAIUsageStats>>(
          API_ENDPOINTS.ADMIN.CREDITS_OPENAI
        ),
      ]);

      if (apolloResponse.status === 'success' && apolloResponse.data) {
        setApolloCredits(apolloResponse.data);
      } else {
        setError(apolloResponse.message ?? 'Failed to fetch Apollo credit stats');
      }

      if (openaiResponse.status === 'success' && openaiResponse.data) {
        setOpenaiUsage(openaiResponse.data);
      } else {
        setError(openaiResponse.message ?? 'Failed to fetch OpenAI usage stats');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch credit stats');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchCredits();
  }, [fetchCredits]);

  return {
    apolloCredits,
    openaiUsage,
    isLoading,
    error,
    refetch: fetchCredits,
  };
}

// =============================================================================
// useAdminAgentSpend Hook
// =============================================================================

export interface AgentSpendUser {
  user_id: string;
  email: string;
  credit_balance_cents: number;
  run_count: number;
  total_spent_cents: number;
}

export interface AgentSpendDetail {
  email: string;
  credit_balance_cents: number;
  by_day: Array<{ day: string; run_count: number; cost_cents: number }>;
  runs: Array<{
    id: string;
    model: string;
    status: string;
    total_cost_cents: number;
    total_input_tokens: number;
    total_output_tokens: number;
    created_at: string;
    completed_at: string | null;
  }>;
}

export interface PlatformCredits {
  balance_cents: number;
  initial_balance_cents: number;
  updated_at: string | null;
}

interface UseAdminAgentSpendResult {
  spendSummary: AgentSpendUser[];
  platformCredits: PlatformCredits | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  getUserSpend: (userId: string) => Promise<AgentSpendDetail | null>;
  setCredits: (userId: string, balanceCents: number) => Promise<boolean>;
  setPlatformCredits: (balanceCents: number) => Promise<boolean>;
  isUpdating: boolean;
}

export function useAdminAgentSpend(): UseAdminAgentSpendResult {
  const [spendSummary, setSpendSummary] = useState<AgentSpendUser[]>([]);
  const [platformCredits, setPlatformCreditsState] = useState<PlatformCredits | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isUpdating, setIsUpdating] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchSummary = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const [spendResponse, creditsResponse] = await Promise.all([
        authenticatedFetch<ApiResponse<AgentSpendUser[]>>(API_ENDPOINTS.ADMIN.AGENT_SPEND),
        authenticatedFetch<ApiResponse<PlatformCredits>>(API_ENDPOINTS.ADMIN.PLATFORM_CREDITS),
      ]);

      if (spendResponse.status === 'success' && spendResponse.data) {
        setSpendSummary(spendResponse.data);
      } else {
        setError(spendResponse.message ?? 'Failed to fetch agent spend summary');
      }

      if (creditsResponse.status === 'success' && creditsResponse.data) {
        setPlatformCreditsState(creditsResponse.data);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch agent spend summary');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchSummary();
  }, [fetchSummary]);

  const getUserSpend = useCallback(
    async (userId: string): Promise<AgentSpendDetail | null> => {
      try {
        const response = await authenticatedFetch<ApiResponse<AgentSpendDetail>>(
          API_ENDPOINTS.ADMIN.AGENT_SPEND_USER(userId)
        );

        if (response.status === 'success' && response.data) {
          return response.data;
        }
        return null;
      } catch {
        return null;
      }
    },
    [authenticatedFetch]
  );

  const setCredits = useCallback(
    async (userId: string, balanceCents: number): Promise<boolean> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<{ credit_balance_cents: number }>>(
          API_ENDPOINTS.ADMIN.SET_CREDITS(userId),
          { method: 'PATCH', body: { balance_cents: balanceCents } }
        );

        if (response.status === 'success') {
          await fetchSummary();
          return true;
        }
        setError(response.message ?? 'Failed to set credits');
        return false;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to set credits');
        return false;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch, fetchSummary]
  );

  const setPlatformCredits = useCallback(
    async (balanceCents: number): Promise<boolean> => {
      setIsUpdating(true);
      try {
        const response = await authenticatedFetch<ApiResponse<PlatformCredits>>(
          API_ENDPOINTS.ADMIN.PLATFORM_CREDITS,
          { method: 'PATCH', body: { balance_cents: balanceCents } }
        );

        if (response.status === 'success') {
          await fetchSummary();
          return true;
        }
        setError(response.message ?? 'Failed to set platform credits');
        return false;
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to set platform credits');
        return false;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch, fetchSummary]
  );

  return {
    spendSummary,
    platformCredits,
    isLoading,
    error,
    refetch: fetchSummary,
    getUserSpend,
    setCredits,
    setPlatformCredits,
    isUpdating,
  };
}
