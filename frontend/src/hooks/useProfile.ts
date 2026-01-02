import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// Profile component types matching backend models
export interface Skill {
  name: string;
  proficiency: string; // "expert", "advanced", "intermediate", "learning"
  years?: number;
  description: string;
}

export interface Passion {
  topic: string;
  description: string;
}

export interface Goal {
  goal: string;
  timeframe?: string; // "short_term", "mid_term", "long_term"
  description?: string;
}

export interface Value {
  value: string;
  description: string;
}

export type Seniority = 'entry' | 'mid' | 'senior' | 'staff' | 'principal' | 'manager' | 'director' | 'vp' | 'c_level';
export type Function = 'engineering' | 'product' | 'design' | 'data' | 'marketing' | 'sales' | 'operations' | 'finance' | 'legal' | 'hr' | 'other';

export interface UserProfile {
  // Professional Summary
  summary: string;

  // Role Identity
  function: Function;
  secondary_functions: Function[];
  seniority: Seniority;
  current_title?: string;
  target_titles: string[];

  // Experience
  years_experience: number;
  years_in_function: number;
  industries: string[];

  // Skills
  skills: Skill[];

  // User-Defined
  goals: Goal[];
  values: Value[];
  passions: Passion[];

  // Company Preferences
  preferred_stages: string[];
  preferred_sizes: string[];
  preferred_industries: string[];

  // Job Preferences
  min_salary?: number;
  remote_preference?: string;
  locations: string[];

  // Metadata
  generated_at?: string;
  last_edited_at?: string;
}

interface UseProfileReturn {
  profile: UserProfile | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  generateProfile: (preferences?: Record<string, unknown>, anythingElse?: string) => Promise<boolean>;
  updateProfile: (updates: Partial<UserProfile>) => Promise<boolean>;
  isGenerating: boolean;
  isSaving: boolean;
}

export function useProfile(): UseProfileReturn {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchProfile = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.PROFILE);

      if (!response.ok) {
        throw new Error('Failed to fetch profile');
      }

      const data = await response.json();

      if (data.status === 'success') {
        setProfile(data.data?.profile || null);
      } else {
        throw new Error(data.message || 'Failed to fetch profile');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch profile';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  const generateProfile = useCallback(async (
    preferences?: Record<string, unknown>,
    anythingElse?: string
  ): Promise<boolean> => {
    setIsGenerating(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.GENERATE_PROFILE, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          preferences,
          anything_else: anythingElse,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to generate profile');
      }

      const data = await response.json();

      if (data.status === 'success') {
        setProfile(data.data?.profile || null);
        return true;
      } else {
        throw new Error(data.message || 'Failed to generate profile');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to generate profile';
      setError(message);
      return false;
    } finally {
      setIsGenerating(false);
    }
  }, [authenticatedFetch]);

  const updateProfile = useCallback(async (
    updates: Partial<UserProfile>
  ): Promise<boolean> => {
    setIsSaving(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.PROFILE, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ updates }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to update profile');
      }

      const data = await response.json();

      if (data.status === 'success') {
        setProfile(data.data?.profile || null);
        return true;
      } else {
        throw new Error(data.message || 'Failed to update profile');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to update profile';
      setError(message);
      return false;
    } finally {
      setIsSaving(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchProfile();
  }, [fetchProfile]);

  return {
    profile,
    isLoading,
    error,
    refetch: fetchProfile,
    generateProfile,
    updateProfile,
    isGenerating,
    isSaving,
  };
}
