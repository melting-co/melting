/**
 * OnboardingContext
 *
 * React context provider for the onboarding modal flow. Manages current step,
 * collected data, navigation state, API integration, and localStorage persistence.
 * Integrates with useProfile, useResume, and useProfileStatus hooks.
 */

import {
  createContext,
  useContext,
  useState,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  type ReactNode,
} from 'react';
import { useProfile, useResume } from '@/hooks';
import { useProfileStatus } from '@/contexts/ProfileStatusContext';
import type {
  OnboardingData,
  OnboardingContextValue,
  OnboardingError,
  OnboardingPreferences,
  StepId,
  StepOverride,
} from '../types';
import { ONBOARDING_STEPS } from '../types';
import type { UpdateProfileRequest } from '@/hooks/useProfile';

// =============================================================================
// Constants
// =============================================================================

const STORAGE_KEY_PREFIX = 'melting_onboarding';

// =============================================================================
// Helpers
// =============================================================================

/** Convert OnboardingPreferences to UpdateProfileRequest (snake_case). */
function preferencesToUpdateRequest(
  prefs: OnboardingPreferences
): UpdateProfileRequest {
  return {
    target_roles: prefs.targetRoles,
    industries: prefs.industries,
    locations: prefs.locations,
    remote_preference: prefs.remotePreference,
    min_salary: prefs.minSalary,
    company_stages: prefs.companyStages,
    company_sizes: prefs.companySizes,
  };
}

/** Get localStorage key for user-scoped persistence. */
function getStorageKey(userId: string): string {
  return `${STORAGE_KEY_PREFIX}_${userId}`;
}

