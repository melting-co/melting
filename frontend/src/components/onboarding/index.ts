/**
 * Onboarding components barrel export.
 *
 * Main entry point for the onboarding modal system. Import from here for
 * clean usage:
 *
 * @example
 * import { OnboardingModal } from '@/components/onboarding';
 */

export { OnboardingModal } from './OnboardingModal';
export { ProfileWizard } from './ProfileWizard';
export { OnboardingContextProvider, useOnboardingContext } from './context';
export {
  WelcomeStep,
  UploadResumeStep,
  ReviewProfileStep,
  ConnectMCPStep,
  AppTourStep,
} from './steps';
export { ProgressIndicator, StepNavigation } from './shared';
export {
  TagInputField,
  ButtonGroupSelector,
  AutoResizeTextarea,
} from './form';
export type {
  StepId,
  OnboardingData,
  OnboardingPreferences,
  OnboardingContextValue,
  OnboardingError,
  ResumeUploadState,
} from './types';
export { ONBOARDING_STEPS } from './types';
