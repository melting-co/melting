import { useState, useEffect, useRef, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Plus,
  X,
  ExternalLink,
  Download,
  Upload,
  Check,
  ChevronDown,
  Edit2,
  Loader2,
  CheckCircle,
  AlertCircle,
  FileText,
  Trash2,
  Save,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { Button, Input, Badge } from '@/components/ui';
import {
  useGmailStatus,
  useGmailConnect,
  useGmailDisconnect,
  useResume,
  useTemplates,
  useTemplateMutations,
  useTemplatePlaceholders,
  useSequenceTemplates,
  useSequenceTemplateMutations,
  useProfile,
  useMcpOAuthConsents,
} from '@/hooks';
import { useProfileStatus } from '@/contexts/ProfileStatusContext';
import type { SequenceStepTemplate, UserContext, UpdateProfileRequest } from '@/hooks';
import type { Template, TemplateCategory, CreateTemplateRequest, UpdateTemplateRequest } from '@/types';
import { cn } from '@/lib/utils';
import { MCP_SERVER_URL } from '@/lib/mcp-content';

// Profile field options - must match backend validation in models/users.py
const SENIORITY_LEVELS = ['junior', 'mid', 'senior', 'staff', 'principal', 'director', 'vp', 'c-level'];
const REMOTE_PREFERENCES = ['remote', 'hybrid', 'onsite', 'flexible'];
const TONES = ['professional', 'casual', 'friendly'];
const COMPANY_STAGES = ['pre-seed', 'seed', 'series_a', 'series_b', 'series_c', 'growth', 'public'];
const COMPANY_SIZES = ['1-10', '11-50', '51-200', '201-1000', '1000+'];

// Display labels for company stages
const STAGE_LABELS: Record<string, string> = {
  'pre-seed': 'Pre-Seed',
  'seed': 'Seed',
  'series_a': 'Series A',
  'series_b': 'Series B',
  'series_c': 'Series C',
  'growth': 'Growth',
  'public': 'Public',
};

export function SettingsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [gmailNotification, setGmailNotification] = useState<'connected' | 'error' | null>(null);

  // Fetch user profile
  const { userContext, isLoading: profileLoading, error: profileError, updateProfile, isUpdating, refetch: refetchProfile } = useProfile();

  // Fetch resume once at page level (not per-tab)
  const {
    resume,
    isLoading: resumeLoading,
    error: resumeError,
    uploadResume,
    deleteResume,
    isUploading,
    isDeleting,
  } = useResume();

  // Profile status for onboarding wizard auto-close
  const { refetch: refetchProfileStatus } = useProfileStatus();

  // Check for Gmail OAuth callback result
  const gmailParam = searchParams.get('gmail');
  const defaultTab = gmailParam ? 'connections' : 'profile';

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
      <h1 className="text-2xl font-semibold text-primary mb-6">Settings</h1>

      {/* Gmail OAuth notification */}
      {gmailNotification && (
        <div
          className={`mb-4 p-3 rounded-lg flex items-center gap-2 ${
            gmailNotification === 'connected'
              ? 'bg-success/10 border border-success/20'
              : 'bg-error/10 border border-error/20'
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
            className="ml-auto text-muted hover:text-primary"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <Tabs defaultValue={defaultTab}>
        <TabsList>
          <TabsTrigger value="profile">Profile</TabsTrigger>
          <TabsTrigger value="preferences">Preferences</TabsTrigger>
          <TabsTrigger value="connections">Connectors</TabsTrigger>
          <TabsTrigger value="templates">Templates</TabsTrigger>
        </TabsList>

        <TabsContent value="profile">
          <ProfileTab
            userContext={userContext}
            isLoading={profileLoading}
            error={profileError}
            onUpdate={updateProfile}
            isUpdating={isUpdating}
            onRefetch={refetchProfile}
            onRefetchProfileStatus={refetchProfileStatus}
            resume={resume}
            resumeLoading={resumeLoading}
            resumeError={resumeError}
            uploadResume={uploadResume}
            deleteResume={deleteResume}
            isUploading={isUploading}
            isDeleting={isDeleting}
          />
        </TabsContent>

        <TabsContent value="preferences">
          <PreferencesTab
            userContext={userContext}
            isLoading={profileLoading}
            error={profileError}
            onUpdate={updateProfile}
            isUpdating={isUpdating}
            onRefetchProfileStatus={refetchProfileStatus}
          />
        </TabsContent>

        <TabsContent value="connections">
          <ConnectionsTab onRefetchProfileStatus={refetchProfileStatus} />
        </TabsContent>

        <TabsContent value="templates">
          <TemplatesTab />
        </TabsContent>
      </Tabs>
    </div>
  );
}

interface ProfileTabProps {
  userContext: UserContext | null;
  isLoading: boolean;
  error: string | null;
  onUpdate: (updates: UpdateProfileRequest) => Promise<boolean>;
  isUpdating: boolean;
  onRefetch: () => Promise<void>;
  onRefetchProfileStatus: () => Promise<void>;
  // Resume (fetched at page level to avoid re-fetching on tab switch)
  resume: { file_name: string; size_bytes: number; uploaded_at?: string; download_url: string } | null;
  resumeLoading: boolean;
  resumeError: string | null;
  uploadResume: (file: File) => Promise<boolean>;
  deleteResume: () => Promise<boolean>;
  isUploading: boolean;
  isDeleting: boolean;
}

function ProfileTab({
  userContext,
  isLoading,
  error,
  onUpdate,
  isUpdating,
  onRefetch,
  onRefetchProfileStatus,
  resume,
  resumeLoading,
  resumeError,
  uploadResume,
  deleteResume,
  isUploading,
  isDeleting,
}: ProfileTabProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const backgroundRef = useRef<HTMLTextAreaElement>(null);
  const [showAiHelpModal, setShowAiHelpModal] = useState(false);

  // Auto-resize textarea to fit content
  const autoResize = useCallback((textarea: HTMLTextAreaElement | null) => {
    if (textarea) {
      textarea.style.height = 'auto';
      textarea.style.height = `${textarea.scrollHeight}px`;
    }
  }, []);

  // Local form state - User info
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [githubUsername, setGithubUsername] = useState('');

  // Local form state - Profile (WHO)
  const [background, setBackground] = useState('');
  const [topSkills, setTopSkills] = useState<string[]>([]);
  const [experienceYears, setExperienceYears] = useState<number | ''>('');
  const [seniority, setSeniority] = useState('');
  const [jobFunction, setJobFunction] = useState('');
  const [newSkill, setNewSkill] = useState('');
  const [hasChanges, setHasChanges] = useState(false);

  // Sync local state with fetched data
  useEffect(() => {
    if (userContext) {
      setFirstName(userContext.first_name || '');
      setLastName(userContext.last_name || '');
      setLinkedinUrl(userContext.linkedin_url || '');
      setGithubUsername(userContext.github_username || '');
      // Use new field names with fallback to legacy names
      setBackground(userContext.profile?.background || userContext.profile?.summary || '');
      setTopSkills(userContext.profile?.top_skills || userContext.profile?.skills || []);
      setExperienceYears(userContext.profile?.experience_years ?? '');
      setSeniority(userContext.profile?.seniority || '');
      setJobFunction(userContext.profile?.function || '');
      setHasChanges(false);
    }
  }, [userContext]);

  // Auto-resize background textarea when content changes
  useEffect(() => {
    autoResize(backgroundRef.current);
  }, [background, autoResize]);

  const handleSave = async () => {
    const success = await onUpdate({
      first_name: firstName || undefined,
      last_name: lastName || undefined,
      linkedin_url: linkedinUrl || undefined,
      github_username: githubUsername || undefined,
      // Use new field names
      background: background || undefined,
      top_skills: topSkills, // Always send, even if empty (to allow clearing)
      experience_years: experienceYears !== '' ? experienceYears : undefined,
      seniority: seniority || undefined,
      function: jobFunction || undefined,
    });
    if (success) {
      setHasChanges(false);
      // Refresh profile status for onboarding wizard auto-close
      await onRefetchProfileStatus();
    }
  };

  const handleAddSkill = () => {
    if (newSkill.trim() && !topSkills.includes(newSkill.trim())) {
      setTopSkills([...topSkills, newSkill.trim()]);
      setNewSkill('');
      setHasChanges(true);
    }
  };

  const handleRemoveSkill = (skillToRemove: string) => {
    setTopSkills(topSkills.filter((s) => s !== skillToRemove));
    setHasChanges(true);
  };

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      await uploadResume(file);
    }
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (file) {
      await uploadResume(file);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDate = (dateStr?: string): string => {
    if (!dateStr) return '';
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  };

  // Loading state
  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted" />
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error mb-4">{error}</p>
        <Button variant="secondary" onClick={onRefetch}>
          Try Again
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* AI enhancement prompt */}
      <div className="rounded-lg border border-accent/20 bg-accent/5 p-4">
        <div className="flex items-start justify-between">
          <div>
            <h3 className="text-sm font-medium text-primary mb-1">
              Build your profile with AI
            </h3>
            <p className="text-xs text-secondary">
              Connect your AI assistant (Claude, ChatGPT, etc.) and let it extract your skills,
              generate summaries, and fill out your profile from your resume.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={() => setShowAiHelpModal(true)}>
            Learn How
          </Button>
        </div>
      </div>

      {/* AI Help Modal */}
      {showAiHelpModal && (
        <AiProfileHelpModal onClose={() => setShowAiHelpModal(false)} />
      )}

      {/* About You */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-medium text-secondary uppercase tracking-wide">
            About You
          </h3>
          {hasChanges && (
            <Button size="sm" onClick={handleSave} disabled={isUpdating}>
              {isUpdating ? (
                <>
                  <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                  Saving...
                </>
              ) : (
                <>
                  <Save className="h-4 w-4 mr-1" />
                  Save Changes
                </>
              )}
            </Button>
          )}
        </div>

        {/* Name */}
        <div className="grid grid-cols-2 gap-4 mb-6">
          <div>
            <label className="block text-sm text-secondary mb-1.5">First Name</label>
            <Input
              value={firstName}
              onChange={(e) => {
                setFirstName(e.target.value);
                setHasChanges(true);
              }}
              placeholder="First name"
            />
          </div>
          <div>
            <label className="block text-sm text-secondary mb-1.5">Last Name</label>
            <Input
              value={lastName}
              onChange={(e) => {
                setLastName(e.target.value);
                setHasChanges(true);
              }}
              placeholder="Last name"
            />
          </div>
        </div>

        {/* LinkedIn & GitHub */}
        <div className="grid grid-cols-2 gap-4 mb-6">
          <div>
            <label className="block text-sm text-secondary mb-1.5">LinkedIn URL</label>
            <Input
              value={linkedinUrl}
              onChange={(e) => {
                setLinkedinUrl(e.target.value);
                setHasChanges(true);
              }}
              placeholder="https://linkedin.com/in/..."
            />
          </div>
          <div>
            <label className="block text-sm text-secondary mb-1.5">GitHub Username</label>
            <Input
              value={githubUsername}
              onChange={(e) => {
                setGithubUsername(e.target.value);
                setHasChanges(true);
              }}
              placeholder="username"
            />
          </div>
        </div>

        {/* Background / Career Narrative */}
        <div className="mb-6">
          <label className="block text-sm text-secondary mb-1.5">
            Background
            <span className="text-muted ml-1">(Your career story in 100-150 words)</span>
          </label>
          <textarea
            ref={backgroundRef}
            value={background}
            onChange={(e) => {
              setBackground(e.target.value);
              setHasChanges(true);
              autoResize(e.target);
            }}
            placeholder="Describe your career journey and what drives you..."
            className="w-full p-3 rounded-lg bg-surface border border-border text-primary text-sm resize-none focus:outline-none focus:border-accent min-h-[100px] overflow-hidden"
          />
        </div>

        {/* Experience, Seniority, Function */}
        <div className="grid grid-cols-3 gap-4 mb-6">
          <div>
            <label className="block text-sm text-secondary mb-1.5">Years of Experience</label>
            <Input
              type="number"
              min={0}
              value={experienceYears}
              onChange={(e) => {
                const val = e.target.value ? parseInt(e.target.value, 10) : '';
                setExperienceYears(val === '' ? '' : Math.max(0, val));
                setHasChanges(true);
              }}
              placeholder="0"
            />
          </div>
          <div>
            <label className="block text-sm text-secondary mb-1.5">Seniority Level</label>
            <select
              value={seniority}
              onChange={(e) => {
                setSeniority(e.target.value);
                setHasChanges(true);
              }}
              className="w-full h-10 px-3 rounded-lg bg-surface border border-border text-primary text-sm focus:outline-none focus:border-accent"
            >
              <option value="">Select level...</option>
              {SENIORITY_LEVELS.map((level) => (
                <option key={level} value={level}>
                  {level.charAt(0).toUpperCase() + level.slice(1).replace('-', ' ')}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm text-secondary mb-1.5">Function</label>
            <Input
              value={jobFunction}
              onChange={(e) => {
                setJobFunction(e.target.value);
                setHasChanges(true);
              }}
              placeholder="e.g., Engineering, Product"
            />
          </div>
        </div>

        {/* Top Skills */}
        <div>
          <label className="block text-sm text-secondary mb-1.5">
            Top Skills
            <span className="text-muted ml-1">(5-10 prioritized skills)</span>
          </label>
          <div className="flex flex-wrap gap-2 mb-2">
            {topSkills.map((skill) => (
              <Badge key={skill} variant="secondary" className="gap-1">
                {skill}
                <button
                  className="ml-1 hover:text-primary"
                  onClick={() => handleRemoveSkill(skill)}
                >
                  <X className="h-3 w-3" />
                </button>
              </Badge>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={newSkill}
              onChange={(e) => setNewSkill(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  handleAddSkill();
                }
              }}
              placeholder="e.g., Python, React, Project Management"
              className="w-64"
            />
            <Button variant="secondary" size="sm" onClick={handleAddSkill}>
              <Plus className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </section>

      {/* Resume */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Resume
        </h3>

        {/* Hidden file input */}
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          onChange={handleFileSelect}
          className="hidden"
        />

        {/* Error message */}
        {resumeError && (
          <div className="mb-4 p-3 rounded-lg bg-error/10 border border-error/20 flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-error" />
            <span className="text-sm text-error">{resumeError}</span>
          </div>
        )}

        {/* Loading state */}
        {resumeLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-muted" />
          </div>
        ) : resume ? (
          /* Resume uploaded state */
          <div className="flex items-center justify-between p-4 rounded-lg bg-elevated">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-accent/10 flex items-center justify-center">
                <FileText className="h-5 w-5 text-accent" />
              </div>
              <div>
                <p className="text-sm font-medium text-primary">
                  {resume.file_name}
                </p>
                <p className="text-xs text-muted">
                  {formatFileSize(resume.size_bytes)} • Uploaded {formatDate(resume.uploaded_at)}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => fileInputRef.current?.click()}
                disabled={isUploading}
              >
                {isUploading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <>
                    <Upload className="h-4 w-4 mr-1" />
                    Replace
                  </>
                )}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => window.open(resume.download_url, '_blank')}
              >
                <Download className="h-4 w-4 mr-1" />
                Download
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="text-error hover:text-error"
                onClick={deleteResume}
                disabled={isDeleting}
              >
                {isDeleting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Trash2 className="h-4 w-4" />
                )}
              </Button>
            </div>
          </div>
        ) : (
          /* No resume - upload prompt */
          <div
            className="border-2 border-dashed border-border rounded-lg p-8 text-center hover:border-accent/50 transition-colors cursor-pointer"
            onClick={() => fileInputRef.current?.click()}
            onDrop={handleDrop}
            onDragOver={handleDragOver}
          >
            {isUploading ? (
              <div className="flex flex-col items-center gap-2">
                <Loader2 className="h-8 w-8 animate-spin text-accent" />
                <p className="text-sm text-muted">Uploading...</p>
              </div>
            ) : (
              <>
                <Upload className="h-8 w-8 text-muted mx-auto mb-2" />
                <p className="text-sm text-muted mb-1">Drop your resume here or click to browse</p>
                <p className="text-xs text-muted">PDF or DOCX, max 10MB</p>
              </>
            )}
          </div>
        )}
      </section>
    </div>
  );
}

interface PreferencesTabProps {
  userContext: UserContext | null;
  isLoading: boolean;
  error: string | null;
  onUpdate: (updates: UpdateProfileRequest) => Promise<boolean>;
  isUpdating: boolean;
  onRefetchProfileStatus: () => Promise<void>;
}

function PreferencesTab({ userContext, isLoading, error, onUpdate, isUpdating, onRefetchProfileStatus }: PreferencesTabProps) {
  const pitchRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea to fit content
  const autoResize = useCallback((textarea: HTMLTextAreaElement | null) => {
    if (textarea) {
      textarea.style.height = 'auto';
      textarea.style.height = `${textarea.scrollHeight}px`;
    }
  }, []);

  // Local form state - WHAT (targets)
  const [targetRoles, setTargetRoles] = useState<string[]>([]);
  const [minSalary, setMinSalary] = useState<number | ''>('');
  const [remotePreference, setRemotePreference] = useState<string>('');
  const [locations, setLocations] = useState<string[]>([]);
  const [companyStages, setCompanyStages] = useState<string[]>([]);
  const [companySizes, setCompanySizes] = useState<string[]>([]);
  const [industries, setIndustries] = useState<string[]>([]);
  const [newRole, setNewRole] = useState('');
  const [newLocation, setNewLocation] = useState('');
  const [newIndustry, setNewIndustry] = useState('');

  // Local form state - HOW (outreach)
  const [pitch, setPitch] = useState('');
  const [differentiators, setDifferentiators] = useState<string[]>([]);
  const [tone, setTone] = useState('');
  const [newDifferentiator, setNewDifferentiator] = useState('');

  // Local form state - WHY (motivation)
  const [goals, setGoals] = useState<string[]>([]);
  const [values, setValues] = useState<string[]>([]);
  const [newGoal, setNewGoal] = useState('');
  const [newValue, setNewValue] = useState('');

  const [hasChanges, setHasChanges] = useState(false);

  // Sync local state with fetched data
  useEffect(() => {
    if (userContext?.profile) {
      const profile = userContext.profile;
      // WHAT - use new names with fallback to legacy
      setTargetRoles(profile.target_roles || []);
      setMinSalary(profile.min_salary ?? profile.salary_min ?? '');
      setRemotePreference(profile.remote_preference || '');
      setLocations(profile.locations || profile.location_preferences || []);
      setCompanyStages(profile.company_stages || profile.preferred_stages || []);
      setCompanySizes(profile.company_sizes || profile.target_company_sizes || profile.preferred_sizes || []);
      setIndustries(profile.industries || profile.target_industries || []);
      // HOW
      setPitch(profile.pitch || '');
      setDifferentiators(profile.differentiators || []);
      setTone(profile.tone || '');
      // WHY
      setGoals(profile.goals || []);
      setValues(profile.values || []);
      setHasChanges(false);
    }
  }, [userContext]);

  // Auto-resize pitch textarea when content changes
  useEffect(() => {
    autoResize(pitchRef.current);
  }, [pitch, autoResize]);

  const handleSave = async () => {
    const success = await onUpdate({
      // WHAT
      target_roles: targetRoles.length > 0 ? targetRoles : undefined,
      min_salary: minSalary !== '' ? minSalary : undefined,
      remote_preference: remotePreference || undefined,
      locations: locations.length > 0 ? locations : undefined,
      company_stages: companyStages.length > 0 ? companyStages : undefined,
      company_sizes: companySizes.length > 0 ? companySizes : undefined,
      industries: industries.length > 0 ? industries : undefined,
      // HOW
      pitch: pitch || undefined,
      differentiators: differentiators.length > 0 ? differentiators : undefined,
      tone: tone || undefined,
      // WHY
      goals: goals.length > 0 ? goals : undefined,
      values: values.length > 0 ? values : undefined,
    });
    if (success) {
      setHasChanges(false);
      await onRefetchProfileStatus();
    }
  };

  // Tag list handlers
  const handleAddRole = () => {
    if (newRole.trim() && !targetRoles.includes(newRole.trim())) {
      setTargetRoles([...targetRoles, newRole.trim()]);
      setNewRole('');
      setHasChanges(true);
    }
  };
  const handleRemoveRole = (role: string) => {
    setTargetRoles(targetRoles.filter((r) => r !== role));
    setHasChanges(true);
  };

  const handleAddLocation = () => {
    if (newLocation.trim() && !locations.includes(newLocation.trim())) {
      setLocations([...locations, newLocation.trim()]);
      setNewLocation('');
      setHasChanges(true);
    }
  };
  const handleRemoveLocation = (loc: string) => {
    setLocations(locations.filter((l) => l !== loc));
    setHasChanges(true);
  };

  const handleAddIndustry = () => {
    if (newIndustry.trim() && !industries.includes(newIndustry.trim())) {
      setIndustries([...industries, newIndustry.trim()]);
      setNewIndustry('');
      setHasChanges(true);
    }
  };
  const handleRemoveIndustry = (ind: string) => {
    setIndustries(industries.filter((i) => i !== ind));
    setHasChanges(true);
  };

  const handleAddDifferentiator = () => {
    if (newDifferentiator.trim() && !differentiators.includes(newDifferentiator.trim())) {
      setDifferentiators([...differentiators, newDifferentiator.trim()]);
      setNewDifferentiator('');
      setHasChanges(true);
    }
  };
  const handleRemoveDifferentiator = (diff: string) => {
    setDifferentiators(differentiators.filter((d) => d !== diff));
    setHasChanges(true);
  };

  const handleAddGoal = () => {
    if (newGoal.trim() && !goals.includes(newGoal.trim())) {
      setGoals([...goals, newGoal.trim()]);
      setNewGoal('');
      setHasChanges(true);
    }
  };
  const handleRemoveGoal = (goal: string) => {
    setGoals(goals.filter((g) => g !== goal));
    setHasChanges(true);
  };

  const handleAddValue = () => {
    if (newValue.trim() && !values.includes(newValue.trim())) {
      setValues([...values, newValue.trim()]);
      setNewValue('');
      setHasChanges(true);
    }
  };
  const handleRemoveValue = (val: string) => {
    setValues(values.filter((v) => v !== val));
    setHasChanges(true);
  };

  const toggleCompanyStage = (stage: string) => {
    if (companyStages.includes(stage)) {
      setCompanyStages(companyStages.filter((s) => s !== stage));
    } else {
      setCompanyStages([...companyStages, stage]);
    }
    setHasChanges(true);
  };

  const toggleCompanySize = (size: string) => {
    if (companySizes.includes(size)) {
      setCompanySizes(companySizes.filter((s) => s !== size));
    } else {
      setCompanySizes([...companySizes, size]);
    }
    setHasChanges(true);
  };

  // Loading state
  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted" />
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Save button */}
      {hasChanges && (
        <div className="flex justify-end">
          <Button onClick={handleSave} disabled={isUpdating}>
            {isUpdating ? (
              <>
                <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                Saving...
              </>
            ) : (
              <>
                <Save className="h-4 w-4 mr-1" />
                Save Changes
              </>
            )}
          </Button>
        </div>
      )}

      {/* Job Targets (WHAT) */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Job Targets
        </h3>

        <div className="space-y-4">
          {/* Target Roles */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              Target Roles
              <span className="text-muted ml-1">(job titles you're looking for)</span>
            </label>
            <div className="flex flex-wrap gap-2 mb-2">
              {targetRoles.map((role) => (
                <Badge key={role} variant="secondary" className="gap-1">
                  {role}
                  <button className="ml-1 hover:text-primary" onClick={() => handleRemoveRole(role)}>
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
            <div className="flex gap-2">
              <Input
                value={newRole}
                onChange={(e) => setNewRole(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddRole(); } }}
                placeholder="e.g., Senior Software Engineer, Staff Engineer"
                className="w-64"
              />
              <Button variant="secondary" size="sm" onClick={handleAddRole}>
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </div>

          {/* Minimum Salary & Remote Preference */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm text-secondary mb-1.5">
                Minimum Salary
                <span className="text-muted ml-1">(annual USD)</span>
              </label>
              <Input
                type="number"
                value={minSalary}
                onChange={(e) => {
                  setMinSalary(e.target.value ? parseInt(e.target.value, 10) : '');
                  setHasChanges(true);
                }}
                placeholder="e.g., 150000"
              />
            </div>
            <div>
              <label className="block text-sm text-secondary mb-1.5">Remote Preference</label>
              <div className="flex items-center gap-3 h-10">
                {REMOTE_PREFERENCES.map((option) => (
                  <label key={option} className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      name="remote"
                      checked={remotePreference === option}
                      onChange={() => { setRemotePreference(option); setHasChanges(true); }}
                      className="h-4 w-4 text-accent border-border"
                    />
                    <span className="text-sm text-primary capitalize">{option}</span>
                  </label>
                ))}
              </div>
            </div>
          </div>

          {/* Preferred Locations */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              Preferred Locations
              <span className="text-muted ml-1">(or "Remote" if fully flexible)</span>
            </label>
            <div className="flex flex-wrap gap-2 mb-2">
              {locations.map((loc) => (
                <Badge key={loc} variant="secondary" className="gap-1">
                  {loc}
                  <button className="ml-1 hover:text-primary" onClick={() => handleRemoveLocation(loc)}>
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
            <div className="flex gap-2">
              <Input
                value={newLocation}
                onChange={(e) => setNewLocation(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddLocation(); } }}
                placeholder="e.g., San Francisco, NYC, Remote"
                className="w-64"
              />
              <Button variant="secondary" size="sm" onClick={handleAddLocation}>
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      </section>

      {/* Company Preferences */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Company Preferences
        </h3>

        <div className="space-y-4">
          {/* Company Stage */}
          <div>
            <label className="block text-sm text-secondary mb-2">Preferred Company Stage</label>
            <div className="flex flex-wrap gap-2">
              {COMPANY_STAGES.map((stage) => {
                const isSelected = companyStages.includes(stage);
                return (
                  <button
                    key={stage}
                    onClick={() => toggleCompanyStage(stage)}
                    className={`px-3 py-1.5 rounded-md text-sm border transition-colors ${
                      isSelected
                        ? 'border-accent bg-accent/10 text-accent'
                        : 'border-border text-secondary hover:border-accent/50'
                    }`}
                  >
                    {STAGE_LABELS[stage] || stage}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Company Size */}
          <div>
            <label className="block text-sm text-secondary mb-2">Preferred Company Size</label>
            <div className="flex flex-wrap gap-2">
              {COMPANY_SIZES.map((size) => {
                const isSelected = companySizes.includes(size);
                return (
                  <button
                    key={size}
                    onClick={() => toggleCompanySize(size)}
                    className={`px-3 py-1.5 rounded-md text-sm border transition-colors ${
                      isSelected
                        ? 'border-accent bg-accent/10 text-accent'
                        : 'border-border text-secondary hover:border-accent/50'
                    }`}
                  >
                    {size}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Industries */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">Preferred Industries</label>
            <div className="flex flex-wrap gap-2 mb-2">
              {industries.map((ind) => (
                <Badge key={ind} variant="secondary" className="gap-1">
                  {ind}
                  <button className="ml-1 hover:text-primary" onClick={() => handleRemoveIndustry(ind)}>
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
            <div className="flex gap-2">
              <Input
                value={newIndustry}
                onChange={(e) => setNewIndustry(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddIndustry(); } }}
                placeholder="e.g., Fintech, Healthcare, AI/ML"
                className="w-64"
              />
              <Button variant="secondary" size="sm" onClick={handleAddIndustry}>
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      </section>

      {/* Outreach (HOW) */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Outreach Style
        </h3>

        <div className="space-y-4">
          {/* Pitch */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              Elevator Pitch
              <span className="text-muted ml-1">(2-3 sentences)</span>
            </label>
            <textarea
              ref={pitchRef}
              value={pitch}
              onChange={(e) => { setPitch(e.target.value); setHasChanges(true); autoResize(e.target); }}
              placeholder="A brief intro that explains who you are and what you're looking for..."
              className="w-full p-3 rounded-lg bg-surface border border-border text-primary text-sm resize-none focus:outline-none focus:border-accent min-h-[76px] overflow-hidden"
            />
          </div>

          {/* Differentiators */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              What Makes You Stand Out
              <span className="text-muted ml-1">(3-5 unique selling points)</span>
            </label>
            <div className="flex flex-wrap gap-2 mb-2">
              {differentiators.map((diff) => (
                <Badge key={diff} variant="secondary" className="gap-1">
                  {diff}
                  <button className="ml-1 hover:text-primary" onClick={() => handleRemoveDifferentiator(diff)}>
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
            <div className="flex gap-2">
              <Input
                value={newDifferentiator}
                onChange={(e) => setNewDifferentiator(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddDifferentiator(); } }}
                placeholder="e.g., Led 10x revenue growth, Built teams from 0 to 50"
                className="w-80"
              />
              <Button variant="secondary" size="sm" onClick={handleAddDifferentiator}>
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </div>

          {/* Tone */}
          <div>
            <label className="block text-sm text-secondary mb-2">Preferred Tone</label>
            <div className="flex items-center gap-4">
              {TONES.map((t) => (
                <label key={t} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="radio"
                    name="tone"
                    checked={tone === t}
                    onChange={() => { setTone(t); setHasChanges(true); }}
                    className="h-4 w-4 text-accent border-border"
                  />
                  <span className="text-sm text-primary capitalize">{t}</span>
                </label>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Motivation (WHY) */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-4">
          Motivation
        </h3>

        <div className="space-y-4">
          {/* Goals */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              What do you want from your next role?
            </label>
            <div className="flex flex-wrap gap-2 mb-2">
              {goals.map((goal) => (
                <Badge key={goal} variant="secondary" className="gap-1">
                  {goal}
                  <button className="ml-1 hover:text-primary" onClick={() => handleRemoveGoal(goal)}>
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
            <div className="flex gap-2">
              <Input
                value={newGoal}
                onChange={(e) => setNewGoal(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddGoal(); } }}
                placeholder="e.g., Career growth, Technical depth, Leadership"
                className="w-64"
              />
              <Button variant="secondary" size="sm" onClick={handleAddGoal}>
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </div>

          {/* Values */}
          <div>
            <label className="block text-sm text-secondary mb-1.5">
              What matters to you in a workplace?
            </label>
            <div className="flex flex-wrap gap-2 mb-2">
              {values.map((val) => (
                <Badge key={val} variant="secondary" className="gap-1">
                  {val}
                  <button className="ml-1 hover:text-primary" onClick={() => handleRemoveValue(val)}>
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
            <div className="flex gap-2">
              <Input
                value={newValue}
                onChange={(e) => setNewValue(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddValue(); } }}
                placeholder="e.g., Autonomy, Work-life balance, Innovation"
                className="w-64"
              />
              <Button variant="secondary" size="sm" onClick={handleAddValue}>
                <Plus className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      </section>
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

  const handleDisconnect = async () => {
    const success = await disconnect();
    if (success) {
      refetch();
      // Gmail disconnection affects profile completeness
      await onRefetchProfileStatus();
    }
  };

  return (
    <div className="space-y-6">
      {/* Google Verification Notice */}
      <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4">
        <div className="flex items-start gap-3">
          <AlertCircle className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
          <div>
            <h4 className="text-sm font-medium text-primary mb-1">
              Gmail Integration in Beta
            </h4>
            <p className="text-sm text-secondary">
              We're currently awaiting Google verification for our Gmail integration.
              To connect your Gmail account, you'll need to be added as a test user first.
              Please reach out on{' '}
              <a
                href="https://discord.gg/yDw9PcnGV3"
                target="_blank"
                rel="noopener noreferrer"
                className="text-accent hover:underline"
              >
                Discord
              </a>
              {' '}or email{' '}
              <a
                href="mailto:davis@melting.co"
                className="text-accent hover:underline"
              >
                davis@melting.co
              </a>
              {' '}to get early access.
            </p>
          </div>
        </div>
      </div>

      {/* Gmail */}
      <section className="rounded-lg border border-border bg-surface p-6">
        <div className="flex items-start justify-between">
          <div>
            <h3 className="text-base font-medium text-primary mb-1">Gmail</h3>
            {statusLoading ? (
              <div className="flex items-center gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-muted" />
                <span className="text-sm text-muted">Checking connection...</span>
              </div>
            ) : isConnected ? (
              <>
                <div className="flex items-center gap-2 mb-2">
                  <Check className="h-4 w-4 text-success" />
                  <span className="text-sm text-success">Connected</span>
                </div>
                <p className="text-sm text-secondary">{email}</p>
                <p className="text-xs text-muted mt-1">
                  Emails will be sent from this account.
                </p>
              </>
            ) : (
              <p className="text-sm text-secondary">
                Connect Gmail to send emails directly from melting.
              </p>
            )}
          </div>
          {statusLoading ? null : isConnected ? (
            <Button
              variant="ghost"
              size="sm"
              className="text-error"
              onClick={handleDisconnect}
              disabled={isDisconnecting}
            >
              {isDisconnecting ? (
                <>
                  <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                  Disconnecting...
                </>
              ) : (
                'Disconnect'
              )}
            </Button>
          ) : (
            <Button onClick={connect} disabled={isConnecting}>
              {isConnecting ? (
                <>
                  <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                  Connecting...
                </>
              ) : (
                'Connect Gmail'
              )}
            </Button>
          )}
        </div>
      </section>

      {/* AI Assistants MCP */}
      <AiAssistantsMcpSection />
    </div>
  );
}

function AiAssistantsMcpSection() {
  const { consents, isLoading, error, revokeConsent, isRevoking } = useMcpOAuthConsents();
  const [showSetup, setShowSetup] = useState(false);
  const [urlCopied, setUrlCopied] = useState(false);

  const hasConnectedClients = consents.length > 0;

  const handleCopyUrl = async () => {
    await navigator.clipboard.writeText(MCP_SERVER_URL);
    setUrlCopied(true);
    setTimeout(() => setUrlCopied(false), 2000);
  };

  const handleRevoke = async (clientId: string, clientName: string) => {
    if (confirm(`Disconnect ${clientName}? You'll need to reconnect in your AI assistant.`)) {
      await revokeConsent(clientId);
    }
  };

  const formatDate = (dateStr: string): string => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  };

  const formatScopes = (scopes: string[]): string => {
    if (scopes.includes('mcp:write')) return 'Full access';
    if (scopes.includes('mcp:read')) return 'Read-only';
    return scopes.join(', ');
  };

  return (
    <section className="rounded-lg border border-border bg-surface p-6">
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="text-base font-medium text-primary mb-1">AI Assistants (MCP)</h3>
          <p className="text-sm text-secondary">
            Connect Your LLM of choice to give it direct access to your Melting data.
          </p>
        </div>
        {hasConnectedClients && (
          <div className="flex items-center gap-2">
            <Check className="h-4 w-4 text-success" />
            <span className="text-sm text-success">Connected</span>
          </div>
        )}
      </div>

      {/* Connection Status */}
      <div className="mb-4">
        {isLoading ? (
          <div className="flex items-center gap-2 text-muted">
            <Loader2 className="h-4 w-4 animate-spin" />
            <span className="text-sm">Loading...</span>
          </div>
        ) : error ? (
          <div className="p-3 rounded-lg bg-error/10 border border-error/20 text-sm text-error">
            {error}
          </div>
        ) : hasConnectedClients ? (
          <div className="space-y-3">
            <p className="text-sm text-secondary">Authorized applications:</p>
            {consents.map((consent) => (
              <div
                key={consent.client_id}
                className="flex items-center justify-between p-3 rounded-lg bg-elevated"
              >
                <div>
                  <p className="text-sm font-medium text-primary">{consent.client_name}</p>
                  <p className="text-xs text-muted">
                    {formatScopes(consent.scopes)} &middot; Connected {formatDate(consent.granted_at)}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => handleRevoke(consent.client_id, consent.client_name)}
                  disabled={isRevoking}
                  className="text-error hover:text-error"
                >
                  {isRevoking ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    'Disconnect'
                  )}
                </Button>
              </div>
            ))}
          </div>
        ) : (
          <div className="p-4 rounded-lg bg-elevated text-center">
            <p className="text-sm text-secondary mb-3">
              No applications connected yet. Follow the setup instructions below to connect your AI assistant.
            </p>
          </div>
        )}
      </div>

      {/* Setup Instructions */}
      <div className="border-t border-border pt-4">
        <button
          onClick={() => setShowSetup(!showSetup)}
          className="flex items-center gap-2 text-sm text-secondary hover:text-primary transition-colors"
        >
          <ChevronDown className={`h-4 w-4 transition-transform ${showSetup ? 'rotate-180' : ''}`} />
          {showSetup ? 'Hide' : 'Show'} Setup Instructions
        </button>

        {showSetup && (
          <div className="mt-4 space-y-4">
            {/* Step 1: Open Settings */}
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="flex items-center justify-center w-5 h-5 rounded-full bg-accent text-white text-xs font-medium">1</span>
                <p className="text-sm font-medium text-primary">Open your AI assistant's Settings</p>
              </div>
              <p className="text-xs text-muted ml-7">
                Go to <strong>Settings</strong> → <strong>Connectors</strong> (or MCP Servers).
              </p>
            </div>

            {/* Step 2: Add Melting */}
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="flex items-center justify-center w-5 h-5 rounded-full bg-accent text-white text-xs font-medium">2</span>
                <p className="text-sm font-medium text-primary">Add Melting connector</p>
              </div>
              <div className="ml-7 space-y-2">
                <p className="text-xs text-muted">
                  Click <strong>Add</strong> and enter:
                </p>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-muted w-12">Name:</span>
                  <code className="px-1.5 py-0.5 bg-elevated rounded text-xs">Melting</code>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-muted w-12">URL:</span>
                  <code className="px-1.5 py-0.5 bg-elevated rounded text-xs">{MCP_SERVER_URL}</code>
                  <button
                    onClick={handleCopyUrl}
                    className="flex items-center gap-1 text-xs text-secondary hover:text-primary"
                  >
                    {urlCopied ? (
                      <>
                        <CheckCircle className="h-3 w-3 text-success" />
                        Copied!
                      </>
                    ) : (
                      'Copy'
                    )}
                  </button>
                </div>
              </div>
            </div>

            {/* Step 3: Authorize */}
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="flex items-center justify-center w-5 h-5 rounded-full bg-accent text-white text-xs font-medium">3</span>
                <p className="text-sm font-medium text-primary">Authorize access</p>
              </div>
              <p className="text-xs text-muted ml-7">
                Your browser will open. Log in (if needed) and click <strong>Authorize</strong>.
              </p>
            </div>

            {/* Note about OAuth */}
            <div className="p-3 rounded-lg bg-accent/5 border border-accent/20 ml-7">
              <p className="text-xs text-secondary">
                <strong className="text-primary">Secure OAuth 2.1</strong> - Your credentials stay in your browser.
                Revoke access anytime from this page.
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Link to full docs */}
      <div className="mt-4 pt-4 border-t border-border">
        <Button variant="secondary" size="sm" asChild>
          <a href="/help" target="_blank" rel="noopener">
            Full Setup Guide & Documentation
            <ExternalLink className="h-3 w-3 ml-2" />
          </a>
        </Button>
      </div>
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
    <div className="space-y-6">
      {/* Sequence Templates - Default templates for enrollment steps */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-medium text-secondary uppercase tracking-wide">
              Sequence Templates
            </h3>
            <p className="text-xs text-muted mt-1">
              Default templates used when enrolling contacts in sequences.
            </p>
          </div>
        </div>

        {/* Loading State */}
        {seqLoading && (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-muted" />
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
          <div className="rounded-lg border border-border bg-surface">
            <button
              className="w-full flex items-center justify-between p-4"
              onClick={() => setExpandedSequence(!expandedSequence)}
            >
              <div className="flex items-center gap-3">
                <h4 className="text-sm font-medium text-primary">
                  Default Outreach ({stepTemplates.length} steps)
                </h4>
                <Badge variant="default">Default</Badge>
              </div>
              <ChevronDown
                className={`h-4 w-4 text-secondary transition-transform ${
                  expandedSequence ? 'rotate-180' : ''
                }`}
              />
            </button>

            {expandedSequence && (
              <div className="border-t border-border p-4 space-y-4">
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
      </section>

      {/* Email Templates - NOW WIRED TO API */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-medium text-secondary uppercase tracking-wide">
              Email Templates
            </h3>
            <p className="text-xs text-muted mt-1">
              Standalone templates (not part of sequences).
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={handleCreateNew} disabled={isMutating}>
            <Plus className="h-4 w-4 mr-1" />
            New Template
          </Button>
        </div>

        {/* Loading State */}
        {isLoading && (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-muted" />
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
                <FileText className="h-8 w-8 text-muted mx-auto mb-2" />
                <p className="text-secondary">No templates yet</p>
                <p className="text-sm text-muted mb-3">Create your first template to get started</p>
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
      </section>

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
    </div>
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
    <div className="rounded-lg border border-border bg-surface p-4 flex items-center justify-between group">
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <h4 className="text-sm font-medium text-primary truncate">{template.name}</h4>
          {template.category && (
            <span className="px-1.5 py-0.5 text-xs bg-elevated rounded text-muted shrink-0">
              {CATEGORY_LABELS[template.category]}
            </span>
          )}
          {template.attach_resume && (
            <span className="px-1.5 py-0.5 text-xs bg-accent/10 rounded text-accent shrink-0">
              + Resume
            </span>
          )}
        </div>
        {template.subject && (
          <p className="text-xs text-muted mt-0.5 truncate">
            Subject: {template.subject}
          </p>
        )}
      </div>
      <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
        <Button variant="ghost" size="sm" onClick={onEdit} disabled={isLoading}>
          <Edit2 className="h-3 w-3" />
        </Button>
        <Button variant="ghost" size="sm" onClick={onDelete} disabled={isLoading} className="text-error hover:text-error">
          <Trash2 className="h-3 w-3" />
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
          <h2 className="text-lg font-semibold text-primary">
            {template ? 'Edit Template' : 'Create Template'}
          </h2>
          <button onClick={onClose} className="text-muted hover:text-primary">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto max-h-[calc(90vh-140px)]">
          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Name */}
            <div>
              <label className="text-sm font-medium text-secondary mb-1.5 block">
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
              <label className="text-sm font-medium text-secondary mb-1.5 block">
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
                        : 'bg-surface border border-border text-secondary hover:bg-elevated'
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
                <label className="text-sm font-medium text-secondary mb-1.5 block">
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
              <label className="text-sm font-medium text-secondary mb-1.5 block">
                Body *
              </label>
              <textarea
                value={body}
                onChange={(e) => setBody(e.target.value)}
                placeholder="Write your message here..."
                className="w-full p-3 rounded-lg bg-surface border border-border text-primary text-sm font-mono resize-none focus:outline-none focus:border-accent"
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
              <label className="text-sm text-primary">
                Attach my resume when sending
              </label>
            </div>

            {/* Placeholders - grouped by category */}
            <div>
              <label className="text-sm font-medium text-secondary mb-2 block">
                Insert Placeholder
              </label>
              <div className="space-y-2">
                {/* User placeholders */}
                <div>
                  <span className="text-xs text-muted uppercase tracking-wide">User</span>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {placeholders.filter(p => p.category === 'user').map((p) => (
                      <button
                        key={p.key}
                        type="button"
                        onClick={() => insertPlaceholder(p.key)}
                        className="px-2 py-1 text-xs bg-elevated rounded text-secondary hover:bg-surface transition-colors"
                        title={p.description}
                      >
                        {`{{${p.key}}}`}
                      </button>
                    ))}
                  </div>
                </div>
                {/* Contact placeholders */}
                <div>
                  <span className="text-xs text-muted uppercase tracking-wide">Contact</span>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {placeholders.filter(p => p.category === 'contact').map((p) => (
                      <button
                        key={p.key}
                        type="button"
                        onClick={() => insertPlaceholder(p.key)}
                        className="px-2 py-1 text-xs bg-elevated rounded text-secondary hover:bg-surface transition-colors"
                        title={p.description}
                      >
                        {`{{${p.key}}}`}
                      </button>
                    ))}
                  </div>
                </div>
                {/* Company placeholders */}
                <div>
                  <span className="text-xs text-muted uppercase tracking-wide">Company</span>
                  <div className="flex flex-wrap gap-1 mt-1">
                    {placeholders.filter(p => p.category === 'company').map((p) => (
                      <button
                        key={p.key}
                        type="button"
                        onClick={() => insertPlaceholder(p.key)}
                        className="px-2 py-1 text-xs bg-elevated rounded text-secondary hover:bg-surface transition-colors"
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
 * Modal explaining how to use AI to build your profile
 */
function AiProfileHelpModal({ onClose }: { onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />

      {/* Modal */}
      <div className="relative w-full max-w-lg bg-background rounded-lg shadow-xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-border">
          <h2 className="text-lg font-semibold text-primary">
            Build Your Profile with AI
          </h2>
          <button onClick={onClose} className="text-muted hover:text-primary">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-6">
          <p className="text-sm text-secondary">
            Your AI assistant can interview you and automatically fill out your entire profile
            based on your resume and conversation. Here's how:
          </p>

          {/* Step 1 */}
          <div className="flex gap-3">
            <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white text-sm font-medium shrink-0">
              1
            </span>
            <div>
              <p className="text-sm font-medium text-primary">Connect your AI assistant</p>
              <p className="text-xs text-muted mt-1">
                Go to the <strong>Connectors</strong> tab and follow the setup instructions
                to connect Claude Desktop, ChatGPT, or another MCP-compatible assistant.
              </p>
            </div>
          </div>

          {/* Step 2 */}
          <div className="flex gap-3">
            <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white text-sm font-medium shrink-0">
              2
            </span>
            <div>
              <p className="text-sm font-medium text-primary">Upload your resume</p>
              <p className="text-xs text-muted mt-1">
                Upload your resume below so the AI can extract your skills, experience,
                and work history automatically.
              </p>
            </div>
          </div>

          {/* Step 3 */}
          <div className="flex gap-3">
            <span className="flex items-center justify-center w-6 h-6 rounded-full bg-accent text-white text-sm font-medium shrink-0">
              3
            </span>
            <div>
              <p className="text-sm font-medium text-primary">Ask your AI to build your profile</p>
              <p className="text-xs text-muted mt-1">
                In your AI assistant, just ask:
              </p>
              <code className="block mt-2 px-3 py-2 bg-elevated rounded text-sm text-primary">
                "Help me build my Melting profile"
              </code>
              <p className="text-xs text-muted mt-2">
                The AI will interview you about your background, goals, preferences, and more —
                then save everything directly to Melting.
              </p>
            </div>
          </div>

          {/* What gets filled */}
          <div className="p-3 rounded-lg bg-accent/5 border border-accent/20">
            <p className="text-xs font-medium text-primary mb-2">What the AI will help you fill out:</p>
            <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-secondary">
              <span>• Background narrative</span>
              <span>• Work history</span>
              <span>• Top skills</span>
              <span>• Target roles</span>
              <span>• Salary & locations</span>
              <span>• Company preferences</span>
              <span>• Elevator pitch</span>
              <span>• Differentiators</span>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-2 p-4 border-t border-border">
          <Button variant="ghost" onClick={onClose}>
            Got it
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
          <span className="text-xs font-medium text-secondary">
            Step {step.step}: {step.name}
          </span>
          {step.is_default ? (
            <span className="px-1.5 py-0.5 text-xs bg-surface rounded text-muted">
              Default
            </span>
          ) : (
            <span className="px-1.5 py-0.5 text-xs bg-accent/10 rounded text-accent">
              Customized
            </span>
          )}
          {(step.template?.attach_resume ?? step.attach_resume) && (
            <span className="px-1.5 py-0.5 text-xs bg-accent/10 rounded text-accent">
              + Resume
            </span>
          )}
        </div>
        <Button variant="ghost" size="sm" onClick={onEdit} disabled={isLoading}>
          <Edit2 className="h-3 w-3" />
        </Button>
      </div>
      {subject && (
        <p className="text-sm text-primary mb-1">Subject: {subject}</p>
      )}
      {!subject && step.step > 1 && (
        <p className="text-xs text-muted italic mb-1">(No subject - continues same thread)</p>
      )}
      <p className="text-xs text-muted whitespace-pre-line">{preview}</p>
    </div>
  );
}
