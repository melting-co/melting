/**
 * Set Password Page
 *
 * Mandatory password change page shown when user.mustChangePassword is true.
 * User must change from their temporary password (from invite) to a new secure password.
 */

import { useState } from 'react';
import { CheckCircle2, Circle, Eye, EyeOff } from 'lucide-react';
import { Button, Input } from '@/components/ui';
import { API_ENDPOINTS } from '@/lib/constants';
import { useAuth } from '@/contexts/AuthContext';

// Password requirements - keep in sync with backend auth_utils.py
const PASSWORD_REQUIREMENTS = [
  { id: 'length', label: 'At least 12 characters', check: (p: string) => p.length >= 12 },
  { id: 'uppercase', label: 'One uppercase letter', check: (p: string) => /[A-Z]/.test(p) },
  { id: 'lowercase', label: 'One lowercase letter', check: (p: string) => /[a-z]/.test(p) },
  { id: 'number', label: 'One number', check: (p: string) => /\d/.test(p) },
  { id: 'special', label: 'One special character', check: (p: string) => /[!@#$%^&*(),.?":{}|<>]/.test(p) },
];

export function SetPasswordPage() {
  const { refetchUser } = useAuth();

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  // Check all requirements
  const requirementsMet = PASSWORD_REQUIREMENTS.map((req) => ({
    ...req,
    met: req.check(newPassword),
  }));
  const allRequirementsMet = requirementsMet.every((r) => r.met);
  const passwordsMatch = newPassword === confirmPassword && confirmPassword.length > 0;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    // Validate passwords match
    if (!passwordsMatch) {
      setError('Passwords do not match');
      return;
    }

    // Validate all requirements met
    if (!allRequirementsMet) {
      setError('Password does not meet all requirements');
      return;
    }

    // Validate not same as current
    if (newPassword === currentPassword) {
      setError('New password must be different from current password');
      return;
    }

    setIsSubmitting(true);

    try {
      const response = await fetch(API_ENDPOINTS.AUTH.CHANGE_PASSWORD, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });

      const data = await response.json();

      if (response.ok && data.status === 'success') {
        // Refetch user to update mustChangePassword flag
        await refetchUser();
      } else {
        setError(data.message || 'Failed to set password');
      }
    } catch {
      setError('Failed to set password. Please try again.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center px-4">
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="flex flex-col items-center gap-2 mb-12">
          <div className="flex items-center">
            <img src="/melting-logo.svg" alt="Melting" className="h-12 w-12" />
            <h1 className="text-2xl font-semibold text-primary -ml-0.5">elting</h1>
          </div>
        </div>

        <div className="text-center mb-8">
          <h2 className="text-lg font-medium text-primary mb-2">Set your password</h2>
          <p className="text-sm text-muted-foreground">
            Please create a secure password for your account. You'll use this to sign in from now on.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="relative">
            <Input
              type={showCurrentPassword ? 'text' : 'password'}
              label="Current password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Enter the password from your invite email"
              autoComplete="current-password"
              autoFocus
            />
            <button
              type="button"
              tabIndex={-1}
              onClick={() => setShowCurrentPassword(!showCurrentPassword)}
              className="absolute right-3 top-[34px] text-muted-foreground hover:text-foreground"
            >
              {showCurrentPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>

          <div className="relative">
            <Input
              type={showNewPassword ? 'text' : 'password'}
              label="New password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="Enter new password"
              autoComplete="new-password"
            />
            <button
              type="button"
              tabIndex={-1}
              onClick={() => setShowNewPassword(!showNewPassword)}
              className="absolute right-3 top-[34px] text-muted-foreground hover:text-foreground"
            >
              {showNewPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>

          {/* Password requirements checklist */}
          <div className="rounded-lg border border-border bg-surface p-4">
            <p className="text-xs font-medium text-muted-foreground mb-3">Password requirements:</p>
            <ul className="space-y-2">
              {requirementsMet.map((req) => (
                <li key={req.id} className="flex items-center gap-2 text-sm">
                  {req.met ? (
                    <CheckCircle2 className="h-4 w-4 text-success flex-shrink-0" />
                  ) : (
                    <Circle className="h-4 w-4 text-muted-foreground flex-shrink-0" />
                  )}
                  <span className={req.met ? 'text-success' : 'text-muted-foreground'}>
                    {req.label}
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div className="relative">
            <Input
              type={showConfirmPassword ? 'text' : 'password'}
              label="Confirm password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Confirm new password"
              autoComplete="new-password"
              error={error}
            />
            <button
              type="button"
              tabIndex={-1}
              onClick={() => setShowConfirmPassword(!showConfirmPassword)}
              className="absolute right-3 top-[34px] text-muted-foreground hover:text-foreground"
            >
              {showConfirmPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>

          {/* Passwords match indicator */}
          {confirmPassword.length > 0 && (
            <div className="flex items-center gap-2 text-sm">
              {passwordsMatch ? (
                <>
                  <CheckCircle2 className="h-4 w-4 text-success" />
                  <span className="text-success">Passwords match</span>
                </>
              ) : (
                <>
                  <Circle className="h-4 w-4 text-error" />
                  <span className="text-error">Passwords do not match</span>
                </>
              )}
            </div>
          )}

          <Button
            type="submit"
            className="w-full"
            disabled={isSubmitting || !currentPassword || !allRequirementsMet || !passwordsMatch}
          >
            {isSubmitting ? 'Setting password...' : 'Set password'}
          </Button>
        </form>
      </div>
    </div>
  );
}
