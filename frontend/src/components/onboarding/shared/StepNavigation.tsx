/**
 * StepNavigation
 *
 * Back/Next navigation controls for the onboarding modal. Renders Back and
 * Next buttons with appropriate disabled states (e.g. Back disabled on first
 * step, Next may show "Finish" on last step). Handles keyboard navigation.
 */

import { Button } from '@/components/ui';
import { ChevronLeft, Loader2 } from 'lucide-react';

export interface StepNavigationProps {
  /** Whether the Back button should be shown/enabled. */
  canGoBack: boolean;
  /** Whether the Next button should be enabled. */
  canGoNext: boolean;
  /** Whether this is the final step (Next becomes "Done"). */
  isLastStep: boolean;
  /** Callback when Back is clicked. */
  onBack: () => void;
  /** Callback when Next/Finish is clicked. */
  onNext: () => void;
  /** Optional loading state for Next (e.g. during save). */
  isLoading?: boolean;
  /** Custom label for the Next button (overrides default "Next"/"Done"). */
  nextLabel?: string;
  /** Optional class name for styling. */
  className?: string;
}

export function StepNavigation({
  canGoBack,
  canGoNext,
  isLastStep,
  onBack,
  onNext,
  isLoading = false,
  nextLabel,
  className,
}: StepNavigationProps) {
  return (
    <div
      className={className}
      data-testid="step-navigation"
      role="group"
      aria-label="Step navigation"
    >
      <div className="flex items-center justify-between gap-4">
        <div>
          {canGoBack && (
            <Button
              type="button"
              variant="ghost"
              onClick={onBack}
              disabled={isLoading}
              className="gap-1.5"
            >
              <ChevronLeft className="h-4 w-4" />
              Back
            </Button>
          )}
        </div>
        <Button
          type="button"
          onClick={onNext}
          disabled={!canGoNext || isLoading}
          className="min-w-[100px] gap-2"
        >
          {isLoading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              Saving…
            </>
          ) : nextLabel ? (
            nextLabel
          ) : isLastStep ? (
            'Done'
          ) : (
            'Next'
          )}
        </Button>
      </div>
    </div>
  );
}
