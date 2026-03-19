/**
 * OnboardingModal
 *
 * Root modal component for the multi-step onboarding flow. Wraps content in
 * OnboardingContext and renders the appropriate step component based on
 * current step. Includes progress indicator, step navigation, loading states,
 * error handling with retry, and completion flow (navigate to dashboard).
 */

import { useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, RefreshCw } from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogFooter,
  Button,
  Spinner,
} from '@/components/ui';
import { OnboardingContextProvider, useOnboardingContext } from './context';
import {
  WelcomeStep,
  UploadResumeStep,
  ReviewProfileStep,
  ConnectMCPStep,
  AddSkillsStep,
  AppTourStep,
} from './steps';
import { ProgressIndicator, StepNavigation } from './shared';
import { ONBOARDING_STEPS } from './types';
import type { OnboardingData } from './types';
import { cn } from '@/lib/utils';

export interface OnboardingModalProps {
  /** Whether the modal is open. */
  open: boolean;
  /** Called when the modal should close. */
  onClose: () => void;
  /** Initial onboarding data (e.g. from persisted state). */
  initialData?: Partial<OnboardingData>;
}

function OnboardingModalContent() {
  const navigate = useNavigate();
  const {
    currentStep,
    goNext,
    goBack,
    close,
    canProceed,
    stepOverride,
    isResumeUploading,
    isProfileSaving,
    saveError,
    clearError,
    refetchProfileStatus,
  } = useOnboardingContext();

  const currentIndex = ONBOARDING_STEPS.indexOf(currentStep);
  const isFirstStep = currentIndex === 0;
  const isLastStep = currentIndex === ONBOARDING_STEPS.length - 1;
  const isSaving = isResumeUploading || isProfileSaving;

  const effectiveCanProceed = stepOverride ? stepOverride.canProceed : canProceed;
  const handleNext = useCallback(async () => {
    if (stepOverride?.onNext) {
      // Step override handles save/validation; returns true on success.
      // Navigation is always owned here so we never accidentally skip a step.
      const succeeded = await stepOverride.onNext();
      if (!succeeded) return; // Save failed — stay on current step (saveError is set)
    }

    if (isLastStep) {
      await refetchProfileStatus();
      close();
      navigate('/dashboard');
    } else {
      goNext();
    }
  }, [stepOverride, isLastStep, navigate, close, goNext, refetchProfileStatus]);

  const renderStep = () => {
    switch (currentStep) {
      case 'welcome':
        return <WelcomeStep />;
      case 'upload_resume':
        return <UploadResumeStep />;
      case 'review_profile':
        return <ReviewProfileStep />;
      case 'connect_mcp':
        return <ConnectMCPStep />;
      case 'add_skills':
        return <AddSkillsStep />;
      case 'app_tour':
        return <AppTourStep />;
      default:
        return null;
    }
  };

  return (
    <div
      className="flex flex-col h-full min-h-0"
      data-testid="onboarding-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="onboarding-title"
      aria-describedby="onboarding-description"
    >
      {/* Header with progress */}
      <header className="flex-shrink-0 border-b border-border px-6 py-4">
        <h1 id="onboarding-title" className="sr-only">Set up your profile</h1>
        <ProgressIndicator
          currentStep={currentStep}
          steps={ONBOARDING_STEPS}
        />
        <p
          id="onboarding-description"
          className="sr-only"
        >
          Step {currentIndex + 1} of {ONBOARDING_STEPS.length}
        </p>
      </header>

      {/* Error banner */}
      {saveError && (
        <div
          role="alert"
          className="flex-shrink-0 mx-6 mt-4 p-4 rounded-lg border border-error/50 bg-error/20 text-error"
        >
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 flex-shrink-0 mt-0.5" aria-hidden />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium">{saveError.message}</p>
              <div className="mt-2 flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={clearError}
                  className="gap-1.5 border-error/50 text-error hover:bg-error/20"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Retry
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Step content - scrollable */}
      <div
        className={cn(
          'flex-1 overflow-y-auto scrollbar-hide relative',
          saveError && 'mt-2'
        )}
      >
        <div className="p-6 relative">
          {isSaving && (
            <div
              className="absolute inset-0 z-10 flex items-center justify-center bg-background/80 backdrop-blur-sm rounded-lg"
              aria-live="polite"
              aria-busy="true"
            >
              <div className="flex flex-col items-center gap-3">
                <Spinner size="lg" />
                <p className="text-sm text-muted-foreground">
                  {isResumeUploading ? 'Uploading resume…' : 'Saving…'}
                </p>
              </div>
            </div>
          )}
          {renderStep()}
        </div>
      </div>

      {/* Footer with navigation */}
      <DialogFooter className="flex-shrink-0 w-full border-t border-border px-6 py-4 mt-auto justify-between">
        <StepNavigation
          canGoBack={!isFirstStep}
          canGoNext={effectiveCanProceed}
          isLastStep={isLastStep}
          onBack={goBack}
          onNext={handleNext}
          isLoading={isSaving}
          nextLabel={stepOverride?.nextLabel}
          className="w-full"
        />
      </DialogFooter>
    </div>
  );
}

export function OnboardingModal({
  open,
  onClose,
  initialData = {},
}: OnboardingModalProps) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      position="fullscreen"
      dismissible={false}
      className="flex flex-col"
    >
      <OnboardingContextProvider initialData={initialData} onClose={onClose}>
        <DialogContent className="flex-1 flex flex-col p-0 overflow-hidden min-h-0">
          <OnboardingModalContent />
        </DialogContent>
      </OnboardingContextProvider>
    </Dialog>
  );
}
