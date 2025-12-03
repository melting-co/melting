import { useState, useCallback } from 'react';
import { API_ENDPOINTS } from '@/lib/constants';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import type { AdminUser, AdminUserDetails, UpdateUserRequest } from '@/types/admin';

interface UseAdminUsersReturn {
  users: AdminUser[];
  loading: boolean;
  error: string | null;
  fetchUsers: () => Promise<void>;
  updateUser: (userId: string, data: UpdateUserRequest) => Promise<AdminUserDetails>;
  deleteUser: (userId: string) => Promise<void>;
  resetPassword: (userId: string) => Promise<string>;
}

export function useAdminUsers(): UseAdminUsersReturn {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.ADMIN.USERS);
      const data = await response.json();

      if (data.status === 'success') {
        setUsers(data.data.users);
      } else {
        setError(data.message || 'Failed to fetch users');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch users');
    } finally {
      setLoading(false);
    }
  }, [authenticatedFetch]);

  const updateUser = useCallback(
    async (userId: string, data: UpdateUserRequest): Promise<AdminUserDetails> => {
      const response = await authenticatedFetch(API_ENDPOINTS.ADMIN.USER(userId), {
        method: 'PUT',
        body: JSON.stringify(data),
      });
      const result = await response.json();

      if (result.status !== 'success') {
        throw new Error(result.message || 'Failed to update user');
      }

      // Refresh users list
      await fetchUsers();
      return result.data;
    },
    [authenticatedFetch, fetchUsers]
  );

  const deleteUser = useCallback(
    async (userId: string): Promise<void> => {
      const response = await authenticatedFetch(API_ENDPOINTS.ADMIN.USER(userId), {
        method: 'DELETE',
      });
      const result = await response.json();

      if (result.status !== 'success') {
        throw new Error(result.message || 'Failed to delete user');
      }

      // Refresh users list
      await fetchUsers();
    },
    [authenticatedFetch, fetchUsers]
  );

  const resetPassword = useCallback(
    async (userId: string): Promise<string> => {
      const response = await authenticatedFetch(API_ENDPOINTS.ADMIN.RESET_PASSWORD(userId), {
        method: 'POST',
      });
      const result = await response.json();

      if (result.status !== 'success') {
        throw new Error(result.message || 'Failed to reset password');
      }

      return result.data.temporary_password;
    },
    [authenticatedFetch]
  );

  return {
    users,
    loading,
    error,
    fetchUsers,
    updateUser,
    deleteUser,
    resetPassword,
  };
}