/** Load persisted onboarding state from localStorage. */
function loadPersistedState(userId: string): Partial<OnboardingData> | null {
  try {
    const raw = localStorage.getItem(getStorageKey(userId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<OnboardingData>;
    return parsed;
  } catch {
    return null;
  }
}

/** Save onboarding state to localStorage. */
function persistState(userId: string, data: OnboardingData, stepIndex: number): void {
  try {
    const payload = {
      ...data,
      _lastStepIndex: stepIndex,
      _persistedAt: new Date().toISOString(),
    };
    localStorage.setItem(getStorageKey(userId), JSON.stringify(payload));
  } catch {
    // Ignore storage errors (quota, private mode)
  }
}

/** Clear persisted onboarding state. */
function clearPersistedState(userId: string): void {
  try {
    localStorage.removeItem(getStorageKey(userId));
  } catch {
    // Ignore
  }
}

// =============================================================================
// Context
// =============================================================================

const OnboardingContext = createContext<OnboardingContextValue | null>(null);

// =============================================================================
// Provider
// =============================================================================

export interface OnboardingContextProviderProps {
  children: ReactNode;
  /** Initial data (e.g. from persisted state). */
  initialData?: Partial<OnboardingData>;
  /** Called when onboarding is completed or closed. */
  onClose?: () => void;
}

export function OnboardingContextProvider({
  children,
  initialData = {},
  onClose,
}: OnboardingContextProviderProps) {
  const { userContext, updateProfile, isLoading: isProfileLoading, isUpdating } = useProfile();
  const { resume, uploadResume: uploadResumeHook, isUploading, error: resumeError } = useResume();
  const { profileComplete, refetch: refetchProfileStatus } = useProfileStatus();

  // Keep a ref to resumeError so the uploadResume callback always reads the latest value
  const resumeErrorRef = useRef(resumeError);
  resumeErrorRef.current = resumeError;

  const [currentStepIndex, setCurrentStepIndex] = useState(0);
  const [data, setData] = useState<OnboardingData>(() => ({ ...initialData }));
  const [saveError, setSaveError] = useState<OnboardingError | null>(null);
  const [stepOverride, setStepOverride] = useState<StepOverride | null>(null);

  const userId = userContext?.user_id ?? '';

  // ---------------------------------------------------------------------------
  // Load persisted state on mount (when user is available)
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (!userId) return;
    const persisted = loadPersistedState(userId);
    if (persisted && Object.keys(persisted).length > 0) {
      const { _lastStepIndex, _persistedAt, ...rest } = persisted as Partial<OnboardingData> & {
        _lastStepIndex?: number;
        _persistedAt?: string;
      };
      setData((prev) => ({ ...prev, ...rest }));
      if (typeof _lastStepIndex === 'number' && _lastStepIndex >= 0 && _lastStepIndex < ONBOARDING_STEPS.length) {
        setCurrentStepIndex(_lastStepIndex);
      }
    }
  }, [userId]);

  // ---------------------------------------------------------------------------
  // Persist state when data or step changes
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (!userId) return;
    persistState(userId, data, currentStepIndex);
  }, [userId, data, currentStepIndex]);

  // ---------------------------------------------------------------------------
  // Derived state
  // ---------------------------------------------------------------------------
  const safeIndex = Math.min(
    Math.max(currentStepIndex, 0),
    ONBOARDING_STEPS.length - 1
  );
  const currentStep = ONBOARDING_STEPS[safeIndex]!;
  const isComplete = currentStepIndex >= ONBOARDING_STEPS.length - 1;

  // ---------------------------------------------------------------------------
  // Step validation
  // ---------------------------------------------------------------------------
  const validateStep = useCallback((): string | null => {
    switch (currentStep) {
      case 'welcome':
        return null;
      case 'upload_resume':
        if (resume) return null;
        if (data.resume?.uploaded) return null;
        return 'Please upload your resume to continue.';
      case 'review_profile':
        return null; // No hard validation; user can proceed after review
      case 'connect_mcp':
        return null;
      case 'app_tour':
        return null;
      default:
        return null;
    }
  }, [currentStep, resume, data.resume?.uploaded]);

  const canProceed = validateStep() === null;

  // ---------------------------------------------------------------------------
  // Navigation
  // ---------------------------------------------------------------------------
  const goNext = useCallback(() => {
    const err = validateStep();
    if (err && currentStep === 'upload_resume') {
      setSaveError({ message: err, step: currentStep, code: 'validation' });
      return;
    }
    setSaveError(null);
    setStepOverride(null);
    setCurrentStepIndex((i) => Math.min(i + 1, ONBOARDING_STEPS.length - 1));
  }, [validateStep, currentStep]);

  const goBack = useCallback(() => {
    setSaveError(null);
    setStepOverride(null);
    setCurrentStepIndex((i) => Math.max(i - 1, 0));
  }, []);

  const goTo = useCallback((step: StepId) => {
    const idx = ONBOARDING_STEPS.indexOf(step);
    if (idx >= 0) {
      setSaveError(null);
      setStepOverride(null);
      setCurrentStepIndex(idx);
    }
  }, []);

  // ---------------------------------------------------------------------------
  // Data updates
  // ---------------------------------------------------------------------------
  const updateData = useCallback((updates: Partial<OnboardingData>) => {
    setData((prev) => ({ ...prev, ...updates }));
  }, []);

  // ---------------------------------------------------------------------------
  // Resume upload (delegates to useResume, updates context + persists)
  // ---------------------------------------------------------------------------
  const uploadResume = useCallback(
    async (file: File): Promise<boolean> => {
      setSaveError(null);
      const success = await uploadResumeHook(file);
      if (success) {
        updateData({
          resume: {
            uploaded: true,
            fileName: file.name,
            progress: 100,
          },
        });
        // Don't refetch profile status here - let user complete all onboarding steps
      } else {
        setSaveError({
          message: resumeErrorRef.current || 'Failed to upload resume. Please try again.',
          step: 'upload_resume',
          code: 'upload_failed',
        });
      }
      return success;
    },
    [uploadResumeHook, updateData]
  );

  // ---------------------------------------------------------------------------
  // Save profile (after review step)
  // ---------------------------------------------------------------------------
  const saveProfile = useCallback(
    async (updates: UpdateProfileRequest): Promise<boolean> => {
      setSaveError(null);
      const success = await updateProfile(updates);
      if (success) {
        updateData({ profileReviewed: true });
        // Don't refetch profile status here - let user complete all onboarding steps
      } else {
        setSaveError({
          message: 'Failed to save profile. Please try again.',
          step: 'review_profile',
          code: 'save_failed',
        });
      }
      return success;
    },
    [updateProfile, updateData]
  );

  // ---------------------------------------------------------------------------
  // Save preferences (after preferences step)
  // ---------------------------------------------------------------------------
  const savePreferences = useCallback(
    async (updates: OnboardingPreferences): Promise<boolean> => {
      setSaveError(null);
      const request = preferencesToUpdateRequest(updates);
      const success = await updateProfile(request);
      if (success) {
        updateData({ preferences: updates });
        await refetchProfileStatus();
      } else {
        setSaveError({
          message: 'Failed to save preferences. Please try again.',
          code: 'save_failed',
        });
      }
      return success;
    },
    [updateProfile, updateData, refetchProfileStatus]
  );

  // ---------------------------------------------------------------------------
  // Clear persisted state when profile is complete (onboarding done)
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (profileComplete && userId) {
      clearPersistedState(userId);
    }
  }, [profileComplete, userId]);

  // ---------------------------------------------------------------------------
  // Sync resume state from useResume (e.g. user had resume from prior session)
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (resume && !data.resume?.uploaded) {
      setData((prev) => ({
        ...prev,
        resume: {
          uploaded: true,
          fileName: resume.file_name,
          progress: 100,
        },
      }));
    }
  }, [resume, data.resume?.uploaded]);

  // ---------------------------------------------------------------------------
  // Close
  // ---------------------------------------------------------------------------
  const close = useCallback(() => {
    onClose?.();
  }, [onClose]);

  const clearError = useCallback(() => {
    setSaveError(null);
  }, []);

  // ---------------------------------------------------------------------------
  // Context value
  // ---------------------------------------------------------------------------
  const value = useMemo<OnboardingContextValue>(
    () => ({
      currentStep,
      currentStepIndex: safeIndex,
      data,
      goNext,
      goBack,
      goTo,
      updateData,
      isComplete,
      close,
      canProceed,
      validateStep,
      uploadResume,
      saveProfile,
      savePreferences,
      refetchProfileStatus,
      userContext,
      resume,
      isProfileLoading,
      isResumeUploading: isUploading,
      isProfileSaving: isUpdating,
      saveError,
      clearError,
      stepOverride,
      setStepOverride,
    }),
    [
      currentStep,
      safeIndex,
      data,
      goNext,
      goBack,
      goTo,
      updateData,
      isComplete,
      close,
      canProceed,
      validateStep,
      uploadResume,
      saveProfile,
      savePreferences,
      refetchProfileStatus,
      userContext,
      resume,
      isProfileLoading,
      isUploading,
      isUpdating,
      saveError,
      clearError,
      stepOverride,
      setStepOverride,
    ]
  );

  return (
    <OnboardingContext.Provider value={value}>
      {children}
    </OnboardingContext.Provider>
  );
}

// =============================================================================
// Hook
// =============================================================================

export function useOnboardingContext(): OnboardingContextValue {
  const ctx = useContext(OnboardingContext);
  if (!ctx) {
    throw new Error(
      'useOnboardingContext must be used within OnboardingContextProvider'
    );
  }
  return ctx;
}
