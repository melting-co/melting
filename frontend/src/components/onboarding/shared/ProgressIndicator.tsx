/**
 * ProgressIndicator
 *
 * Visual indicator showing the user's progress through the onboarding steps.
 * Displays step dots and progress bar. Used in the OnboardingModal header
 * to orient the user within the flow.
 */

import { Check } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { StepId } from '../types';

const STEP_LABELS: Record<StepId, string> = {
  welcome: 'Welcome',
  upload_resume: 'Upload',
  review_profile: 'Profile',
  connect_mcp: 'Connect',
  add_skills: 'Skills',
  app_tour: 'Tour',
};

export interface ProgressIndicatorProps {
  /** Current step ID. */
  currentStep: StepId;
  /** All step IDs in order. */
  steps: readonly StepId[];
  /** Optional class name for styling. */
  className?: string;
}

export function ProgressIndicator({
  currentStep,
  steps,
  className,
}: ProgressIndicatorProps) {
  const currentIndex = steps.indexOf(currentStep);

  return (
    <div
      className={className}
      data-testid="progress-indicator"
      role="progressbar"
      aria-valuenow={currentIndex + 1}
      aria-valuemin={1}
      aria-valuemax={steps.length}
      aria-label={`Step ${currentIndex + 1} of ${steps.length}`}
    >
      <div className="flex items-center gap-2">
        {steps.map((stepId, idx) => {
          const isComplete = idx < currentIndex;
          const isCurrent = idx === currentIndex;
          const isLast = idx === steps.length - 1;

          return (
            <div key={stepId} className="flex items-center flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-shrink-0">
                <span
                  className={cn(
                    'flex h-8 w-8 items-center justify-center rounded-full text-xs font-medium transition-colors',
                    isComplete && 'bg-accent text-white',
                    isCurrent && 'bg-accent text-white ring-2 ring-accent/30',
                    !isComplete && !isCurrent && 'bg-elevated text-muted-foreground'
                  )}
                >
                  {isComplete ? (
                    <Check className="h-4 w-4" aria-hidden />
                  ) : (
                    idx + 1
                  )}
                </span>
                <span
                  className={cn(
                    'text-sm font-medium hidden sm:inline',
                    isCurrent ? 'text-foreground' : 'text-muted-foreground'
                  )}
                >
                  {STEP_LABELS[stepId]}
                </span>
              </div>
              {!isLast && (
                <div
                  className={cn(
                    'mx-2 h-0.5 flex-1 min-w-[20px]',
                    isComplete ? 'bg-accent' : 'bg-elevated'
                  )}
                  aria-hidden
                />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
