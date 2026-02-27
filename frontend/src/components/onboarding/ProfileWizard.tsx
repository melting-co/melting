/**
 * Profile Wizard
 *
 * Integration point for the onboarding flow. Renders OnboardingModal when
 * the user's profile is incomplete (shouldShowWizard). Handles route exclusions,
 * modal lifecycle, and completion. Used by App.tsx in SmartLayout.
 *
 * - Trigger: useProfileStatus().shouldShowWizard (App.tsx also checks !user?.isAdmin)
 * - Modal closes when profileComplete becomes true (after onboarding completion)
 * - Excluded routes: /profile, /settings, /onboarding, /connect-mcp
 */

import { useCallback } from 'react';
import { useLocation } from 'react-router-dom';
import { useProfileStatus } from '@/contexts/ProfileStatusContext';
import { OnboardingModal } from './OnboardingModal';

const EXCLUDED_PATHS = ['/profile', '/settings', '/connect-mcp'];

function isExcludedPath(pathname: string): boolean {
  return EXCLUDED_PATHS.some((path) => pathname === path || pathname.startsWith(`${path}/`));
}

export function ProfileWizard() {
  const location = useLocation();
  const { shouldShowWizard, refetch } = useProfileStatus();

  const isExcluded = isExcludedPath(location.pathname);
  const open = shouldShowWizard && !isExcluded;

  const handleClose = useCallback(() => {
    refetch();
  }, [refetch]);

  if (!open) {
    return null;
  }

  return (
    <OnboardingModal
      open={open}
      onClose={handleClose}
    />
  );
}
