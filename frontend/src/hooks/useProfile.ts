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
  // WHO (identity)
  background?: string;
  work_history?: Array<{
    company: string;
    title: string;
    start_date: string;
    end_date?: string | null;
    highlights?: string[];
  }>;
  top_skills?: string[];
  experience_years?: number;
  seniority?: string;
  function?: string;

  // WHAT (targets)
  target_roles?: string[];
  min_salary?: number;
  remote_preference?: string;
  locations?: string[];
  company_stages?: string[];
  company_sizes?: string[];
  industries?: string[];

  // HOW (outreach)
  pitch?: string;
  differentiators?: string[];
  tone?: string;

  // WHY (motivation)
  goals?: string[];
  values?: string[];

  // APPLICATION DEFAULTS (demographic/compliance)
  current_location?: string;
  gender?: string;
  race_ethnicity?: string;
  veteran_status?: string;
  disability_status?: string;
  work_authorization?: string;
  requires_sponsorship?: boolean;
  over_18?: boolean;

  // Metadata
  last_edited_at?: string;

  // Legacy field names (for backwards compatibility during migration)
  skills?: string[];
  summary?: string;
  salary_min?: number;
  location_preferences?: string[];
  target_industries?: string[];
  target_company_sizes?: string[];
  preferred_stages?: string[];
  preferred_sizes?: string[];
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
  // User info (not profile JSONB)
  first_name?: string;
  last_name?: string;
  linkedin_url?: string;
  github_username?: string;
  phone_number?: string;

  // WHO (identity)
  background?: string;
  top_skills?: string[];
  experience_years?: number;
  seniority?: string;
  function?: string;

  // WHAT (targets)
  target_roles?: string[];
  min_salary?: number;
  remote_preference?: string;
  locations?: string[];
  company_stages?: string[];
  company_sizes?: string[];
  industries?: string[];

  // HOW (outreach)
  pitch?: string;
  differentiators?: string[];
  tone?: string;

  // WHY (motivation)
  goals?: string[];
  values?: string[];

  // APPLICATION DEFAULTS (demographic/compliance)
  current_location?: string;
  gender?: string;
  race_ethnicity?: string;
  veteran_status?: string;
  disability_status?: string;
  work_authorization?: string;
  requires_sponsorship?: boolean;
  over_18?: boolean;

  // Legacy field names (for backwards compatibility)
  skills?: string[];
  salary_min?: number;
  location_preferences?: string[];
  target_industries?: string[];
  target_company_sizes?: string[];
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
