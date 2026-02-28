import { useState, useEffect, useRef, useCallback } from 'react';
import { motion } from 'framer-motion';
import {
  Plus,
  X,
  Download,
  Upload,
  Loader2,
  AlertCircle,
  FileText,
  Trash2,
  Save,
  User,
  Target,
  Sparkles,
  DollarSign,
  Building2,
  MessageSquare,
  Heart,
  FolderOpen,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { Button, Input, Badge } from '@/components/ui';
import {
  useResume,
  useProfile,
  useCoverLetters,
  useTailoredResumes,
} from '@/hooks';
import { useAuth } from '@/contexts/AuthContext';
import { useProfileStatus } from '@/contexts/ProfileStatusContext';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';
import type { UserContext, UpdateProfileRequest } from '@/hooks';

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

export function ProfilePage() {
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

  const {
    coverLetters,
    isLoading: coverLettersLoading,
    isLoadingMore: coverLettersLoadingMore,
    hasMore: coverLettersHasMore,
    loadMore: loadMoreCoverLetters,
  } = useCoverLetters();
  const {
    resumes: tailoredResumes,
    isLoading: tailoredResumesLoading,
    isLoadingMore: tailoredResumesLoadingMore,
    hasMore: tailoredResumesHasMore,
    loadMore: loadMoreTailoredResumes,
  } = useTailoredResumes();

  const { refetch: refetchProfileStatus } = useProfileStatus();

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }}>
        <h1 className="text-2xl font-bold text-foreground mb-1">Your Profile</h1>
        <p className="text-sm text-muted-foreground mb-8">This is how Melting personalizes applications and outreach for you.</p>
      </motion.div>

      <Tabs defaultValue="about">
        <TabsList className="bg-secondary mb-8">
          <TabsTrigger value="about"><User className="w-4 h-4 mr-1.5" /> About</TabsTrigger>
          <TabsTrigger value="documents"><FolderOpen className="w-4 h-4 mr-1.5" /> Documents</TabsTrigger>
          <TabsTrigger value="preferences"><Target className="w-4 h-4 mr-1.5" /> Preferences</TabsTrigger>
          <TabsTrigger value="outreach"><MessageSquare className="w-4 h-4 mr-1.5" /> Outreach</TabsTrigger>
          <TabsTrigger value="motivation"><Heart className="w-4 h-4 mr-1.5" /> Motivation</TabsTrigger>
        </TabsList>

        <TabsContent value="about">
          <AboutTab
            userContext={userContext}
            isLoading={profileLoading}
            error={profileError}
            onUpdate={updateProfile}
            isUpdating={isUpdating}
            onRefetch={refetchProfile}
            onRefetchProfileStatus={refetchProfileStatus}
          />
        </TabsContent>

        <TabsContent value="documents">
          <DocumentsTab
            resume={resume}
            resumeLoading={resumeLoading}
            resumeError={resumeError}
            uploadResume={uploadResume}
            deleteResume={deleteResume}
            isUploading={isUploading}
            isDeleting={isDeleting}
            onRefetchProfileStatus={refetchProfileStatus}
            coverLetters={coverLetters}
            coverLettersLoading={coverLettersLoading}
            coverLettersLoadingMore={coverLettersLoadingMore}
            coverLettersHasMore={coverLettersHasMore}
            loadMoreCoverLetters={loadMoreCoverLetters}
            tailoredResumes={tailoredResumes}
            tailoredResumesLoading={tailoredResumesLoading}
            tailoredResumesLoadingMore={tailoredResumesLoadingMore}
            tailoredResumesHasMore={tailoredResumesHasMore}
            loadMoreTailoredResumes={loadMoreTailoredResumes}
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

        <TabsContent value="outreach">
          <OutreachTab
            userContext={userContext}
            isLoading={profileLoading}
            error={profileError}
            onUpdate={updateProfile}
            isUpdating={isUpdating}
            onRefetchProfileStatus={refetchProfileStatus}
          />
        </TabsContent>

        <TabsContent value="motivation">
          <MotivationTab
            userContext={userContext}
            isLoading={profileLoading}
            error={profileError}
            onUpdate={updateProfile}
            isUpdating={isUpdating}
            onRefetchProfileStatus={refetchProfileStatus}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}

interface AboutTabProps {
  userContext: UserContext | null;
  isLoading: boolean;
  error: string | null;
  onUpdate: (updates: UpdateProfileRequest) => Promise<boolean>;
  isUpdating: boolean;
  onRefetch: () => Promise<void>;
  onRefetchProfileStatus: () => Promise<void>;
}

