import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Plus,
  X,
  ExternalLink,
  ChevronDown,
  Edit2,
  Loader2,
  CheckCircle,
  AlertCircle,
  FileText,
  Zap,
  Mail,
  Globe,
  Copy,
  Sparkles,
  ClipboardList,
  Download,
  Sun,
  Moon,
  Coins,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { Button, Input, Badge } from '@/components/ui';
import {
  useGmailStatus,
  useGmailConnect,
  useGmailDisconnect,
  useGmailTestRequest,
  useTemplates,
  useTemplateMutations,
  useTemplatePlaceholders,
  useSequenceTemplates,
  useSequenceTemplateMutations,
  useMcpOAuthConsents,
  useProfile,
  useCredits,
} from '@/hooks';
import { useProfileStatus } from '@/contexts/ProfileStatusContext';
import type { SequenceStepTemplate } from '@/hooks';
import type { Template, TemplateCategory, CreateTemplateRequest, UpdateTemplateRequest } from '@/types';
import { cn } from '@/lib/utils';
import { MCP_SERVER_URL } from '@/lib/mcp-content';
import { useTheme } from '@/contexts/ThemeContext';

export function SettingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [gmailNotification, setGmailNotification] = useState<'connected' | 'error' | null>(null);

  // Profile status for onboarding wizard auto-close
  const { refetch: refetchProfileStatus } = useProfileStatus();

  // Check for Gmail OAuth callback result
  const gmailParam = searchParams.get('gmail');

  useEffect(() => {
    if (gmailParam === 'connected' || gmailParam === 'error') {
      setGmailNotification(gmailParam);
      // Clear the query param from URL without reload
      searchParams.delete('gmail');
      setSearchParams(searchParams, { replace: true });

      // Gmail connection affects profile completeness
      if (gmailParam === 'connected') {
        refetchProfileStatus();
      }

      // Auto-dismiss notification after 5 seconds
      const timer = setTimeout(() => setGmailNotification(null), 5000);
      return () => clearTimeout(timer);
    }
  }, [gmailParam, searchParams, setSearchParams, refetchProfileStatus]);

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-2xl font-bold text-foreground mb-1">Settings</h1>
        <p className="text-sm text-muted-foreground mb-8">Connect your tools and configure how Melting works for you.</p>
      </motion.div>

      {/* Gmail OAuth notification */}
      {gmailNotification && (
        <div
          className={`mb-4 p-3 rounded-lg flex items-center gap-2 ${
            gmailNotification === 'connected'
              ? 'bg-success/20 border border-success/30'
              : 'bg-error/20 border border-error/30'
          }`}
        >
          {gmailNotification === 'connected' ? (
            <>
              <CheckCircle className="h-4 w-4 text-success" />
              <span className="text-sm text-success">Gmail connected successfully!</span>
            </>
          ) : (
            <>
              <AlertCircle className="h-4 w-4 text-error" />
              <span className="text-sm text-error">Failed to connect Gmail. Please try again.</span>
            </>
          )}
          <button
            onClick={() => setGmailNotification(null)}
            className="ml-auto text-muted-foreground hover:text-foreground cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <Tabs defaultValue="connectors">
        <TabsList className="bg-secondary mb-8">
          <TabsTrigger value="connectors"><Zap className="w-4 h-4 mr-1.5" /> Connectors</TabsTrigger>
          <TabsTrigger value="templates"><FileText className="w-4 h-4 mr-1.5" /> Templates</TabsTrigger>
          <TabsTrigger value="application-defaults"><ClipboardList className="w-4 h-4 mr-1.5" /> Application Defaults</TabsTrigger>
          <TabsTrigger value="appearance"><Sun className="w-4 h-4 mr-1.5" /> Appearance</TabsTrigger>
          <TabsTrigger value="credits"><Coins className="w-4 h-4 mr-1.5" /> Credits</TabsTrigger>
        </TabsList>

        <TabsContent value="connectors">
          <ConnectionsTab onRefetchProfileStatus={refetchProfileStatus} />
        </TabsContent>

        <TabsContent value="templates">
          <TemplatesTab />
        </TabsContent>

        <TabsContent value="application-defaults">
          <ApplicationDefaultsTab />
        </TabsContent>

        <TabsContent value="appearance">
          <AppearanceTab />
        </TabsContent>

        <TabsContent value="credits">
          <CreditsTab />
        </TabsContent>
      </Tabs>
    </div>
  );
}

interface ConnectionsTabProps {
  onRefetchProfileStatus: () => Promise<void>;
}

