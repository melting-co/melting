/**
 * Profile Nudge Banner
 *
 * Non-blocking banner shown on Dashboard when profile is incomplete.
 * - Shows when 3+ key profile fields are missing
 * - Dismissible (stored in localStorage)
 * - Re-shows after 7 days if profile still incomplete
 * - CTA opens chat with /build-profile prompt
 */

import { useState, useEffect, useMemo } from 'react';
import { X, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui';
import { useProfile } from '@/hooks/useProfile';

// Key profile fields to check for completeness
const KEY_PROFILE_FIELDS = ['background', 'top_skills', 'target_roles', 'min_salary', 'pitch'] as const;

// localStorage key for dismissal
const DISMISSAL_KEY = 'profile_nudge_dismissed_at';

// Re-show after 7 days
const DISMISSAL_DURATION_MS = 7 * 24 * 60 * 60 * 1000;

interface ProfileNudgeProps {
  onStartChat?: () => void;
}

export function ProfileNudge({ onStartChat }: ProfileNudgeProps) {
  const { userContext, isLoading } = useProfile();
  const [isDismissed, setIsDismissed] = useState(true); // Start hidden to prevent flash

  // Check localStorage for dismissal on mount
  useEffect(() => {
    const dismissedAt = localStorage.getItem(DISMISSAL_KEY);
    if (dismissedAt) {
      const dismissedTime = parseInt(dismissedAt, 10);
      const now = Date.now();
      // Still within dismissal period
      if (now - dismissedTime < DISMISSAL_DURATION_MS) {
        setIsDismissed(true);
        return;
      }
    }
    setIsDismissed(false);
  }, []);

  // Count missing key fields
  const missingFieldCount = useMemo(() => {
    if (!userContext?.profile) {
      // No profile at all - all fields missing
      return KEY_PROFILE_FIELDS.length;
    }

    const profile = userContext.profile as Record<string, unknown>;
    let missing = 0;

    for (const field of KEY_PROFILE_FIELDS) {
      const value = profile[field];
      // Consider empty arrays and null/undefined as missing
      if (value === null || value === undefined) {
        missing++;
      } else if (Array.isArray(value) && value.length === 0) {
        missing++;
      } else if (typeof value === 'string' && value.trim() === '') {
        missing++;
      }
    }

    return missing;
  }, [userContext?.profile]);

  // Clear dismissal when profile becomes complete
  useEffect(() => {
    if (missingFieldCount < 3) {
      localStorage.removeItem(DISMISSAL_KEY);
    }
  }, [missingFieldCount]);

  const handleDismiss = () => {
    localStorage.setItem(DISMISSAL_KEY, Date.now().toString());
    setIsDismissed(true);
  };

  const handleCompleteProfile = () => {
    // TODO: Open chat with /build-profile prompt
    // For now, navigate to settings
    if (onStartChat) {
      onStartChat();
    } else {
      window.location.href = '/settings';
    }
  };

  // Don't render if:
  // - Loading
  // - Dismissed
  // - Profile is mostly complete (less than 3 missing fields)
  if (isLoading || isDismissed || missingFieldCount < 3) {
    return null;
  }

  return (
    <div className="mb-4 p-4 rounded-lg border border-accent/30 bg-accent/10 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <Sparkles className="h-5 w-5 text-accent flex-shrink-0" />
        <div>
          <p className="text-sm text-foreground font-medium">
            Complete your profile to get better job matches
          </p>
          <p className="text-xs text-muted-foreground mt-0.5">
            Chat with the AI assistant or visit Settings to fill in your details.
          </p>
        </div>
      </div>
      <div className="flex items-center gap-2 flex-shrink-0">
        <Button
          size="sm"
          onClick={handleCompleteProfile}
        >
          Complete Profile
        </Button>
        <button
          onClick={handleDismiss}
          className="p-1.5 rounded-md hover:bg-surface text-muted-foreground hover:text-muted-foreground transition-colors cursor-pointer"
          aria-label="Dismiss"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
