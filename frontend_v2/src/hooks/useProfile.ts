/**
 * useProfile Hook
 *
 * Manages user profile: fetch context, update profile fields.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

export interface UserProfile {
  // Basic info
  first_name?: string;
  last_name?: string;
  linkedin_url?: string;
  github_username?: string;
  phone_number?: string;
  // Profile fields
  skills?: string[];
  experience_years?: number;
  job_search_stage?: string;
  target_roles?: string[];
  target_industries?: string[];
  target_company_sizes?: string[];
  salary_min?: number;
  remote_preference?: string;
  location_preferences?: string[];
  // From profile JSONB (extended fields)
  summary?: string;
  function?: string;
  seniority?: string;
  years_experience?: number;
  years_in_function?: number;
  goals?: string[];
  preferred_stages?: string[];
  preferred_sizes?: string[];
  preferred_locations?: string[];
}

export interface UserContext {
  user_id: string;
  email: string;
  first_name?: string;
  last_name?: string;
  linkedin_url?: string;
  github_username?: string;
  phone_number?: string;
  profile?: UserProfile;
  resume_text?: string;
  gmail_email?: string;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

export interface UpdateProfileRequest {
  first_name?: string;
  last_name?: string;
  linkedin_url?: string;
  github_username?: string;
  phone_number?: string;
  skills?: string[];
  experience_years?: number;
  job_search_stage?: string;
  target_roles?: string[];
  target_industries?: string[];
  target_company_sizes?: string[];
  salary_min?: number;
  remote_preference?: string;
  location_preferences?: string[];
}

interface UseProfileResult {
  userContext: UserContext | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  updateProfile: (updates: UpdateProfileRequest) => Promise<boolean>;
  isUpdating: boolean;
}

// =============================================================================
// Hook
// =============================================================================

export function useProfile(): UseProfileResult {
  const [userContext, setUserContext] = useState<UserContext | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isUpdating, setIsUpdating] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  // ---------------------------------------------------------------------------
  // Fetch User Context
  // ---------------------------------------------------------------------------
  const fetchUserContext = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<UserContext>>(
        API_ENDPOINTS.USERS.ME
      );

      if (response.status === 'success' && response.data) {
        setUserContext(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch profile');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch profile';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchUserContext();
  }, [fetchUserContext]);

  // ---------------------------------------------------------------------------
  // Update Profile
  // ---------------------------------------------------------------------------
  const updateProfile = useCallback(
    async (updates: UpdateProfileRequest): Promise<boolean> => {
      setIsUpdating(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<UserContext>>(
          API_ENDPOINTS.USERS.ME,
          {
            method: 'PATCH',
            body: updates,
          }
        );

        if (response.status === 'success' && response.data) {
          setUserContext(response.data);
          return true;
        }
        setError(response.message ?? 'Failed to update profile');
        return false;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to update profile';
        setError(message);
        return false;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch]
  );

  return {
    userContext,
    isLoading,
    error,
    refetch: fetchUserContext,
    updateProfile,
    isUpdating,
  };
}