interface DocumentsTabProps {
  resume: { file_name: string; size_bytes: number; uploaded_at?: string; download_url: string } | null;
  resumeLoading: boolean;
  resumeError: string | null;
  uploadResume: (file: File) => Promise<boolean>;
  deleteResume: () => Promise<boolean>;
  isUploading: boolean;
  isDeleting: boolean;
  onRefetchProfileStatus: () => Promise<void>;
  coverLetters: import('@/types').CoverLetterSummary[];
  coverLettersLoading: boolean;
  coverLettersLoadingMore: boolean;
  coverLettersHasMore: boolean;
  loadMoreCoverLetters: () => Promise<void>;
  tailoredResumes: import('@/types').TailoredResumeSummary[];
  tailoredResumesLoading: boolean;
  tailoredResumesLoadingMore: boolean;
  tailoredResumesHasMore: boolean;
  loadMoreTailoredResumes: () => Promise<void>;
}

function AboutTab({
  userContext,
  isLoading,
  error,
  onUpdate,
  isUpdating,
  onRefetch,
  onRefetchProfileStatus,
}: AboutTabProps) {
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
      background: background || undefined,
      top_skills: topSkills,
      experience_years: experienceYears !== '' ? experienceYears : undefined,
      seniority: seniority || undefined,
      function: jobFunction || undefined,
    });
    if (success) {
      setHasChanges(false);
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

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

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
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* AI enhancement prompt */}
      <div className="rounded-lg border border-primary/20 bg-primary/5 p-5 flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
          <div>
            <p className="text-base font-medium text-foreground">Build your profile with AI</p>
            <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
              Connect your AI assistant and let it extract your skills, generate summaries, and fill out your profile from your resume.
            </p>
          </div>
        </div>
        <Button size="sm" variant="outline" className="shrink-0" onClick={() => setShowAiHelpModal(true)}>
          Learn How
        </Button>
      </div>

      {/* AI Help Modal */}
      {showAiHelpModal && (
        <AiProfileHelpModal onClose={() => setShowAiHelpModal(false)} />
      )}

      {/* About You */}
      <div className="glass-card p-6 space-y-5">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
            <User className="w-3.5 h-3.5" /> About You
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
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">First Name</label>
            <Input
              value={firstName}
              onChange={(e) => {
                setFirstName(e.target.value);
                setHasChanges(true);
              }}
              placeholder="First name"
              className="bg-secondary border-border"
            />
          </div>
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">Last Name</label>
            <Input
              value={lastName}
              onChange={(e) => {
                setLastName(e.target.value);
                setHasChanges(true);
              }}
              placeholder="Last name"
              className="bg-secondary border-border"
            />
          </div>
        </div>

        {/* LinkedIn & GitHub */}
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">LinkedIn URL</label>
            <Input
              value={linkedinUrl}
              onChange={(e) => {
                setLinkedinUrl(e.target.value);
                setHasChanges(true);
              }}
              placeholder="https://linkedin.com/in/..."
              className="bg-secondary border-border"
            />
          </div>
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">GitHub Username</label>
            <Input
              value={githubUsername}
              onChange={(e) => {
                setGithubUsername(e.target.value);
                setHasChanges(true);
              }}
              placeholder="username"
              className="bg-secondary border-border"
            />
          </div>
        </div>

        {/* Background / Career Narrative */}
        <div>
          <label className="text-xs text-muted-foreground mb-1.5 block">
            Background <span className="text-muted-foreground">(Your career story in 100-150 words)</span>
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
            className="w-full p-3 rounded-lg bg-secondary border border-border text-foreground text-sm resize-none focus:outline-none focus:border-primary min-h-[120px] overflow-hidden"
          />
        </div>

        {/* Experience, Seniority, Function */}
        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">Years of Experience</label>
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
              className="bg-secondary border-border"
            />
          </div>
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block">Seniority Level</label>
            <select
              value={seniority}
              onChange={(e) => {
                setSeniority(e.target.value);
                setHasChanges(true);
              }}
              className="w-full h-10 px-3 rounded-lg bg-secondary border border-border text-foreground text-sm focus:outline-none focus:border-primary cursor-pointer"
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
            <label className="text-xs text-muted-foreground mb-1.5 block">Function</label>
            <Input
              value={jobFunction}
              onChange={(e) => {
                setJobFunction(e.target.value);
                setHasChanges(true);
              }}
              placeholder="e.g., Engineering, Product"
              className="bg-secondary border-border"
            />
          </div>
        </div>

        {/* Top Skills */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">
            Top Skills <span className="text-muted-foreground">(5-10 prioritized skills)</span>
          </label>
          <div className="flex flex-wrap gap-2 mb-3">
            {topSkills.map((skill) => (
              <Badge
                key={skill}
                variant="outline"
                className="bg-secondary/50 text-foreground text-xs h-7 pl-2.5 pr-1.5 flex items-center gap-1"
              >
                {skill}
                <button
                  onClick={() => handleRemoveSkill(skill)}
                  className="ml-0.5 hover:text-destructive transition-colors cursor-pointer"
                >
                  <X className="w-3 h-3" />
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
              placeholder="Add a skill..."
              className="bg-secondary border-border max-w-xs"
            />
            <Button size="sm" variant="secondary" onClick={handleAddSkill} className="cursor-pointer">
              <Plus className="w-3.5 h-3.5 mr-1" /> Add
            </Button>
          </div>
        </div>
      </div>
    </motion.div>
  );
}

function DocumentsTab({
  resume,
  resumeLoading,
  resumeError,
  uploadResume,
  deleteResume,
  isUploading,
  isDeleting,
  onRefetchProfileStatus,
  coverLetters,
  coverLettersLoading,
  coverLettersLoadingMore,
  coverLettersHasMore,
  loadMoreCoverLetters,
  tailoredResumes,
  tailoredResumesLoading,
  tailoredResumesLoadingMore,
  tailoredResumesHasMore,
  loadMoreTailoredResumes,
}: DocumentsTabProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const success = await uploadResume(file);
      if (success) {
        await onRefetchProfileStatus();
      }
    }
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (file) {
      const success = await uploadResume(file);
      if (success) {
        await onRefetchProfileStatus();
      }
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

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* Resume */}
      <div className="glass-card p-6 space-y-4">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <FileText className="w-3.5 h-3.5" /> Resume
        </h3>

        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          onChange={handleFileSelect}
          className="hidden"
        />

        {resumeError && (
          <div className="mb-4 p-3 rounded-lg bg-error/10 border border-error/20 flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-error" />
            <span className="text-sm text-error">{resumeError}</span>
          </div>
        )}

        {resumeLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : resume ? (
          <div className="flex items-center justify-between p-4 rounded-lg bg-elevated">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-accent/10 flex items-center justify-center">
                <FileText className="h-5 w-5 text-accent" />
              </div>
              <div>
                <p className="text-sm font-medium text-foreground">{resume.file_name}</p>
                <p className="text-xs text-muted-foreground">
                  {formatFileSize(resume.size_bytes)} • Uploaded {formatDate(resume.uploaded_at)}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="ghost" size="sm" onClick={() => fileInputRef.current?.click()} disabled={isUploading} className="cursor-pointer">
                {isUploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <><Upload className="h-4 w-4 mr-1" />Replace</>}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => window.open(resume.download_url, '_blank')} className="cursor-pointer">
                <Download className="h-4 w-4 mr-1" />Download
              </Button>
              <Button variant="ghost" size="sm" className="text-error hover:text-error cursor-pointer" onClick={async () => {
                const success = await deleteResume();
                if (success) {
                  await onRefetchProfileStatus();
                }
              }} disabled={isDeleting}>
                {isDeleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
              </Button>
            </div>
          </div>
        ) : (
          <div
            className="border-2 border-dashed border-border rounded-lg p-8 text-center hover:border-accent/50 transition-colors cursor-pointer"
            onClick={() => fileInputRef.current?.click()}
            onDrop={handleDrop}
            onDragOver={handleDragOver}
          >
            {isUploading ? (
              <div className="flex flex-col items-center gap-2">
                <Loader2 className="h-8 w-8 animate-spin text-accent" />
                <p className="text-sm text-muted-foreground">Uploading...</p>
              </div>
            ) : (
              <>
                <Upload className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
                <p className="text-sm text-muted-foreground mb-1">Drop your resume here or click to browse</p>
                <p className="text-xs text-muted-foreground">PDF or DOCX, max 10MB</p>
              </>
            )}
          </div>
        )}
      </div>

      {/* Tailored Resumes */}
      <div className="glass-card p-6 space-y-4">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <FileText className="w-3.5 h-3.5" /> Tailored Resumes
        </h3>

        {tailoredResumesLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : tailoredResumes.length === 0 ? (
          <div className="text-center py-8">
            <FolderOpen className="h-10 w-10 text-muted-foreground mx-auto mb-3" />
            <p className="text-sm text-muted-foreground">No tailored resumes yet</p>
            <p className="text-xs text-muted-foreground mt-1">
              Resumes tailored per job will appear here.
            </p>
          </div>
        ) : (
          <TailoredResumeList
            resumes={tailoredResumes}
            formatDate={formatDate}
            isLoadingMore={tailoredResumesLoadingMore}
            hasMore={tailoredResumesHasMore}
            onLoadMore={loadMoreTailoredResumes}
          />
        )}
      </div>

      {/* Cover Letters */}
      <div className="glass-card p-6 space-y-4">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <FileText className="w-3.5 h-3.5" /> Cover Letters
        </h3>

        {coverLettersLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : coverLetters.length === 0 ? (
          <div className="text-center py-8">
            <FolderOpen className="h-10 w-10 text-muted-foreground mx-auto mb-3" />
            <p className="text-sm text-muted-foreground">No cover letters yet</p>
            <p className="text-xs text-muted-foreground mt-1">
              Cover letters generated during applications will appear here.
            </p>
          </div>
        ) : (
          <CoverLetterList
            coverLetters={coverLetters}
            formatDate={formatDate}
            isLoadingMore={coverLettersLoadingMore}
            hasMore={coverLettersHasMore}
            onLoadMore={loadMoreCoverLetters}
          />
        )}
      </div>
    </motion.div>
  );
}

