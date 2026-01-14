/**
 * Profile Wizard Modal
 *
 * Non-dismissible modal shown when user's profile is incomplete.
 * - First-time users (account < 5 min old): Welcome message
 * - Returning users: "Missing fields" checklist
 *
 * Directs user to Settings page to complete profile.
 * Auto-closes when profileComplete becomes true.
 */

import { useNavigate, useLocation } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Circle, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { useProfileStatus } from '@/contexts/ProfileStatusContext';

// Human-readable labels for missing fields - actionable descriptions
const FIELD_LABELS: Record<string, string> = {
  first_name: 'Add your first name',
  last_name: 'Add your last name',
  linkedin_url: 'Add your LinkedIn profile URL',
  resume: 'Upload your resume',
  gmail_connected: 'Connect your Gmail account',
  experience_years: 'Enter your years of experience',
  skills: 'Add at least one skill',
  target_roles: 'Add your target job titles',
  salary_min: 'Set your minimum salary',
  remote_preference: 'Select your remote work preference',
  location_preferences: 'Add your preferred locations',
  company_preferences: 'Set company size or industry preferences',
};

export function ProfileWizard() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuth();
  const { missingFields, shouldShowWizard } = useProfileStatus();

  // Don't render if wizard shouldn't be shown
  if (!shouldShowWizard) {
    return null;
  }

  // Don't show wizard on settings page - let user fill in their profile
  if (location.pathname === '/settings') {
    return null;
  }

  // Determine if first login (account created within last 5 minutes)
  const isFirstLogin = user?.createdAt
    ? Date.now() - new Date(user.createdAt).getTime() < 5 * 60 * 1000
    : false;

  const handleGoToSettings = () => {
    navigate('/settings');
  };

  return (
    <div
      className="fixed inset-0 z-50"
      role="dialog"
      aria-modal="true"
      aria-labelledby="wizard-title"
    >
      {/* Backdrop - no click to dismiss */}
      <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" />

      {/* Modal content */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-md">
        <div className="bg-background rounded-xl border border-border shadow-xl overflow-hidden">
          {/* Header */}
          <div className="p-6 pb-4">
            {isFirstLogin ? (
              <>
                <div className="flex items-center gap-2 mb-3">
                  <Sparkles className="h-5 w-5 text-accent" />
                  <h2 id="wizard-title" className="text-xl font-semibold text-primary">
                    Welcome to Melting!
                  </h2>
                </div>
                <p className="text-secondary">
                  We're excited to help you land your dream job. Let's get your profile set up so we can find the best opportunities for you.
                </p>
              </>
            ) : (
              <>
                <h2 id="wizard-title" className="text-xl font-semibold text-primary mb-2">
                  Complete your profile
                </h2>
                <p className="text-secondary">
                  Your profile is missing some information. Please complete the following to unlock all features.
                </p>
              </>
            )}
          </div>

          {/* Missing fields checklist */}
          <div className="px-6 pb-4">
            <div className="rounded-lg border border-border bg-surface p-4">
              <p className="text-xs font-medium text-muted mb-3 uppercase tracking-wide">
                {isFirstLogin ? 'To get started' : 'To do'}
              </p>
              <ul className="space-y-2">
                {missingFields.map((field) => (
                  <li key={field} className="flex items-center gap-2 text-sm">
                    <Circle className="h-4 w-4 text-muted flex-shrink-0" />
                    <span className="text-secondary">
                      {FIELD_LABELS[field] || field}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Footer */}
          <div className="p-6 pt-2 border-t border-border bg-elevated/50">
            <Button
              onClick={handleGoToSettings}
              className="w-full"
            >
              Go to Settings
              <ArrowRight className="h-4 w-4 ml-2" />
            </Button>
            <p className="text-xs text-muted text-center mt-3">
              This modal will close automatically once your profile is complete.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
