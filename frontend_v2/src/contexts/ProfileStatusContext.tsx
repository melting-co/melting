/**
 * Profile Status Context
 *
 * Tracks profile completeness for onboarding wizard.
 * Fetches profile status from /api/users/me and exposes:
 * - profileComplete: boolean
 * - missingFields: string[]
 * - shouldShowWizard: boolean
 * - refetch: () => Promise<void>
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { API_ENDPOINTS } from '@/lib/constants';
import { useAuth } from './AuthContext';

// =============================================================================
// Types
// =============================================================================

interface ProfileStatus {
  isLoading: boolean;
  error: Error | null;
  profileComplete: boolean;
  missingFields: string[];
  shouldShowWizard: boolean;
  refetch: () => Promise<void>;
}

// =============================================================================
// Context
// =============================================================================

const ProfileStatusContext = createContext<ProfileStatus | null>(null);

// =============================================================================
// Provider
// =============================================================================

export function ProfileStatusProvider({ children }: { children: ReactNode }) {
  const { isAuthenticated, user } = useAuth();
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const [profileComplete, setProfileComplete] = useState(false);
  const [missingFields, setMissingFields] = useState<string[]>([]);

  const refetch = useCallback(async () => {
    if (!isAuthenticated) {
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    try {
      const response = await fetch(API_ENDPOINTS.USERS.ME, {
        credentials: 'include',
      });

      if (!response.ok) {
        throw new Error('Failed to fetch profile status');
      }

      const data = await response.json();

      if (data.status === 'success' && data.data) {
        setProfileComplete(data.data.profile_complete ?? false);
        setMissingFields(data.data.missing_fields ?? []);
      }
    } catch (e) {
      setError(e as Error);
    } finally {
      setIsLoading(false);
    }
  }, [isAuthenticated]);

  // Fetch profile status when authenticated (but not if mustChangePassword)
  useEffect(() => {
    if (isAuthenticated && !user?.mustChangePassword) {
      refetch();
    } else {
      setIsLoading(false);
    }
  }, [isAuthenticated, user?.mustChangePassword, refetch]);

  // Don't show wizard if user must change password first
  const shouldShowWizard = !user?.mustChangePassword && !profileComplete && !isLoading;

  return (
    <ProfileStatusContext.Provider
      value={{
        isLoading,
        error,
        profileComplete,
        missingFields,
        shouldShowWizard,
        refetch,
      }}
    >
      {children}
    </ProfileStatusContext.Provider>
  );
}

// =============================================================================
// Hook
// =============================================================================

export function useProfileStatus(): ProfileStatus {
  const context = useContext(ProfileStatusContext);
  if (!context) {
    throw new Error('useProfileStatus must be used within ProfileStatusProvider');
  }
  return context;
}