function ConnectionsTab({ onRefetchProfileStatus }: ConnectionsTabProps) {
  const { isConnected, email, isLoading: statusLoading, refetch } = useGmailStatus();
  const { connect, isConnecting } = useGmailConnect();
  const { disconnect, isDisconnecting } = useGmailDisconnect();
  const { requestStatus, isLoading: requestLoading, isSubmitting, submitRequest } = useGmailTestRequest();

  const handleDisconnect = async () => {
    const success = await disconnect();
    if (success) {
      refetch();
      await onRefetchProfileStatus();
    }
  };

  const handleRequestAccess = async () => {
    await submitRequest();
  };

  const gmailLoading = statusLoading || requestLoading;

  const renderGmailAction = () => {
    if (gmailLoading) {
      return <Loader2 className="h-4 w-4 animate-spin text-muted-foreground ml-auto" />;
    }
    if (isConnected) {
      return (
        <div className="flex items-center gap-2 ml-auto">
          <Badge className="bg-success/15 text-success border-success/30 text-xs">Connected</Badge>
          <Button
            variant="ghost"
            size="sm"
            className="text-error opacity-0 group-hover:opacity-100 transition-opacity"
            onClick={handleDisconnect}
            disabled={isDisconnecting}
          >
            {isDisconnecting ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Disconnect'}
          </Button>
        </div>
      );
    }
    if (requestStatus === 'resolved') {
      return (
        <Button size="sm" variant="outline" onClick={connect} disabled={isConnecting} className="ml-auto">
          {isConnecting ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : null}
          Connect Gmail
        </Button>
      );
    }
    if (requestStatus === 'pending') {
      return <Badge className="bg-warning/15 text-warning border-warning/30 text-xs ml-auto">Request Pending</Badge>;
    }
    return (
      <Button size="sm" variant="outline" onClick={handleRequestAccess} disabled={isSubmitting} className="ml-auto">
        {isSubmitting ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : null}
        Request Gmail Access
      </Button>
    );
  };

  const getGmailSubtext = () => {
    if (isConnected && email) return email;
    if (requestStatus === 'pending') return 'Your request is being reviewed';
    if (requestStatus === 'resolved') return 'Access approved — connect your Gmail account';
    return 'Send and receive emails through Melting';
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* Integrations */}
      <div>
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase mb-3">Integrations</h3>
        <div className="space-y-3">
          {/* AI Assistant (MCP) */}
          <AiAssistantIntegrationCard />

          {/* Gmail */}
          <div className="glass-card p-4 flex items-center justify-between hover:border-primary/30 transition-all group">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-lg bg-secondary flex items-center justify-center">
                <Mail className="w-4 h-4 text-destructive" />
              </div>
              <div>
                <p className="text-sm font-medium text-foreground">Gmail</p>
                <p className="text-xs text-muted-foreground">{getGmailSubtext()}</p>
              </div>
            </div>
            {renderGmailAction()}
          </div>

          {/* Gmail beta notice (only shown when no request yet) */}
          {!gmailLoading && !isConnected && requestStatus === 'none' && (
            <div className="rounded-lg bg-primary/10 border border-primary/20 px-4 py-3 flex items-start gap-3">
              <Sparkles className="w-4 h-4 text-primary shrink-0 mt-0.5" />
              <p className="text-xs text-muted-foreground">
                <span className="text-foreground font-medium">Limited beta:</span> Gmail integration is currently in limited beta. Access is granted on a first-come, first-served basis.
              </p>
            </div>
          )}

          {/* Chrome Extension */}
          <div className="glass-card p-4 flex items-center justify-between hover:border-primary/30 transition-all">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-lg bg-secondary flex items-center justify-center">
                <Globe className="w-4 h-4 text-amber-500" />
              </div>
              <div>
                <p className="text-sm font-medium text-foreground">Chrome Extension</p>
                <p className="text-xs text-muted-foreground">Auto-fill job applications from your AI chat</p>
              </div>
            </div>
            <div className="flex flex-col items-end gap-1 ml-auto">
              <a href="https://chromewebstore.google.com/detail/melting-auto-apply/mcnodjfgbbnnafhccpeeiffoiapibfaj" target="_blank" rel="noreferrer">
                <Button size="sm" variant="outline" className="text-xs">
                  <ExternalLink className="w-3.5 h-3.5 mr-1.5" /> Install Extension
                </Button>
              </a>
              <a
                href="https://storage.googleapis.com/melting-io-content/extension/melting-extension-latest.zip"
                className="text-xs text-muted-foreground hover:text-primary inline-flex items-center gap-1 transition-colors"
                title="Use if Web Store version is pending review"
              >
                <Download className="w-3 h-3" /> Web Store outdated? Download latest
              </a>
            </div>
          </div>
        </div>
      </div>

      {/* MCP Setup Instructions */}
      <AiAssistantsMcpSection />
    </motion.div>
  );
}

const SELECT_OPTIONS = {
  gender: [
    { value: '', label: 'Not set' },
    { value: 'male', label: 'Male' },
    { value: 'female', label: 'Female' },
    { value: 'non_binary', label: 'Non-binary' },
    { value: 'prefer_not_to_say', label: 'Prefer not to say' },
    { value: 'other', label: 'Other' },
  ],
  race_ethnicity: [
    { value: '', label: 'Not set' },
    { value: 'hispanic_latino', label: 'Hispanic or Latino' },
    { value: 'white', label: 'White' },
    { value: 'black_african_american', label: 'Black or African American' },
    { value: 'asian', label: 'Asian' },
    { value: 'native_american', label: 'American Indian or Alaska Native' },
    { value: 'pacific_islander', label: 'Native Hawaiian or Pacific Islander' },
    { value: 'two_or_more', label: 'Two or more races' },
    { value: 'prefer_not_to_say', label: 'Prefer not to say' },
  ],
  veteran_status: [
    { value: '', label: 'Not set' },
    { value: 'veteran', label: 'I am a veteran' },
    { value: 'not_veteran', label: 'I am not a veteran' },
    { value: 'prefer_not_to_say', label: 'Prefer not to say' },
  ],
  disability_status: [
    { value: '', label: 'Not set' },
    { value: 'yes', label: 'Yes' },
    { value: 'no', label: 'No' },
    { value: 'prefer_not_to_say', label: 'Prefer not to say' },
  ],
  work_authorization: [
    { value: '', label: 'Not set' },
    { value: 'us_citizen', label: 'U.S. Citizen' },
    { value: 'permanent_resident', label: 'Permanent Resident (Green Card)' },
    { value: 'have_visa', label: 'Have work visa' },
    { value: 'require_sponsorship', label: 'Require sponsorship' },
    { value: 'other', label: 'Other' },
  ],
} as const;

