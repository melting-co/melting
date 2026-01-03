import { useState, useEffect } from 'react';
import { Header } from '@/components/layout/Header';
import { useSettings } from '@/hooks/useSettings';
import { ConnectedAccountsSection } from '@/components/settings/ConnectedAccountsSection';
import { SecuritySection } from '@/components/settings/SecuritySection';
import { UsageSection } from '@/components/settings/UsageSection';
import { EmailPreferencesSection } from '@/components/settings/EmailPreferencesSection';
import { TemplatesSection } from '@/components/settings/TemplatesSection';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import type { EmailPreferences } from '@/types/settings';

interface SettingsPageProps {
  onNavigate: (tab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt') => void;
  activeTab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt';
  isAdmin?: boolean;
}

export function SettingsPage({ onNavigate, activeTab, isAdmin = false }: SettingsPageProps) {
  const {
    details,
    gmailStatus,
    isLoading,
    isSaving,
    error,
    updateDetails,
    connectGmail,
    disconnectGmail,
  } = useSettings();

  // Local state for form editing
  const [localEmailPrefs, setLocalEmailPrefs] = useState<EmailPreferences>({
    tone: 'professional',
  });
  const [hasChanges, setHasChanges] = useState(false);

  // Initialize local state from details
  useEffect(() => {
    if (details) {
      setLocalEmailPrefs(details.email_preferences);
      setHasChanges(false);
    }
  }, [details]);

  const handleEmailPrefsChange = (emailPrefs: EmailPreferences) => {
    setLocalEmailPrefs(emailPrefs);
    setHasChanges(true);
  };

  const handleSave = async () => {
    if (!details) return;
    const success = await updateDetails({
      profile: details.profile,
      job_preferences: details.job_preferences,
      skills: details.skills,
      email_preferences: localEmailPrefs,
    });
    if (success) {
      setHasChanges(false);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-background">
        <Header onNavigate={onNavigate} activeTab={activeTab} isAdmin={isAdmin} />
        <main className="max-w-3xl mx-auto p-6 flex items-center justify-center min-h-[400px]">
          <Spinner size="lg" />
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <Header onNavigate={onNavigate} activeTab={activeTab} isAdmin={isAdmin} />
      <main className="max-w-3xl mx-auto p-6 space-y-6">
        <h2 className="text-2xl font-semibold text-primary">Settings</h2>

        {error && (
          <div className="rounded-md bg-error/10 border border-error/20 p-4 text-sm text-error">
            {error}
          </div>
        )}

        <ConnectedAccountsSection
          gmailStatus={gmailStatus}
          onConnect={connectGmail}
          onDisconnect={disconnectGmail}
          isSaving={isSaving}
        />

        <SecuritySection />

        <EmailPreferencesSection
          preferences={localEmailPrefs}
          onChange={handleEmailPrefsChange}
        />

        <div className="flex justify-end pt-4 pb-6">
          <Button onClick={handleSave} disabled={!hasChanges || isSaving}>
            {isSaving ? 'Saving...' : 'Save Changes'}
          </Button>
        </div>

        <TemplatesSection isAdmin={isAdmin} />

        <UsageSection />

      </main>
    </div>
  );
}
