/**
 * Onboarding Modal System - Type Definitions
 *
 * Central type definitions for the multi-step onboarding flow.
 */

import type { UpdateProfileRequest, UserContext } from '@/hooks/useProfile';
import type { ResumeInfo } from '@/hooks/useResume';

/** Unique identifier for each onboarding step. */
export type StepId =
  | 'welcome'
  | 'upload_resume'
  | 'review_profile'
  | 'connect_mcp'
  | 'add_skills'
  | 'app_tour';

/** Ordered list of step IDs for the onboarding flow. */
export const ONBOARDING_STEPS: readonly StepId[] = [
  'welcome',
  'upload_resume',
  'review_profile',
  'connect_mcp',
  'add_skills',
  'app_tour',
] as const;


/** User preferences collected during onboarding (aligns with UpdateProfileRequest). */
export interface OnboardingPreferences {
  /** Job titles or roles the user is interested in. */
  targetRoles?: string[];
  /** Industries the user wants to focus on. */
  industries?: string[];
  /** Location preferences (remote, hybrid, on-site). */
  workMode?: string[];
  /** Preferred locations (cities, regions). */
  locations?: string[];
  /** Remote preference: remote, hybrid, onsite, flexible. */
  remotePreference?: string;
  /** Minimum salary (annual USD). */
  minSalary?: number;
  /** Company stages: pre-seed, seed, series_a, etc. */
  companyStages?: string[];
  /** Company sizes: 1-10, 11-50, etc. */
  companySizes?: string[];
  /** Additional notes or preferences. */
  notes?: string;
}

/** Resume upload state during onboarding. */
export interface ResumeUploadState {
  /** Whether a resume has been uploaded. */
  uploaded: boolean;
  /** File name if uploaded. */
  fileName?: string;
  /** Upload progress 0-100. */
  progress?: number;
  /** Validation error (file type/size) before upload. */
  validationError?: string;
}

/** Complete onboarding data collected across all steps. */
export interface OnboardingData {
  /** Resume upload state. */
  resume?: ResumeUploadState;
  /** Profile review completion status. */
  profileReviewed?: boolean;
  /** User preferences from SetPreferencesStep. */
  preferences?: OnboardingPreferences;
  /** Whether MCP/extension connection is complete. */
  mcpConnected?: boolean;
}

/** Error state for onboarding operations. */
export interface OnboardingError {
  /** Error message. */
  message: string;
  /** Step where error occurred (if applicable). */
  step?: StepId;
  /** Error code or type for programmatic handling. */
  code?: string;
}

/** Context value provided by OnboardingContext. */
export interface OnboardingContextValue {
  /** Current step ID. */
  currentStep: StepId;
  /** Current step index (0-based). */
  currentStepIndex: number;
  /** All collected onboarding data. */
  data: OnboardingData;
  /** Move to the next step (with optional validation). */
  goNext: () => void;
  /** Move to the previous step. */
  goBack: () => void;
  /** Navigate to a specific step by ID. */
  goTo: (step: StepId) => void;
  /** Update onboarding data (partial merge). */
  updateData: (updates: Partial<OnboardingData>) => void;
  /** Whether onboarding is complete. */
  isComplete: boolean;
  /** Close the onboarding modal. */
  close: () => void;
  /** Whether current step can proceed (validation). */
  canProceed: boolean;
  /** Validate current step; returns error message or null if valid. */
  validateStep: () => string | null;
  /** Upload resume (delegates to useResume). */
  uploadResume: (file: File) => Promise<boolean>;
  /** Save profile after review step. */
  saveProfile: (updates: UpdateProfileRequest) => Promise<boolean>;
  /** Save preferences after preferences step. */
  savePreferences: (updates: OnboardingPreferences) => Promise<boolean>;
  /** Refetch profile status (e.g. after save). */
  refetchProfileStatus: () => Promise<void>;
  /** Profile data from useProfile (for step components). */
  userContext: UserContext | null;
  /** Resume info from useResume. */
  resume: ResumeInfo | null;
  /** Whether profile is loading. */
  isProfileLoading: boolean;
  /** Whether resume is uploading. */
  isResumeUploading: boolean;
  /** Whether profile is being saved. */
  isProfileSaving: boolean;
  /** Last save/upload error. */
  saveError: OnboardingError | null;
  /** Clear error state. */
  clearError: () => void;
  /** Step-specific override for canProceed and onNext (e.g. review_profile). */
  stepOverride: StepOverride | null;
  /** Set step override (call from step component, clear on unmount). */
  setStepOverride: (override: StepOverride | null) => void;
}

/** Override for step-specific validation and next handler. */
export interface StepOverride {
  /** Whether Next button should be enabled. */
  canProceed: boolean;
  /**
   * Custom handler when Next is clicked (e.g. save profile).
   * Returns true if the operation succeeded and the modal should advance,
   * false if it failed and should stay on the current step.
   * Navigation (goNext / close) is always handled by OnboardingModal.
   */
  onNext: () => Promise<boolean>;
  /** Custom label for the Next button (overrides default "Next"/"Done"). */
  nextLabel?: string;
}