async function downloadDocumentPdf(
  url: string,
  fallbackFilename: string,
  toast: ReturnType<typeof useToast>['toast'],
  errorMessage: string,
  logout?: () => Promise<void>,
): Promise<void> {
  const response = await fetch(url, { credentials: 'include' });
  if (response.status === 401 && logout) {
    await logout();
    return;
  }
  if (!response.ok) {
    toast({ title: errorMessage, variant: 'error' });
    return;
  }
  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition');
  const match = disposition?.match(/filename="?([^";\n]+)"?/);
  const filename = match?.[1] ?? fallbackFilename;
  const blobUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = blobUrl;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(blobUrl);
}

function CoverLetterList({ coverLetters, formatDate, isLoadingMore, hasMore, onLoadMore }: {
  coverLetters: import('@/types').CoverLetterSummary[];
  formatDate: (dateStr?: string) => string;
  isLoadingMore: boolean;
  hasMore: boolean;
  onLoadMore: () => Promise<void>;
}) {
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const { toast } = useToast();
  const { logout } = useAuth();

  const handleDownload = async (jobId: string) => {
    setLoadingId(jobId);
    try {
      await downloadDocumentPdf(
        API_ENDPOINTS.TRACKING_JOBS.DOCUMENT_COVER_LETTER(jobId),
        'Cover_Letter.pdf',
        toast,
        'Failed to download cover letter',
        logout,
      );
    } catch {
      toast({ title: 'Failed to download cover letter', variant: 'error' });
    } finally {
      setLoadingId(null);
    }
  };

  return (
    <div className="space-y-3">
      {coverLetters.map((cl) => {
        const isExpanded = expandedId === cl.job_id;
        return (
          <div key={cl.job_id} className="rounded-lg bg-elevated overflow-hidden">
            <div className="flex items-start gap-3 p-4">
              {cl.company_logo_url ? (
                <img src={cl.company_logo_url} alt="" className="w-10 h-10 rounded-lg object-contain bg-white p-1" />
              ) : (
                <div className="w-10 h-10 rounded-lg bg-accent/10 flex items-center justify-center shrink-0">
                  <Building2 className="h-5 w-5 text-accent" />
                </div>
              )}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-foreground truncate">
                  {cl.job_title ?? 'Untitled Role'}
                </p>
                <p className="text-xs text-muted-foreground">
                  {cl.company_name ?? 'Unknown Company'}
                  {cl.generated_at && ` · ${formatDate(cl.generated_at)}`}
                </p>
                {!isExpanded && (
                  <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
                    {cl.text_preview}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-1 shrink-0">
                {cl.application_state === 'submitted' && (
                  <Badge variant="secondary" className="text-xs mr-1">Applied</Badge>
                )}
                <Button
                  variant="ghost"
                  size="sm"
                  className="cursor-pointer"
                  onClick={() => handleDownload(cl.job_id)}
                  disabled={loadingId === cl.job_id}
                >
                  {loadingId === cl.job_id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  className="cursor-pointer"
                  onClick={() => setExpandedId(isExpanded ? null : cl.job_id)}
                >
                  {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </Button>
              </div>
            </div>
            {isExpanded && (
              <div className="px-4 pb-4 pt-0">
                <div className="p-3 rounded-md bg-secondary/50 text-sm text-foreground whitespace-pre-wrap leading-relaxed max-h-96 overflow-y-auto">
                  {cl.text}
                </div>
              </div>
            )}
          </div>
        );
      })}
      {hasMore && (
        <div className="flex justify-center pt-2">
          <Button
            variant="ghost"
            size="sm"
            className="cursor-pointer text-muted-foreground"
            onClick={onLoadMore}
            disabled={isLoadingMore}
          >
            {isLoadingMore ? (
              <><Loader2 className="h-4 w-4 mr-1.5 animate-spin" />Loading...</>
            ) : (
              'Load more'
            )}
          </Button>
        </div>
      )}
    </div>
  );
}

function TailoredResumeList({ resumes, formatDate, isLoadingMore, hasMore, onLoadMore }: {
  resumes: import('@/types').TailoredResumeSummary[];
  formatDate: (dateStr?: string) => string;
  isLoadingMore: boolean;
  hasMore: boolean;
  onLoadMore: () => Promise<void>;
}) {
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const { toast } = useToast();
  const { logout } = useAuth();

  const handleDownload = async (jobId: string) => {
    setLoadingId(jobId);
    try {
      await downloadDocumentPdf(
        API_ENDPOINTS.TRACKING_JOBS.DOCUMENT_RESUME(jobId),
        'Resume.pdf',
        toast,
        'Failed to download resume',
        logout,
      );
    } catch {
      toast({ title: 'Failed to download resume', variant: 'error' });
    } finally {
      setLoadingId(null);
    }
  };

  return (
    <div className="space-y-3">
      {resumes.map((r) => {
        const isExpanded = expandedId === r.job_id;
        return (
          <div key={r.job_id} className="rounded-lg bg-elevated overflow-hidden">
            <div className="flex items-start gap-3 p-4">
              {r.company_logo_url ? (
                <img src={r.company_logo_url} alt="" className="w-10 h-10 rounded-lg object-contain bg-white p-1" />
              ) : (
                <div className="w-10 h-10 rounded-lg bg-accent/10 flex items-center justify-center shrink-0">
                  <Building2 className="h-5 w-5 text-accent" />
                </div>
              )}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-foreground truncate">
                  {r.job_title ?? 'Untitled Role'}
                </p>
                <p className="text-xs text-muted-foreground">
                  {r.company_name ?? 'Unknown Company'}
                  {r.generated_at && ` · ${formatDate(r.generated_at)}`}
                </p>
                {!isExpanded && (
                  <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
                    {r.text_preview}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-1 shrink-0">
                {r.application_state === 'submitted' && (
                  <Badge variant="secondary" className="text-xs mr-1">Applied</Badge>
                )}
                <Button
                  variant="ghost"
                  size="sm"
                  className="cursor-pointer"
                  onClick={() => handleDownload(r.job_id)}
                  disabled={loadingId === r.job_id}
                >
                  {loadingId === r.job_id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  className="cursor-pointer"
                  onClick={() => setExpandedId(isExpanded ? null : r.job_id)}
                >
                  {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </Button>
              </div>
            </div>
            {isExpanded && (
              <div className="px-4 pb-4 pt-0">
                <div className="p-3 rounded-md bg-secondary/50 text-sm text-foreground whitespace-pre-wrap leading-relaxed max-h-96 overflow-y-auto">
                  {r.text}
                </div>
              </div>
            )}
          </div>
        );
      })}
      {hasMore && (
        <div className="flex justify-center pt-2">
          <Button
            variant="ghost"
            size="sm"
            className="cursor-pointer text-muted-foreground"
            onClick={onLoadMore}
            disabled={isLoadingMore}
          >
            {isLoadingMore ? (
              <><Loader2 className="h-4 w-4 mr-1.5 animate-spin" />Loading...</>
            ) : (
              'Load more'
            )}
          </Button>
        </div>
      )}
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
  const [hasChanges, setHasChanges] = useState(false);

  useEffect(() => {
    if (userContext?.profile) {
      const profile = userContext.profile;
      setTargetRoles(profile.target_roles || []);
      setMinSalary(profile.min_salary ?? profile.salary_min ?? '');
      setRemotePreference(profile.remote_preference || '');
      setLocations(profile.locations || profile.location_preferences || []);
      setCompanyStages(profile.company_stages || profile.preferred_stages || []);
      setCompanySizes(profile.company_sizes || profile.target_company_sizes || profile.preferred_sizes || []);
      setIndustries(profile.industries || profile.target_industries || []);
      setHasChanges(false);
    }
  }, [userContext]);

  const handleSave = async () => {
    const success = await onUpdate({
      target_roles: targetRoles.length > 0 ? targetRoles : undefined,
      min_salary: minSalary !== '' ? minSalary : undefined,
      remote_preference: remotePreference || undefined,
      locations: locations.length > 0 ? locations : undefined,
      company_stages: companyStages.length > 0 ? companyStages : undefined,
      company_sizes: companySizes.length > 0 ? companySizes : undefined,
      industries: industries.length > 0 ? industries : undefined,
    });
    if (success) {
      setHasChanges(false);
      await onRefetchProfileStatus();
    }
  };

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

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error">{error}</p>
      </div>
    );
  }

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* AI tip */}
      <div className="rounded-lg border border-primary/20 bg-primary/5 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Let AI find your perfect fit</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            Tell your AI assistant: <span className="text-primary">"Update my preferences to target Series A startups in fintech"</span>
            — Melting uses your preferences to surface the best matching opportunities.
          </p>
        </div>
      </div>

      {/* Job Targets */}
      <div className="glass-card p-6 space-y-5">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <Target className="w-3.5 h-3.5" /> Job Targets
        </h3>

        {/* Target Roles */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">
            Target Roles <span className="text-muted-foreground">(job titles you're looking for)</span>
          </label>
          <div className="flex flex-wrap gap-2 mb-3">
            {targetRoles.map((role) => (
              <Badge key={role} variant="outline" className="bg-secondary/50 text-foreground text-xs h-7 pl-2.5 pr-1.5 flex items-center gap-1">
                {role}
                <button onClick={() => handleRemoveRole(role)} className="ml-0.5 hover:text-destructive transition-colors cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </Badge>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={newRole}
              onChange={(e) => setNewRole(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddRole(); } }}
              placeholder="Add a role..."
              className="bg-secondary border-border max-w-xs"
            />
            <Button size="sm" variant="secondary" onClick={handleAddRole} className="cursor-pointer">
              <Plus className="w-3.5 h-3.5 mr-1" /> Add
            </Button>
          </div>
        </div>

        {/* Minimum Salary */}
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-xs text-muted-foreground mb-1.5 block flex items-center gap-1">
              <DollarSign className="w-3 h-3" /> Minimum Salary <span className="text-muted-foreground">(annual USD)</span>
            </label>
            <Input
              type="number"
              value={minSalary}
              onChange={(e) => {
                setMinSalary(e.target.value ? parseInt(e.target.value, 10) : '');
                setHasChanges(true);
              }}
              placeholder="e.g., 150000"
              className="bg-secondary border-border"
            />
          </div>
        </div>

        {/* Remote Preference */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">Remote Preference</label>
          <div className="flex flex-wrap gap-2">
            {REMOTE_PREFERENCES.map((option) => {
              const isSelected = remotePreference === option;
              return (
                <button
                  key={option}
                  onClick={() => { setRemotePreference(option); setHasChanges(true); }}
                  className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all cursor-pointer ${
                    isSelected
                      ? 'bg-primary/15 text-primary border border-primary/30'
                      : 'bg-secondary text-muted-foreground border border-transparent hover:text-foreground'
                  }`}
                >
                  {option.charAt(0).toUpperCase() + option.slice(1)}
                </button>
              );
            })}
          </div>
        </div>

        {/* Preferred Locations */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">
            Preferred Locations <span className="text-muted-foreground">(or "Remote" if fully flexible)</span>
          </label>
          <div className="flex flex-wrap gap-2 mb-3">
            {locations.map((loc) => (
              <Badge key={loc} variant="outline" className="bg-secondary/50 text-foreground text-xs h-7 pl-2.5 pr-1.5 flex items-center gap-1">
                {loc}
                <button onClick={() => handleRemoveLocation(loc)} className="ml-0.5 hover:text-destructive transition-colors cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </Badge>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={newLocation}
              onChange={(e) => setNewLocation(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddLocation(); } }}
              placeholder="Add a location..."
              className="bg-secondary border-border max-w-xs"
            />
            <Button size="sm" variant="secondary" onClick={handleAddLocation} className="cursor-pointer">
              <Plus className="w-3.5 h-3.5 mr-1" /> Add
            </Button>
          </div>
        </div>
      </div>

      {/* Company Preferences */}
      <div className="glass-card p-6 space-y-5">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <Building2 className="w-3.5 h-3.5" /> Company Preferences
        </h3>

        {/* Company Stage */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">Preferred Company Stage</label>
          <div className="flex flex-wrap gap-2">
            {COMPANY_STAGES.map((stage) => {
              const isSelected = companyStages.includes(stage);
              return (
                <button
                  key={stage}
                  onClick={() => toggleCompanyStage(stage)}
                  className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all cursor-pointer ${
                    isSelected
                      ? 'bg-primary/15 text-primary border border-primary/30'
                      : 'bg-secondary text-muted-foreground border border-transparent hover:text-foreground'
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
          <label className="text-xs text-muted-foreground mb-2 block">Preferred Company Size</label>
          <div className="flex flex-wrap gap-2">
            {COMPANY_SIZES.map((size) => {
              const isSelected = companySizes.includes(size);
              return (
                <button
                  key={size}
                  onClick={() => toggleCompanySize(size)}
                  className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all cursor-pointer ${
                    isSelected
                      ? 'bg-primary/15 text-primary border border-primary/30'
                      : 'bg-secondary text-muted-foreground border border-transparent hover:text-foreground'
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
          <label className="text-xs text-muted-foreground mb-2 block">Preferred Industries</label>
          <div className="flex flex-wrap gap-2 mb-3">
            {industries.map((ind) => (
              <Badge key={ind} variant="outline" className="bg-secondary/50 text-foreground text-xs h-7 pl-2.5 pr-1.5 flex items-center gap-1">
                {ind}
                <button onClick={() => handleRemoveIndustry(ind)} className="ml-0.5 hover:text-destructive transition-colors cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </Badge>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={newIndustry}
              onChange={(e) => setNewIndustry(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddIndustry(); } }}
              placeholder="Add an industry..."
              className="bg-secondary border-border max-w-xs"
            />
            <Button size="sm" variant="secondary" onClick={handleAddIndustry} className="cursor-pointer">
              <Plus className="w-3.5 h-3.5 mr-1" /> Add
            </Button>
          </div>
        </div>
      </div>

      {/* Save button */}
      {hasChanges && (
        <div className="flex justify-end">
          <Button onClick={handleSave} disabled={isUpdating} className="cursor-pointer">
            {isUpdating ? (
              <>
                <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                Saving...
              </>
            ) : (
              'Save Preferences'
            )}
          </Button>
        </div>
      )}
    </motion.div>
  );
}

function OutreachTab({ userContext, isLoading, error, onUpdate, isUpdating, onRefetchProfileStatus }: PreferencesTabProps) {
  const pitchRef = useRef<HTMLTextAreaElement>(null);

  const autoResize = useCallback((textarea: HTMLTextAreaElement | null) => {
    if (textarea) {
      textarea.style.height = 'auto';
      textarea.style.height = `${textarea.scrollHeight}px`;
    }
  }, []);

  const [pitch, setPitch] = useState('');
  const [differentiators, setDifferentiators] = useState<string[]>([]);
  const [tone, setTone] = useState('');
  const [newDifferentiator, setNewDifferentiator] = useState('');
  const [hasChanges, setHasChanges] = useState(false);

  useEffect(() => {
    if (userContext?.profile) {
      const profile = userContext.profile;
      setPitch(profile.pitch || '');
      setDifferentiators(profile.differentiators || []);
      setTone(profile.tone || '');
      setHasChanges(false);
    }
  }, [userContext]);

  useEffect(() => {
    autoResize(pitchRef.current);
  }, [pitch, autoResize]);

  const handleSave = async () => {
    const success = await onUpdate({
      pitch: pitch || undefined,
      differentiators: differentiators.length > 0 ? differentiators : undefined,
      tone: tone || undefined,
    });
    if (success) {
      setHasChanges(false);
      await onRefetchProfileStatus();
    }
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

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error">{error}</p>
      </div>
    );
  }

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* AI tip */}
      <div className="rounded-lg border border-primary/20 bg-primary/5 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Refine your outreach voice</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            Tell your AI assistant: <span className="text-primary">"Help me rewrite my elevator pitch to sound more conversational"</span>
            — Melting uses your profile to craft personalized outreach for every contact.
          </p>
        </div>
      </div>

      <div className="glass-card p-6 space-y-5">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <MessageSquare className="w-3.5 h-3.5" /> Outreach Style
        </h3>

        {/* Pitch */}
        <div>
          <label className="text-xs text-muted-foreground mb-1.5 block">
            Elevator Pitch <span className="text-muted-foreground">(2-3 sentences)</span>
          </label>
          <textarea
            ref={pitchRef}
            value={pitch}
            onChange={(e) => { setPitch(e.target.value); setHasChanges(true); autoResize(e.target); }}
            placeholder="A brief intro that explains who you are and what you're looking for..."
            className="w-full p-3 rounded-lg bg-secondary border border-border text-foreground text-sm resize-none focus:outline-none focus:border-primary min-h-[80px] overflow-hidden"
          />
        </div>

        {/* Differentiators */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">
            What Makes You Stand Out <span className="text-muted-foreground">(3-5 unique selling points)</span>
          </label>
          <div className="flex flex-wrap gap-2 mb-3">
            {differentiators.map((diff) => (
              <Badge key={diff} variant="outline" className="bg-secondary/50 text-foreground text-xs h-7 pl-2.5 pr-1.5 flex items-center gap-1">
                {diff}
                <button onClick={() => handleRemoveDifferentiator(diff)} className="ml-0.5 hover:text-destructive transition-colors cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </Badge>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={newDifferentiator}
              onChange={(e) => setNewDifferentiator(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddDifferentiator(); } }}
              placeholder="Add a differentiator..."
              className="bg-secondary border-border max-w-sm"
            />
            <Button size="sm" variant="secondary" onClick={handleAddDifferentiator} className="cursor-pointer">
              <Plus className="w-3.5 h-3.5 mr-1" /> Add
            </Button>
          </div>
        </div>

        {/* Tone */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">Preferred Tone</label>
          <div className="flex flex-wrap gap-2">
            {TONES.map((t) => {
              const isSelected = tone === t;
              return (
                <button
                  key={t}
                  onClick={() => { setTone(t); setHasChanges(true); }}
                  className={`px-3 py-1.5 rounded-full text-xs font-medium transition-all cursor-pointer ${
                    isSelected
                      ? 'bg-primary/15 text-primary border border-primary/30'
                      : 'bg-secondary text-muted-foreground border border-transparent hover:text-foreground'
                  }`}
                >
                  {t.charAt(0).toUpperCase() + t.slice(1)}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Save button */}
      {hasChanges && (
        <div className="flex justify-end">
          <Button onClick={handleSave} disabled={isUpdating} className="cursor-pointer">
            {isUpdating ? (
              <>
                <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                Saving...
              </>
            ) : (
              'Save Outreach'
            )}
          </Button>
        </div>
      )}
    </motion.div>
  );
}

function MotivationTab({ userContext, isLoading, error, onUpdate, isUpdating, onRefetchProfileStatus }: PreferencesTabProps) {
  const [goals, setGoals] = useState<string[]>([]);
  const [values, setValues] = useState<string[]>([]);
  const [newGoal, setNewGoal] = useState('');
  const [newValue, setNewValue] = useState('');
  const [hasChanges, setHasChanges] = useState(false);

  useEffect(() => {
    if (userContext?.profile) {
      const profile = userContext.profile;
      setGoals(profile.goals || []);
      setValues(profile.values || []);
      setHasChanges(false);
    }
  }, [userContext]);

  const handleSave = async () => {
    const success = await onUpdate({
      goals: goals.length > 0 ? goals : undefined,
      values: values.length > 0 ? values : undefined,
    });
    if (success) {
      setHasChanges(false);
      await onRefetchProfileStatus();
    }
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

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error">{error}</p>
      </div>
    );
  }

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      {/* AI tip */}
      <div className="rounded-lg border border-primary/20 bg-primary/5 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Your motivation powers better matches</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            Melting uses your motivation to rank companies and roles — surfacing opportunities that align with what actually matters to you.
          </p>
        </div>
      </div>

      <div className="glass-card p-6 space-y-5">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <Heart className="w-3.5 h-3.5" /> Motivation
        </h3>

        {/* Goals */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">What do you want from your next role?</label>
          <div className="flex flex-wrap gap-2 mb-3">
            {goals.map((goal) => (
              <Badge key={goal} variant="outline" className="bg-secondary/50 text-foreground text-xs h-7 pl-2.5 pr-1.5 flex items-center gap-1">
                {goal}
                <button onClick={() => handleRemoveGoal(goal)} className="ml-0.5 hover:text-destructive transition-colors cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </Badge>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={newGoal}
              onChange={(e) => setNewGoal(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddGoal(); } }}
              placeholder="Add a goal..."
              className="bg-secondary border-border max-w-xs"
            />
            <Button size="sm" variant="secondary" onClick={handleAddGoal} className="cursor-pointer">
              <Plus className="w-3.5 h-3.5 mr-1" /> Add
            </Button>
          </div>
        </div>

        {/* Values */}
        <div>
          <label className="text-xs text-muted-foreground mb-2 block">What matters to you in a workplace?</label>
          <div className="flex flex-wrap gap-2 mb-3">
            {values.map((val) => (
              <Badge key={val} variant="outline" className="bg-secondary/50 text-foreground text-xs h-7 pl-2.5 pr-1.5 flex items-center gap-1">
                {val}
                <button onClick={() => handleRemoveValue(val)} className="ml-0.5 hover:text-destructive transition-colors cursor-pointer">
                  <X className="w-3 h-3" />
                </button>
              </Badge>
            ))}
          </div>
          <div className="flex gap-2">
            <Input
              value={newValue}
              onChange={(e) => setNewValue(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddValue(); } }}
              placeholder="Add a value..."
              className="bg-secondary border-border max-w-xs"
            />
            <Button size="sm" variant="secondary" onClick={handleAddValue} className="cursor-pointer">
              <Plus className="w-3.5 h-3.5 mr-1" /> Add
            </Button>
          </div>
        </div>
      </div>

      {/* Save button */}
      {hasChanges && (
        <div className="flex justify-end">
          <Button onClick={handleSave} disabled={isUpdating} className="cursor-pointer">
            {isUpdating ? (
              <>
                <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                Saving...
              </>
            ) : (
              'Save Motivation'
            )}
          </Button>
        </div>
      )}
    </motion.div>
  );
}

function AiProfileHelpModal({ onClose }: { onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-background/80 backdrop-blur-sm" onClick={onClose} />
      <div className="relative z-10 w-full max-w-lg mx-4 glass-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold text-foreground">Build Your Profile with AI</h3>
          <button onClick={onClose} className="text-muted-foreground hover:text-foreground cursor-pointer">
            <X className="h-5 w-5" />
          </button>
        </div>
        <p className="text-sm text-muted-foreground">
          Connect your AI assistant (Claude, ChatGPT, etc.) to Melting and it can help fill out your profile automatically.
        </p>
        <div className="space-y-3">
          <div className="flex items-start gap-3">
            <div className="w-6 h-6 rounded-full bg-primary/20 text-primary flex items-center justify-center text-xs font-bold">1</div>
            <p className="text-sm text-foreground">Upload your resume in the Resume section above</p>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-6 h-6 rounded-full bg-primary/20 text-primary flex items-center justify-center text-xs font-bold">2</div>
            <p className="text-sm text-foreground">Connect Melting to your AI assistant in Settings → Connectors</p>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-6 h-6 rounded-full bg-primary/20 text-primary flex items-center justify-center text-xs font-bold">3</div>
            <p className="text-sm text-foreground">Ask your AI: "Read my resume and let's complete my Melting profile"</p>
          </div>
        </div>
        <Button onClick={onClose} className="w-full cursor-pointer">Got it</Button>
      </div>
    </div>
  );
}
