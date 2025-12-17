import { useState, useEffect } from 'react';
import { Header } from '@/components/layout/Header';
import { useSettings } from '@/hooks/useSettings';
import { ResumeSection } from '@/components/settings/ResumeSection';
import { ConnectedAccountsSection } from '@/components/settings/ConnectedAccountsSection';
import { SecuritySection } from '@/components/settings/SecuritySection';
import { UsageSection } from '@/components/settings/UsageSection';
import { ProfileSection } from '@/components/settings/ProfileSection';
import { JobPreferencesSection } from '@/components/settings/JobPreferencesSection';
import { SkillsSection } from '@/components/settings/SkillsSection';
import { EmailPreferencesSection } from '@/components/settings/EmailPreferencesSection';
import { TemplatesSection } from '@/components/settings/TemplatesSection';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import type { Profile, JobPreferences, EmailPreferences } from '@/types/settings';

interface SettingsPageProps {
  onNavigate: (tab: 'dashboard' | 'settings' | 'admin' | 'reports') => void;
  activeTab: 'dashboard' | 'settings' | 'admin' | 'reports';
  isAdmin?: boolean;
}

export function SettingsPage({ onNavigate, activeTab, isAdmin = false }: SettingsPageProps) {
  const {
    details,
    resumeInfo,
    gmailStatus,
    isLoading,
    isSaving,
    error,
    updateDetails,
    uploadResume,
    downloadResume,
    deleteResume,
    connectGmail,
    disconnectGmail,
  } = useSettings();

  // Local state for form editing
  const [localProfile, setLocalProfile] = useState<Profile>({});
  const [localJobPrefs, setLocalJobPrefs] = useState<JobPreferences>({
    titles: [],
    locations: [],
  });
  const [localSkills, setLocalSkills] = useState<string[]>([]);
  const [localEmailPrefs, setLocalEmailPrefs] = useState<EmailPreferences>({
    tone: 'professional',
  });
  const [hasChanges, setHasChanges] = useState(false);

  // Initialize local state from details
  useEffect(() => {
    if (details) {
      setLocalProfile(details.profile || {});
      setLocalJobPrefs(details.job_preferences);
      setLocalSkills(details.skills);
      setLocalEmailPrefs(details.email_preferences);
      setHasChanges(false);
    }
  }, [details]);

  const handleProfileChange = (profile: Profile) => {
    setLocalProfile(profile);
    setHasChanges(true);
  };

  const handleJobPrefsChange = (jobPrefs: JobPreferences) => {
    setLocalJobPrefs(jobPrefs);
    setHasChanges(true);
  };

  const handleSkillsChange = (skills: string[]) => {
    setLocalSkills(skills);
    setHasChanges(true);
  };

  const handleEmailPrefsChange = (emailPrefs: EmailPreferences) => {
    setLocalEmailPrefs(emailPrefs);
    setHasChanges(true);
  };

  const handleSave = async () => {
    const success = await updateDetails({
      profile: localProfile,
      job_preferences: localJobPrefs,
      skills: localSkills,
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

        <ResumeSection
          resumeInfo={resumeInfo}
          onUpload={uploadResume}
          onDownload={downloadResume}
          onDelete={deleteResume}
          isSaving={isSaving}
        />

        <ConnectedAccountsSection
          gmailStatus={gmailStatus}
          onConnect={connectGmail}
          onDisconnect={disconnectGmail}
          isSaving={isSaving}
        />

        <SecuritySection />

        <ProfileSection
          profile={localProfile}
          onChange={handleProfileChange}
        />

        <JobPreferencesSection
          preferences={localJobPrefs}
          onChange={handleJobPrefsChange}
        />

        <SkillsSection skills={localSkills} onChange={handleSkillsChange} />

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
