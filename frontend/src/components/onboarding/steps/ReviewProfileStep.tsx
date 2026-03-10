/**
 * ReviewProfileStep
 *
 * Step 3 in the onboarding flow. Simplified to collect only 3 fields:
 * First Name, Last Name, and LinkedIn URL. All fields are required.
 * Saves profile via stepOverride on Next.
 */

import { useState, useEffect, useCallback } from 'react';
import { Lightbulb } from 'lucide-react';
import { useOnboardingContext } from '../context';

export function ReviewProfileStep() {
  const { userContext, updateData, saveProfile, setStepOverride, clearError } =
    useOnboardingContext();

  // ─── Form state ─────────────────────────────────────────────────────────────
  const [firstName, setFirstName] = useState(String(userContext?.first_name ?? ''));
  const [lastName, setLastName] = useState(String(userContext?.last_name ?? ''));
  const [linkedinUrl, setLinkedinUrl] = useState(String(userContext?.linkedin_url ?? ''));
  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});

  // Sync form when userContext loads
  useEffect(() => {
    setFirstName(String(userContext?.first_name ?? ''));
    setLastName(String(userContext?.last_name ?? ''));
    setLinkedinUrl(String(userContext?.linkedin_url ?? ''));
  }, [userContext]);

  // ─── Validation & submission ─────────────────────────────────────────────────

  const canProceed =
    firstName.trim() !== '' &&
    lastName.trim() !== '' &&
    linkedinUrl.trim() !== '';

  const validate = useCallback((): string | null => {
    const errors: Record<string, string> = {};
    if (!firstName.trim()) errors.first_name = 'First name is required';
    if (!lastName.trim()) errors.last_name = 'Last name is required';
    if (!linkedinUrl.trim()) errors.linkedin_url = 'LinkedIn URL is required';
    setValidationErrors(errors);
    return Object.keys(errors).length > 0 ? Object.values(errors)[0]! : null;
  }, [firstName, lastName, linkedinUrl]);

  const handleNext = useCallback(async (): Promise<boolean> => {
    clearError();
    const err = validate();
    if (err) return false;

    updateData({ profileReviewed: true });

    return await saveProfile({
      first_name: firstName.trim(),
      last_name: lastName.trim(),
      linkedin_url: linkedinUrl.trim(),
    });
  }, [firstName, lastName, linkedinUrl, validate, updateData, saveProfile, clearError]);

  useEffect(() => {
    setStepOverride({ canProceed, onNext: handleNext });
    return () => setStepOverride(null);
  }, [canProceed, handleNext, setStepOverride]);

  // ─── Render ──────────────────────────────────────────────────────────────────

  return (
    <div data-step="review_profile" className="space-y-6">
      {/* Heading */}
      <div>
        <h2 className="text-lg font-semibold text-foreground mb-1">
          A Few Quick Details
        </h2>
        <p className="text-sm text-muted-foreground">
          Just the basics — you can fine-tune everything later in Claude.
        </p>
      </div>

      {/* Form fields */}
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label htmlFor="firstName" className="block text-sm font-medium text-foreground mb-1.5">
              First Name <span className="text-error">*</span>
            </label>
            <input
              id="firstName"
              type="text"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              placeholder="First name"
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 focus:border-accent"
            />
            {validationErrors.first_name && (
              <p className="text-xs text-error mt-1">{validationErrors.first_name}</p>
            )}
          </div>
          <div>
            <label htmlFor="lastName" className="block text-sm font-medium text-foreground mb-1.5">
              Last Name <span className="text-error">*</span>
            </label>
            <input
              id="lastName"
              type="text"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              placeholder="Last name"
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 focus:border-accent"
            />
            {validationErrors.last_name && (
              <p className="text-xs text-error mt-1">{validationErrors.last_name}</p>
            )}
          </div>
        </div>

        <div>
          <label htmlFor="linkedinUrl" className="block text-sm font-medium text-foreground mb-1.5">
            LinkedIn URL <span className="text-error">*</span>
          </label>
          <input
            id="linkedinUrl"
            type="url"
            value={linkedinUrl}
            onChange={(e) => setLinkedinUrl(e.target.value)}
            placeholder="https://linkedin.com/in/yourprofile"
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-accent/50 focus:border-accent"
          />
          {validationErrors.linkedin_url && (
            <p className="text-xs text-error mt-1">{validationErrors.linkedin_url}</p>
          )}
        </div>
      </div>

      {/* Info tip */}
      <div className="flex gap-3 rounded-lg border border-amber-500/20 bg-amber-500/10 p-4">
        <Lightbulb className="w-4 h-4 text-amber-500 mt-0.5 shrink-0" />
        <p className="text-xs text-muted-foreground">
          After setup, Claude will help you fill out your full profile — skills,
          preferences, target roles, and more. Just ask!
        </p>
      </div>
    </div>
  );
}