function ApplicationDefaultsTab() {
  const { userContext, updateProfile, isUpdating } = useProfile();
  const profile = userContext?.profile;
  const [saved, setSaved] = useState(false);

  const [phoneNumber, setPhoneNumber] = useState('');
  const [currentLocation, setCurrentLocation] = useState('');
  const [gender, setGender] = useState('');
  const [raceEthnicity, setRaceEthnicity] = useState('');
  const [veteranStatus, setVeteranStatus] = useState('');
  const [disabilityStatus, setDisabilityStatus] = useState('');
  const [workAuthorization, setWorkAuthorization] = useState('');
  const [requiresSponsorship, setRequiresSponsorship] = useState<boolean | null>(null);
  const [over18, setOver18] = useState<boolean | null>(null);

  useEffect(() => {
    if (userContext) {
      setPhoneNumber(userContext.phone_number ?? '');
    }
  }, [userContext]);

  useEffect(() => {
    if (profile) {
      setCurrentLocation(profile.current_location ?? '');
      setGender(profile.gender ?? '');
      setRaceEthnicity(profile.race_ethnicity ?? '');
      setVeteranStatus(profile.veteran_status ?? '');
      setDisabilityStatus(profile.disability_status ?? '');
      setWorkAuthorization(profile.work_authorization ?? '');
      setRequiresSponsorship(profile.requires_sponsorship ?? null);
      setOver18(profile.over_18 ?? null);
    }
  }, [profile]);

  const handleSave = async () => {
    const updates: Record<string, string | boolean | null> = {
      phone_number: phoneNumber || null,
      current_location: currentLocation || null,
      gender: gender || null,
      race_ethnicity: raceEthnicity || null,
      veteran_status: veteranStatus || null,
      disability_status: disabilityStatus || null,
      work_authorization: workAuthorization || null,
      requires_sponsorship: requiresSponsorship,
      over_18: over18,
    };

    const success = await updateProfile(updates);
    if (success) {
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    }
  };

  const selectClass = 'w-full px-3 py-2 rounded-lg bg-surface border border-border text-foreground text-sm focus:outline-none focus:border-accent';

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="rounded-lg border border-primary/20 bg-primary/10 p-5 flex items-start gap-3">
        <ClipboardList className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Auto-fill job applications</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            These fields are used to automatically fill EEO/compliance sections on job applications.
            All fields are optional. Your data is only sent to employers when you apply.
          </p>
        </div>
      </div>

      <div className="glass-card p-6 space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <div>
            <label className="text-sm font-medium text-muted-foreground mb-1.5 block">Phone Number</label>
            <Input
              value={phoneNumber}
              onChange={e => setPhoneNumber(e.target.value)}
              placeholder="(555) 123-4567"
              type="tel"
            />
          </div>

          <div>
            <label className="text-sm font-medium text-muted-foreground mb-1.5 block">Current Location</label>
            <Input
              value={currentLocation}
              onChange={e => setCurrentLocation(e.target.value)}
              placeholder="New York, NY"
            />
          </div>

          <div>
            <label className="text-sm font-medium text-muted-foreground mb-1.5 block">Gender</label>
            <select value={gender} onChange={e => setGender(e.target.value)} className={selectClass}>
              {SELECT_OPTIONS.gender.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>

          <div>
            <label className="text-sm font-medium text-muted-foreground mb-1.5 block">Race / Ethnicity</label>
            <select value={raceEthnicity} onChange={e => setRaceEthnicity(e.target.value)} className={selectClass}>
              {SELECT_OPTIONS.race_ethnicity.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>

          <div>
            <label className="text-sm font-medium text-muted-foreground mb-1.5 block">Veteran Status</label>
            <select value={veteranStatus} onChange={e => setVeteranStatus(e.target.value)} className={selectClass}>
              {SELECT_OPTIONS.veteran_status.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>

          <div>
            <label className="text-sm font-medium text-muted-foreground mb-1.5 block">Disability Status</label>
            <select value={disabilityStatus} onChange={e => setDisabilityStatus(e.target.value)} className={selectClass}>
              {SELECT_OPTIONS.disability_status.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>

          <div>
            <label className="text-sm font-medium text-muted-foreground mb-1.5 block">Work Authorization</label>
            <select value={workAuthorization} onChange={e => setWorkAuthorization(e.target.value)} className={selectClass}>
              {SELECT_OPTIONS.work_authorization.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>
        </div>

        <div className="border-t border-border pt-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-foreground">Requires visa sponsorship</p>
              <p className="text-xs text-muted-foreground">Do you need employer visa sponsorship?</p>
            </div>
            <div className="flex gap-2">
              {[{ label: 'Yes', val: true }, { label: 'No', val: false }].map(opt => (
                <button
                  key={String(opt.val)}
                  type="button"
                  onClick={() => setRequiresSponsorship(prev => prev === opt.val ? null : opt.val)}
                  className={cn(
                    'px-3 py-1.5 rounded text-sm transition-colors',
                    requiresSponsorship === opt.val
                      ? 'bg-accent text-white'
                      : 'bg-surface border border-border text-muted-foreground hover:bg-elevated'
                  )}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-foreground">Over 18 years old</p>
              <p className="text-xs text-muted-foreground">Are you 18 years of age or older?</p>
            </div>
            <div className="flex gap-2">
              {[{ label: 'Yes', val: true }, { label: 'No', val: false }].map(opt => (
                <button
                  key={String(opt.val)}
                  type="button"
                  onClick={() => setOver18(prev => prev === opt.val ? null : opt.val)}
                  className={cn(
                    'px-3 py-1.5 rounded text-sm transition-colors',
                    over18 === opt.val
                      ? 'bg-accent text-white'
                      : 'bg-surface border border-border text-muted-foreground hover:bg-elevated'
                  )}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="flex items-center justify-end gap-3 pt-2">
          {saved && (
            <span className="text-sm text-success flex items-center gap-1">
              <CheckCircle className="w-4 h-4" /> Saved
            </span>
          )}
          <Button onClick={handleSave} disabled={isUpdating}>
            {isUpdating ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Saving...
              </>
            ) : (
              'Save Changes'
            )}
          </Button>
        </div>
      </div>
    </motion.div>
  );
}

function AppearanceTab() {
  const { theme, setTheme } = useTheme();

  const options: { value: 'dark' | 'light'; label: string; icon: typeof Moon; description: string }[] = [
    { value: 'dark', label: 'Dark', icon: Moon, description: 'Easy on the eyes' },
    { value: 'light', label: 'Light', icon: Sun, description: 'Classic bright look' },
  ];

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <div className="glass-card p-6">
        <h3 className="text-sm font-medium text-foreground mb-4">Theme</h3>
        <div className="grid grid-cols-2 gap-3">
          {options.map((opt) => {
            const Icon = opt.icon;
            const isActive = theme === opt.value;
            return (
              <button
                key={opt.value}
                onClick={() => setTheme(opt.value)}
                className={cn(
                  'flex items-center gap-3 p-4 rounded-lg border-2 transition-all text-left',
                  isActive
                    ? 'border-primary bg-primary/10'
                    : 'border-border hover:border-muted-foreground/30'
                )}
              >
                <div className={cn(
                  'w-10 h-10 rounded-lg flex items-center justify-center',
                  isActive ? 'bg-primary/20' : 'bg-secondary'
                )}>
                  <Icon className={cn('w-5 h-5', isActive ? 'text-primary' : 'text-muted-foreground')} />
                </div>
                <div>
                  <p className={cn('text-sm font-medium', isActive ? 'text-foreground' : 'text-muted-foreground')}>
                    {opt.label}
                  </p>
                  <p className="text-xs text-muted-foreground">{opt.description}</p>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </motion.div>
  );
}

function CreditsTab() {
  const { credits, isLoading, error } = useCredits();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center gap-2 text-error py-8">
        <AlertCircle className="h-4 w-4" />
        <span className="text-sm">{error}</span>
      </div>
    );
  }

  const balanceDollars = ((credits?.credit_balance_cents ?? 0) / 100).toFixed(2);
  const spentDollars = ((credits?.total_spent_cents ?? 0) / 100).toFixed(2);
  const grantedCents = (credits?.credit_balance_cents ?? 0) + (credits?.total_spent_cents ?? 0);
  const grantedDollars = (grantedCents / 100).toFixed(2);

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-border p-6 bg-surface">
        <h3 className="text-lg font-medium text-foreground mb-4">Credit Balance</h3>
        <div className="grid grid-cols-3 gap-6">
          <div>
            <p className="text-sm text-muted-foreground">Remaining</p>
            <p className="text-2xl font-semibold text-foreground">${balanceDollars}</p>
          </div>
          <div>
            <p className="text-sm text-muted-foreground">Total Spent</p>
            <p className="text-2xl font-semibold text-foreground">${spentDollars}</p>
          </div>
          <div>
            <p className="text-sm text-muted-foreground">Total Granted</p>
            <p className="text-2xl font-semibold text-foreground">${grantedDollars}</p>
          </div>
        </div>
      </div>
    </div>
  );
}

function AiAssistantIntegrationCard() {
  const { consents, isLoading, error, revokeConsent, isRevoking } = useMcpOAuthConsents();

  const hasConnectedClients = consents.length > 0;

  const handleRevoke = async (clientId: string, clientName: string) => {
    if (confirm(`Disconnect ${clientName}? You'll need to reconnect in your AI assistant.`)) {
      await revokeConsent(clientId);
    }
  };

  const formatDate = (dateStr: string): string => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  };

  return (
    <div className="glass-card p-4 hover:border-primary/30 transition-all group">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-secondary flex items-center justify-center">
            <Zap className="w-4 h-4 text-primary" />
          </div>
          <div>
            <p className="text-sm font-medium text-foreground">AI Assistant (MCP)</p>
            <p className="text-xs text-muted-foreground">
              {isLoading ? 'Checking...' : hasConnectedClients
                ? `${consents.length} connected`
                : 'Connect Claude, ChatGPT, or Gemini'}
            </p>
          </div>
        </div>
        {isLoading ? (
          <Loader2 className="h-4 w-4 animate-spin text-muted-foreground ml-auto" />
        ) : hasConnectedClients ? (
          <Badge className="bg-success/15 text-success border-success/30 text-xs ml-auto">Connected</Badge>
        ) : (
          <Badge className="bg-muted text-muted-foreground border-border text-xs ml-auto">Not connected</Badge>
        )}
      </div>

      {/* Show connected clients */}
      {!isLoading && hasConnectedClients && (
        <div className="mt-3 pt-3 border-t border-border space-y-2">
          {consents.map((consent) => (
            <div
              key={consent.client_id}
              className="flex items-center justify-between py-1"
            >
              <div>
                <p className="text-xs font-medium text-foreground">{consent.client_name}</p>
                <p className="text-xs text-muted-foreground">
                  Connected {formatDate(consent.granted_at)}
                </p>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => handleRevoke(consent.client_id, consent.client_name)}
                disabled={isRevoking}
                className="text-error hover:text-error text-xs h-7 opacity-0 group-hover:opacity-100 transition-opacity"
              >
                {isRevoking ? <Loader2 className="h-3 w-3 animate-spin" /> : 'Disconnect'}
              </Button>
            </div>
          ))}
        </div>
      )}

      {/* Error State */}
      {error && (
        <div className="mt-3 p-2 rounded bg-error/20 border border-error/30 text-xs text-error">
          {error}
        </div>
      )}
    </div>
  );
}

function AiAssistantsMcpSection() {
  const [nameCopied, setNameCopied] = useState(false);
  const [urlCopied, setUrlCopied] = useState(false);
  const [showSetup, setShowSetup] = useState(true);

  const handleCopyName = async () => {
    await navigator.clipboard.writeText('Melting');
    setNameCopied(true);
    setTimeout(() => setNameCopied(false), 2000);
  };

  const handleCopyUrl = async () => {
    await navigator.clipboard.writeText(MCP_SERVER_URL);
    setUrlCopied(true);
    setTimeout(() => setUrlCopied(false), 2000);
  };

  return (
    <section className="rounded-lg border border-border bg-surface p-6">
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="text-base font-medium text-foreground mb-1">How to Connect Your AI Assistant</h3>
          <p className="text-sm text-muted-foreground">
            Add Melting as a connector in your AI assistant to give it direct access to your data.
          </p>
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setShowSetup(!showSetup)}
          className="text-muted-foreground hover:text-foreground"
        >
          <ChevronDown className={`h-4 w-4 transition-transform ${showSetup ? 'rotate-180' : ''}`} />
        </Button>
      </div>

      {showSetup && (
        <div className="space-y-4">
          {/* Step 1 - Copy Name and URL */}
          <div className="flex gap-3">
            <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary text-primary-foreground text-xs font-semibold shrink-0">1</span>
            <div className="flex-1">
              <p className="text-sm font-medium text-foreground">Copy the server name and URL</p>
              <div className="mt-2 space-y-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs text-muted-foreground w-12">Name:</span>
                  <code className="px-3 py-1.5 bg-elevated rounded text-sm font-mono">Melting</code>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={handleCopyName}
                    className="shrink-0"
                  >
                    {nameCopied ? (
                      <>
                        <CheckCircle className="h-3.5 w-3.5 mr-1.5 text-success" />
                        Copied!
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5 mr-1.5" />
                        Copy
                      </>
                    )}
                  </Button>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-muted-foreground w-12">URL:</span>
                  <code className="px-3 py-1.5 bg-elevated rounded text-sm font-mono">{MCP_SERVER_URL}</code>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={handleCopyUrl}
                    className="shrink-0"
                  >
                    {urlCopied ? (
                      <>
                        <CheckCircle className="h-3.5 w-3.5 mr-1.5 text-success" />
                        Copied!
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5 mr-1.5" />
                        Copy
                      </>
                    )}
                  </Button>
                </div>
              </div>
            </div>
          </div>

          {/* Step 2 */}
          <div className="flex gap-3">
            <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary text-primary-foreground text-xs font-semibold shrink-0">2</span>
            <div>
              <p className="text-sm font-medium text-foreground">Add it to your AI assistant</p>
              <p className="text-xs text-muted-foreground mt-1">
                In <strong>Claude</strong>, <strong>ChatGPT</strong>, or <strong>Gemini</strong>: Go to Settings → Connectors → Add → paste the name and URL.
              </p>
            </div>
          </div>

          {/* Step 3 */}
          <div className="flex gap-3">
            <span className="flex items-center justify-center w-6 h-6 rounded-full bg-primary text-primary-foreground text-xs font-semibold shrink-0">3</span>
            <div>
              <p className="text-sm font-medium text-foreground">Authorize access</p>
              <p className="text-xs text-muted-foreground mt-1">
                Your browser will open — log in if needed and click <strong>Authorize</strong>.
              </p>
            </div>
          </div>

          {/* Security note */}
          <div className="p-3 rounded-lg bg-primary/10 border border-primary/20 ml-9">
            <p className="text-xs text-muted-foreground">
              <strong className="text-foreground">Secure OAuth 2.1</strong> — Your credentials stay in your browser. Revoke access anytime from this page.
            </p>
          </div>

          {/* Help link */}
          <div className="ml-9">
            <a
              href="/help"
              target="_blank"
              rel="noopener"
              className="text-xs text-primary hover:underline inline-flex items-center gap-1"
            >
              Full setup guide & troubleshooting
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        </div>
      )}
    </section>
  );
}

// Category labels for display
const CATEGORY_LABELS: Record<TemplateCategory, string> = {
  initial: 'Initial',
  follow_up: 'Follow-up',
  final: 'Final',
  custom: 'Custom',
};

function TemplatesTab() {
  const [expandedSequence, setExpandedSequence] = useState(true);
  const [showTemplateEditor, setShowTemplateEditor] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState<Template | null>(null);
  const [editingStepNumber, setEditingStepNumber] = useState<number | null>(null);

  // Fetch templates from API
  const { templates, isLoading, error, refetch } = useTemplates();

  // Fetch sequence template preferences
  const {
    stepTemplates,
    isLoading: seqLoading,
    error: seqError,
    refetch: refetchSeq,
  } = useSequenceTemplates();

  // Template mutations
  const {
    createTemplate,
    updateTemplate,
    deleteTemplate,
    isLoading: isMutating,
  } = useTemplateMutations();

  // Sequence template mutations
  const { setStepTemplate, isLoading: seqMutating } = useSequenceTemplateMutations();

  // Placeholders for editor
  const { placeholders } = useTemplatePlaceholders();

  const handleCreateNew = () => {
    setEditingTemplate(null);
    setEditingStepNumber(null);
    setShowTemplateEditor(true);
  };

  const handleEdit = (template: Template) => {
    setEditingTemplate(template);
    setEditingStepNumber(null);
    setShowTemplateEditor(true);
  };

  const handleEditStepTemplate = (step: SequenceStepTemplate) => {
    // If step has a custom template, edit it; otherwise create from default
    if (step.template) {
      setEditingTemplate(step.template);
    } else {
      // Pre-fill with default content for creating new
      setEditingTemplate({
        id: '',
        name: `Step ${step.step} - ${step.name}`,
        subject: step.default_subject ?? undefined,
        body: step.default_body ?? '',
        channel: 'email',
        category: step.category,
        attach_resume: step.attach_resume ?? false,
        created_at: '',
        updated_at: '',
      } as Template);
    }
    setEditingStepNumber(step.step);
    setShowTemplateEditor(true);
  };

  const handleDelete = async (template: Template) => {
    if (!confirm(`Delete template "${template.name}"?`)) return;
    const success = await deleteTemplate(template.id);
    if (success) {
      refetch();
    }
  };

  const handleSaveTemplate = async (data: CreateTemplateRequest | UpdateTemplateRequest) => {
    if (editingTemplate?.id) {
      // Update existing template
      const updated = await updateTemplate(editingTemplate.id, data);
      if (updated) {
        // If this was a step template edit, link it
        if (editingStepNumber) {
          await setStepTemplate(editingStepNumber, updated.id);
          refetchSeq();
        }
        setShowTemplateEditor(false);
        setEditingTemplate(null);
        setEditingStepNumber(null);
        refetch();
      }
    } else {
      // Create new template
      const created = await createTemplate(data as CreateTemplateRequest);
      if (created) {
        // If this was a step template edit, link it
        if (editingStepNumber) {
          await setStepTemplate(editingStepNumber, created.id);
          refetchSeq();
        }
        setShowTemplateEditor(false);
        setEditingStepNumber(null);
        refetch();
      }
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* AI tip */}
      <div className="rounded-lg border border-primary/20 bg-primary/10 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Generate templates with AI</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            Tell your AI assistant: <span className="text-primary">"Create a 3-step outreach template for engineering managers"</span>
            — Melting will generate a customized email sequence tailored to your profile.
          </p>
        </div>
      </div>

      {/* Sequence Templates - Default templates for enrollment steps */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">
              Sequence Templates
            </h3>
            <p className="text-xs text-muted-foreground mt-1">
              Default templates used when enrolling contacts in sequences.
            </p>
          </div>
        </div>

        {/* Loading State */}
        {seqLoading && (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        )}

        {/* Error State */}
        {seqError && (
          <div className="text-center py-8">
            <p className="text-error mb-2">{seqError}</p>
            <Button variant="ghost" onClick={() => refetchSeq()}>
              Try Again
            </Button>
          </div>
        )}

        {/* Sequence Steps */}
        {!seqLoading && !seqError && (
          <div className="glass-card">
            <button
              className="w-full flex items-center justify-between p-5"
              onClick={() => setExpandedSequence(!expandedSequence)}
            >
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-primary/20 flex items-center justify-center">
                  <FileText className="w-4 h-4 text-primary" />
                </div>
                <div className="text-left">
                  <div className="flex items-center gap-2">
                    <h4 className="text-sm font-medium text-foreground">
                      Default Outreach
                    </h4>
                    <Badge className="bg-success/15 text-success border-success/30 text-[10px]">Active</Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">{stepTemplates.length} steps</p>
                </div>
              </div>
              <ChevronDown
                className={`h-4 w-4 text-muted-foreground transition-transform ${
                  expandedSequence ? 'rotate-180' : ''
                }`}
              />
            </button>

            {expandedSequence && (
              <div className="border-t border-border p-4 space-y-3">
                {/* Visual step preview */}
                <div className="flex items-center gap-2 mb-4">
                  {stepTemplates.map((step, si) => (
                    <div key={step.step} className="flex items-center">
                      <div className="w-6 h-6 rounded-full bg-primary text-primary-foreground text-[10px] flex items-center justify-center font-bold">
                        {step.step}
                      </div>
                      {si < stepTemplates.length - 1 && <div className="w-8 h-px bg-border mx-1" />}
                    </div>
                  ))}
                </div>
                {stepTemplates.map((step) => (
                  <SequenceStepCard
                    key={step.step}
                    step={step}
                    onEdit={() => handleEditStepTemplate(step)}
                    isLoading={seqMutating}
                  />
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Email Templates */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">
              Email Templates
            </h3>
            <p className="text-xs text-muted-foreground mt-1">
              Standalone templates (not part of sequences).
            </p>
          </div>
          <Button size="sm" onClick={handleCreateNew} disabled={isMutating}>
            <Plus className="w-3.5 h-3.5 mr-1.5" /> New Template
          </Button>
        </div>

        {/* Loading State */}
        {isLoading && (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        )}

        {/* Error State */}
        {error && (
          <div className="text-center py-8">
            <p className="text-error mb-2">{error}</p>
            <Button variant="ghost" onClick={() => refetch()}>
              Try Again
            </Button>
          </div>
        )}

        {/* Templates List */}
        {!isLoading && !error && (
          <div className="space-y-3">
            {templates.length === 0 ? (
              <div className="text-center py-8 rounded-lg border border-dashed border-border">
                <FileText className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
                <p className="text-muted-foreground">No templates yet</p>
                <p className="text-sm text-muted-foreground mb-3">Create your first template to get started</p>
                <Button variant="secondary" size="sm" onClick={handleCreateNew}>
                  <Plus className="h-4 w-4 mr-1" />
                  Create Template
                </Button>
              </div>
            ) : (
              templates.map((template) => (
                <TemplateCard
                  key={template.id}
                  template={template}
                  onEdit={() => handleEdit(template)}
                  onDelete={() => handleDelete(template)}
                  isLoading={isMutating}
                />
              ))
            )}
          </div>
        )}
      </div>

      {/* Template Editor Modal */}
      {showTemplateEditor && (
        <TemplateEditorModal
          template={editingTemplate}
          placeholders={placeholders}
          isSaving={isMutating}
          onSave={handleSaveTemplate}
          onClose={() => {
            setShowTemplateEditor(false);
            setEditingTemplate(null);
          }}
        />
      )}
    </motion.div>
  );
}

// Template Card Component
function TemplateCard({
  template,
  onEdit,
  onDelete,
  isLoading,
}: {
  template: Template;
  onEdit: () => void;
  onDelete: () => void;
  isLoading: boolean;
}) {
  return (
    <div className="glass-card p-4 flex items-center justify-between hover:border-primary/30 transition-all group">
      <div className="flex items-center gap-3 flex-1 min-w-0">
        <div className="w-10 h-10 rounded-lg bg-primary/20 flex items-center justify-center shrink-0">
          <FileText className="w-4 h-4 text-primary" />
        </div>
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-medium text-foreground truncate">{template.name}</h4>
            {template.category && (
              <span className="px-1.5 py-0.5 text-xs bg-secondary rounded text-muted-foreground shrink-0">
                {CATEGORY_LABELS[template.category]}
              </span>
            )}
            {template.attach_resume && (
              <span className="px-1.5 py-0.5 text-xs bg-primary/20 rounded text-primary shrink-0">
                + Resume
              </span>
            )}
          </div>
          {template.subject && (
            <p className="text-xs text-muted-foreground mt-0.5 truncate">
              Subject: {template.subject}
            </p>
          )}
        </div>
      </div>
      <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
        <Button variant="ghost" size="sm" onClick={onEdit} disabled={isLoading} className="text-xs text-muted-foreground">
          Edit
        </Button>
        <Button variant="ghost" size="sm" onClick={onDelete} disabled={isLoading} className="text-xs text-muted-foreground">
          Duplicate
        </Button>
      </div>
    </div>
  );
}

// Template Editor Modal Component
function TemplateEditorModal({
  template,
  placeholders,
  isSaving,
  onSave,
  onClose,
}: {
  template: Template | null;
  placeholders: { key: string; description: string; sample_value: string; category: string }[];
  isSaving: boolean;
  onSave: (data: CreateTemplateRequest | UpdateTemplateRequest) => Promise<void>;
  onClose: () => void;
}) {
  const [name, setName] = useState(template?.name ?? '');
  const [subject, setSubject] = useState(template?.subject ?? '');
  const [body, setBody] = useState(template?.body ?? '');
  const [category, setCategory] = useState<TemplateCategory | ''>(
    template?.category ?? ''
  );
  const [attachResume, setAttachResume] = useState(template?.attach_resume ?? false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !body.trim()) return;

    await onSave({
      name: name.trim(),
      body: body.trim(),
      subject: subject.trim() || undefined,
      channel: 'email', // Always email for sequence templates
      category: category || undefined,
      attach_resume: attachResume,
    });
  };

  const insertPlaceholder = (placeholder: string) => {
    setBody((prev) => prev + `{{${placeholder}}}`);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />

      {/* Modal */}
      <div className="relative w-full max-w-2xl max-h-[90vh] bg-background rounded-lg shadow-xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-border">
          <h2 className="text-lg font-semibold text-foreground">
            {template ? 'Edit Template' : 'Create Template'}
          </h2>
          <button onClick={onClose} className="text-muted-foreground hover:text-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto max-h-[calc(90vh-140px)]">
          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Name */}
            <div>
              <label className="text-sm font-medium text-muted-foreground mb-1.5 block">
                Name *
              </label>
              <Input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Cold Outreach"
                required
              />
            </div>

            {/* Category */}
            <div>
              <label className="text-sm font-medium text-muted-foreground mb-1.5 block">
                Category
              </label>
              <div className="flex gap-2 flex-wrap">
                {(Object.entries(CATEGORY_LABELS) as [TemplateCategory, string][]).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setCategory(category === key ? '' : key)}
                    className={cn(
                      'px-3 py-1.5 rounded text-sm transition-colors',
                      category === key
                        ? 'bg-accent text-white'
                        : 'bg-surface border border-border text-muted-foreground hover:bg-elevated'
                    )}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            {/* Subject (not for follow-ups - they continue same thread) */}
            {category !== 'follow_up' && (
              <div>
                <label className="text-sm font-medium text-muted-foreground mb-1.5 block">
                  Subject
                </label>
                <Input
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="e.g., Interested in {{company.name}}"
                  className="font-mono text-sm"
                />
              </div>
            )}

            {/* Body */}
            <div>
              <label className="text-sm font-medium text-muted-foreground mb-1.5 block">
                Body *
              </label>
              <textarea
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Write your message here..."
                className="w-full p-3 rounded-lg bg-surface border border-border text-foreground text-sm font-mono resize-none focus:outline-none focus:border-accent"
                rows={8}
                required
              />
            </div>

            {/* Attach Resume */}
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setAttachResume(!attachResume)}
                className={cn(
                  'relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors',
                  attachResume ? 'bg-accent' : 'bg-border'
                )}
              >
                <span
                  className={cn(
                    'pointer-events-none inline-block h-4 w-4 transform rounded-full bg-white shadow-sm transition-transform',
                    attachResume ? 'translate-x-4' : 'translate-x-0'
                  )}
                />
              </button>
              <label className="text-sm text-foreground">
                Attach my resume when sending
              </label>
            </div>

            {/* Placeholders - grouped by category */}
            <div>
              <label className="text-sm font-medium text-muted-foreground mb-2 block">
                Insert Placeholder
              </label>
              <div className="space-y-2">
                {/* User placeholders */}
                <div>
                  <span className="text-xs text-muted-foreground uppercase tracking-wide">User</span>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {placeholders.filter(p => p.category === 'user').map((p) => (
                      <button
                        key={p.key}
                        type="button"
                        onClick={() => insertPlaceholder(p.key)}
                        className="px-2 py-1 text-xs bg-elevated rounded text-muted-foreground hover:bg-surface transition-colors"
                        title={p.description}
                      >
                        {`{{${p.key}}}`}
                      </button>
                    ))}
                  </div>
                </div>
                {/* Contact placeholders */}
                <div>
                  <span className="text-xs text-muted-foreground uppercase tracking-wide">Contact</span>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {placeholders.filter(p => p.category === 'contact').map((p) => (
                      <button
                        key={p.key}
                        type="button"
                        onClick={() => insertPlaceholder(p.key)}
                        className="px-2 py-1 text-xs bg-elevated rounded text-muted-foreground hover:bg-surface transition-colors"
                        title={p.description}
                      >
                        {`{{${p.key}}}`}
                      </button>
                    ))}
                  </div>
                </div>
                {/* Company placeholders */}
                <div>
                  <span className="text-xs text-muted-foreground uppercase tracking-wide">Company</span>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {placeholders.filter(p => p.category === 'company').map((p) => (
                      <button
                        key={p.key}
                        type="button"
                        onClick={() => insertPlaceholder(p.key)}
                        className="px-2 py-1 text-xs bg-elevated rounded text-muted-foreground hover:bg-surface transition-colors"
                        title={p.description}
                      >
                        {`{{${p.key}}}`}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </form>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-2 p-4 border-t border-border">
          <Button variant="ghost" onClick={onClose} disabled={isSaving}>
            Cancel
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={isSaving || !name.trim() || !body.trim()}
          >
            {isSaving ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Saving...
              </>
            ) : template ? (
              'Save Changes'
            ) : (
              'Create Template'
            )}
          </Button>
        </div>
      </div>
    </div>
  );
}

/**
 * Card for displaying a sequence step template
 */
function SequenceStepCard({
  step,
  onEdit,
  isLoading,
}: {
  step: SequenceStepTemplate;
  onEdit: () => void;
  isLoading: boolean;
}) {
  const subject = step.template?.subject ?? step.default_subject;
  const body = step.template?.body ?? step.default_body ?? '';
  const preview = body.length > 80 ? body.substring(0, 80) + '...' : body;

  return (
    <div className="p-3 rounded-lg bg-elevated">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-muted-foreground">
            Step {step.step}: {step.name}
          </span>
          {step.is_default ? (
            <span className="px-1.5 py-0.5 text-xs bg-surface rounded text-muted-foreground">
              Default
            </span>
          ) : (
            <span className="px-1.5 py-0.5 text-xs bg-accent/20 rounded text-accent">
              Customized
            </span>
          )}
          {(step.template?.attach_resume ?? step.attach_resume) && (
            <span className="px-1.5 py-0.5 text-xs bg-accent/20 rounded text-accent">
              + Resume
            </span>
          )}
        </div>
        <Button variant="ghost" size="sm" onClick={onEdit} disabled={isLoading}>
          <Edit2 className="h-3 w-3" />
        </Button>
      </div>
      {subject && (
        <p className="text-sm text-foreground mb-1">Subject: {subject}</p>
      )}
      {!subject && step.step > 1 && (
        <p className="text-xs text-muted-foreground italic mb-1">(No subject - continues same thread)</p>
      )}
      <p className="text-xs text-muted-foreground whitespace-pre-line">{preview}</p>
    </div>
  );
}
