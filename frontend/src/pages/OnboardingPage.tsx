import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { Button, Input } from '@/components/ui';
import { cn } from '@/lib/utils';
import { API_ENDPOINTS } from '@/lib/constants';
import { useProfileStatus } from '@/contexts/ProfileStatusContext';

type OnboardingStep = 1 | 2 | 3 | 4 | 5 | 6;

interface OnboardingData {
  resumeFile: File | null;
  function: string;
  seniority: string;
  yearsTotal: string;
  yearsInFunction: string;
  summary: string;
  targetRoles: string;
  minSalary: string;
  remotePreference: string;
  preferredLocations: string;
  companyStages: string[];
  companySizes: string[];
  skills: string[];
  goals: string[];
  gmailConnected: boolean;
}

const initialData: OnboardingData = {
  resumeFile: null,
  function: '',
  seniority: '',
  yearsTotal: '',
  yearsInFunction: '',
  summary: '',
  targetRoles: '',
  minSalary: '',
  remotePreference: '',
  preferredLocations: '',
  companyStages: [],
  companySizes: [],
  skills: [],
  goals: [],
  gmailConnected: false,
};

export function OnboardingPage() {
  const navigate = useNavigate();
  const { refetch: refetchProfileStatus } = useProfileStatus();
  const [step, setStep] = useState<OnboardingStep>(1);
  const [data, setData] = useState<OnboardingData>(initialData);
  const [skillInput, setSkillInput] = useState('');
  const [goalInput, setGoalInput] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const updateData = (updates: Partial<OnboardingData>) => {
    setData(prev => ({ ...prev, ...updates }));
  };

  const goBack = () => {
    if (step > 1) setStep((step - 1) as OnboardingStep);
  };

  const goNext = () => {
    if (step < 6) setStep((step + 1) as OnboardingStep);
  };

  const handleFileUpload = async (file: File) => {
    const validTypes = [
      'application/pdf',
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    ];
    if (!validTypes.includes(file.type) && !file.name.endsWith('.pdf') && !file.name.endsWith('.docx')) {
      setSaveError('Please upload a PDF or DOCX file');
      return;
    }

    setSaveError(null);
    setIsSaving(true);

    try {
      // Upload resume to backend
      const formData = new FormData();
      formData.append('file', file);

      const response = await fetch(API_ENDPOINTS.USERS.RESUME, {
        method: 'POST',
        body: formData,
        credentials: 'include',
      });

      if (!response.ok) {
        throw new Error('Failed to upload resume');
      }

      updateData({ resumeFile: file });
      goNext();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Failed to upload resume');
    } finally {
      setIsSaving(false);
    }
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) await handleFileUpload(file);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const toggleArrayItem = (array: string[], item: string, key: keyof OnboardingData) => {
    const newArray = array.includes(item)
      ? array.filter(i => i !== item)
      : [...array, item];
    updateData({ [key]: newArray } as Partial<OnboardingData>);
  };

  const addSkill = () => {
    if (skillInput.trim() && !data.skills.includes(skillInput.trim())) {
      updateData({ skills: [...data.skills, skillInput.trim()] });
      setSkillInput('');
    }
  };

  const removeSkill = (skill: string) => {
    updateData({ skills: data.skills.filter(s => s !== skill) });
  };

  const addGoal = () => {
    if (goalInput.trim() && !data.goals.includes(goalInput.trim())) {
      updateData({ goals: [...data.goals, goalInput.trim()] });
      setGoalInput('');
    }
  };

  const removeGoal = (goal: string) => {
    updateData({ goals: data.goals.filter(g => g !== goal) });
  };

  const handleComplete = async () => {
    setIsSaving(true);
    setSaveError(null);

    try {
      // Build profile update payload
      const profileData: Record<string, unknown> = {};

      if (data.function) profileData.function = data.function;
      if (data.seniority) profileData.seniority = data.seniority;
      if (data.yearsTotal) profileData.experience_years = parseInt(data.yearsTotal, 10);
      if (data.summary) profileData.background = data.summary;
      if (data.targetRoles) {
        profileData.target_roles = data.targetRoles.split(',').map(r => r.trim()).filter(Boolean);
      }
      if (data.minSalary) {
        const salary = parseInt(data.minSalary.replace(/[^0-9]/g, ''), 10);
        if (!isNaN(salary)) profileData.min_salary = salary;
      }
      if (data.remotePreference) profileData.remote_preference = data.remotePreference;
      if (data.preferredLocations) {
        profileData.locations = data.preferredLocations.split(',').map(l => l.trim()).filter(Boolean);
      }
      if (data.companyStages.length > 0) profileData.company_stages = data.companyStages;
      if (data.companySizes.length > 0) profileData.company_sizes = data.companySizes;
      if (data.skills.length > 0) profileData.top_skills = data.skills;
      if (data.goals.length > 0) profileData.goals = data.goals;

      // Only save if there's data to save
      if (Object.keys(profileData).length > 0) {
        const response = await fetch(API_ENDPOINTS.USERS.ME, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(profileData),
          credentials: 'include',
        });

        if (!response.ok) {
          throw new Error('Failed to save profile');
        }
      }

      // Refresh profile status so wizard closes if complete
      await refetchProfileStatus();

      navigate('/connect-mcp');
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Failed to save profile');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-background flex flex-col">
      {/* Progress indicator - only show for steps 2-4 */}
      {step >= 2 && step <= 4 && (
        <div className="fixed top-0 left-0 right-0 h-1 bg-elevated">
          <div
            className="h-full bg-accent transition-all duration-300"
            style={{ width: `${((step - 1) / 3) * 100}%` }}
          />
        </div>
      )}

      <div className="flex-1 flex flex-col items-center justify-center px-4 py-12">
        <div className="w-full max-w-lg">
          {/* Step 1: Resume Upload */}
          {step === 1 && (
            <div className="text-center">
              <h1 className="text-2xl font-semibold text-foreground mb-2">
                Welcome to melting
              </h1>
              <p className="text-muted-foreground mb-8">
                Let's set up your job search.
              </p>

              <div
                className={cn(
                  'border-2 border-dashed rounded-lg p-12 transition-colors',
                  isSaving ? 'border-accent bg-accent/10' : isDragging ? 'border-accent bg-accent/10' : 'border-border hover:border-secondary cursor-pointer'
                )}
                onDrop={handleDrop}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onClick={() => !isSaving && document.getElementById('resume-input')?.click()}
              >
                <input
                  id="resume-input"
                  type="file"
                  accept=".pdf,.docx"
                  className="hidden"
                  disabled={isSaving}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) handleFileUpload(file);
                  }}
                />
                {isSaving ? (
                  <div className="flex flex-col items-center">
                    <Loader2 className="h-8 w-8 animate-spin text-accent mb-2" />
                    <p className="text-foreground">Uploading...</p>
                  </div>
                ) : (
                  <>
                    <p className="text-foreground mb-1">Drop your resume here</p>
                    <p className="text-sm text-muted-foreground">or click to browse (PDF or DOCX)</p>
                  </>
                )}
              </div>

              {saveError && (
                <p className="mt-4 text-sm text-error">{saveError}</p>
              )}

              {data.resumeFile && (
                <p className="mt-4 text-sm text-success">
                  Uploaded: {data.resumeFile.name}
                </p>
              )}

              <button
                type="button"
                className="mt-6 text-sm text-muted-foreground hover:text-muted-foreground transition-colors"
                onClick={goNext}
              >
                Skip for now
              </button>
            </div>
          )}

          {/* Step 2: About You */}
          {step === 2 && (
            <div>
              <div className="flex items-center justify-between mb-8">
                <button
                  type="button"
                  onClick={goBack}
                  className="text-sm text-muted-foreground hover:text-foreground transition-colors"
                >
                  &larr; Back
                </button>
                <span className="text-sm text-muted-foreground">Step 1 of 3</span>
              </div>

              <h1 className="text-2xl font-semibold text-foreground mb-8 text-center">
                Tell us about yourself
              </h1>

              <div className="space-y-6">
                <div>
                  <p className="text-sm text-muted-foreground mb-3 font-medium">Current Role</p>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs text-muted-foreground mb-1.5">Function</label>
                      <select
                        value={data.function}
                        onChange={(e) => updateData({ function: e.target.value })}
                        className="w-full h-10 rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-accent focus:ring-1 focus:ring-accent focus:outline-none focus-visible:outline-none"
                      >
                        <option value="">Select...</option>
                        <option value="engineering">Engineering</option>
                        <option value="product">Product</option>
                        <option value="design">Design</option>
                        <option value="marketing">Marketing</option>
                        <option value="sales">Sales</option>
                        <option value="operations">Operations</option>
                        <option value="finance">Finance</option>
                        <option value="other">Other</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs text-muted-foreground mb-1.5">Seniority</label>
                      <select
                        value={data.seniority}
                        onChange={(e) => updateData({ seniority: e.target.value })}
                        className="w-full h-10 rounded-md border border-border bg-surface px-3 text-sm text-foreground focus:border-accent focus:ring-1 focus:ring-accent focus:outline-none focus-visible:outline-none"
                      >
                        <option value="">Select...</option>
                        <option value="entry">Entry Level</option>
                        <option value="mid">Mid Level</option>
                        <option value="senior">Senior</option>
                        <option value="staff">Staff</option>
                        <option value="principal">Principal</option>
                        <option value="manager">Manager</option>
                        <option value="director">Director</option>
                        <option value="vp">VP</option>
                        <option value="c-level">C-Level</option>
                      </select>
                    </div>
                  </div>
                </div>

                <div>
                  <p className="text-sm text-muted-foreground mb-3 font-medium">Years of Experience</p>
                  <div className="grid grid-cols-2 gap-4">
                    <Input
                      label="Total"
                      type="number"
                      value={data.yearsTotal}
                      onChange={(e) => updateData({ yearsTotal: e.target.value })}
                      min="0"
                    />
                    <Input
                      label="In current function"
                      type="number"
                      value={data.yearsInFunction}
                      onChange={(e) => updateData({ yearsInFunction: e.target.value })}
                      min="0"
                    />
                  </div>
                </div>

                <div>
                  <p className="text-sm text-muted-foreground mb-3 font-medium">Summary (optional)</p>
                  <textarea
                    value={data.summary}
                    onChange={(e) => updateData({ summary: e.target.value })}
                    placeholder="Write a brief professional summary, or ask your AI assistant to generate one from your resume"
                    className="w-full h-24 rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:border-accent focus:ring-1 focus:ring-accent focus:outline-none focus-visible:outline-none resize-none"
                  />
                  <button
                    type="button"
                    className="mt-2 text-sm text-accent hover:text-accent-hover transition-colors"
                  >
                    Generate with AI &rarr;
                  </button>
                </div>
              </div>

              <Button onClick={goNext} className="w-full mt-8">
                Continue &rarr;
              </Button>
            </div>
          )}

          {/* Step 3: Job Preferences */}
          {step === 3 && (
            <div>
              <div className="flex items-center justify-between mb-8">
                <button
                  type="button"
                  onClick={goBack}
                  className="text-sm text-muted-foreground hover:text-foreground transition-colors"
                >
                  &larr; Back
                </button>
                <span className="text-sm text-muted-foreground">Step 2 of 3</span>
              </div>

              <h1 className="text-2xl font-semibold text-foreground mb-8 text-center">
                What are you looking for?
              </h1>

              <div className="space-y-6">
                <div>
                  <Input
                    label="Target Roles"
                    value={data.targetRoles}
                    onChange={(e) => updateData({ targetRoles: e.target.value })}
                    placeholder="Senior Engineer, Staff Engineer"
                  />
                  <p className="text-xs text-muted-foreground mt-1">comma-separated</p>
                </div>

                <Input
                  label="Minimum Salary"
                  type="text"
                  value={data.minSalary}
                  onChange={(e) => updateData({ minSalary: e.target.value })}
                  placeholder="$180,000"
                />

                <div>
                  <p className="text-sm text-muted-foreground mb-3 font-medium">Remote Preference</p>
                  <div className="flex flex-wrap gap-2">
                    {['Remote', 'Hybrid', 'Onsite', 'Flexible'].map((option) => (
                      <button
                        key={option}
                        type="button"
                        onClick={() => updateData({ remotePreference: option.toLowerCase() })}
                        className={cn(
                          'px-4 py-2 rounded-md text-sm transition-colors',
                          data.remotePreference === option.toLowerCase()
                            ? 'bg-accent text-white'
                            : 'bg-elevated text-muted-foreground hover:text-foreground'
                        )}
                      >
                        {option}
                      </button>
                    ))}
                  </div>
                </div>

                <Input
                  label="Preferred Locations"
                  value={data.preferredLocations}
                  onChange={(e) => updateData({ preferredLocations: e.target.value })}
                  placeholder="San Francisco, New York"
                />

                <div>
                  <p className="text-sm text-muted-foreground mb-3 font-medium">Company Stage</p>
                  <div className="flex flex-wrap gap-2">
                    {['Seed', 'Series A', 'Series B', 'Series C', 'Growth', 'Public'].map((stage) => (
                      <button
                        key={stage}
                        type="button"
                        onClick={() => toggleArrayItem(data.companyStages, stage.toLowerCase(), 'companyStages')}
                        className={cn(
                          'px-3 py-1.5 rounded-md text-sm transition-colors',
                          data.companyStages.includes(stage.toLowerCase())
                            ? 'bg-accent text-white'
                            : 'bg-elevated text-muted-foreground hover:text-foreground'
                        )}
                      >
                        {stage}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <p className="text-sm text-muted-foreground mb-3 font-medium">Company Size</p>
                  <div className="flex flex-wrap gap-2">
                    {['1-10', '11-50', '51-200', '201-1000', '1000+'].map((size) => (
                      <button
                        key={size}
                        type="button"
                        onClick={() => toggleArrayItem(data.companySizes, size, 'companySizes')}
                        className={cn(
                          'px-3 py-1.5 rounded-md text-sm transition-colors',
                          data.companySizes.includes(size)
                            ? 'bg-accent text-white'
                            : 'bg-elevated text-muted-foreground hover:text-foreground'
                        )}
                      >
                        {size}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <Button onClick={goNext} className="w-full mt-8">
                Continue &rarr;
              </Button>
            </div>
          )}

          {/* Step 4: Skills & Goals */}
          {step === 4 && (
            <div>
              <div className="flex items-center justify-between mb-8">
                <button
                  type="button"
                  onClick={goBack}
                  className="text-sm text-muted-foreground hover:text-foreground transition-colors"
                >
                  &larr; Back
                </button>
                <span className="text-sm text-muted-foreground">Step 3 of 3</span>
              </div>

              <h1 className="text-2xl font-semibold text-foreground mb-8 text-center">
                What are your strengths?
              </h1>

              <div className="space-y-6">
                <div>
                  <p className="text-sm text-muted-foreground mb-3 font-medium">Skills</p>
                  <div className="flex gap-2 mb-2">
                    <Input
                      value={skillInput}
                      onChange={(e) => setSkillInput(e.target.value)}
                      placeholder="Python, Go, Kubernetes..."
                      onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addSkill())}
                    />
                    <Button type="button" variant="secondary" onClick={addSkill}>
                      + Add
                    </Button>
                  </div>
                  {data.skills.length > 0 && (
                    <div className="flex flex-wrap gap-2 mt-3">
                      {data.skills.map((skill) => (
                        <span
                          key={skill}
                          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-md bg-elevated text-sm text-foreground"
                        >
                          {skill}
                          <button
                            type="button"
                            onClick={() => removeSkill(skill)}
                            className="text-muted-foreground hover:text-error"
                          >
                            &times;
                          </button>
                        </span>
                      ))}
                    </div>
                  )}
                  <p className="text-xs text-muted-foreground mt-2">
                    Tip: Add your top 5-10 skills. You can always add more later in Settings.
                  </p>
                </div>

                <div>
                  <p className="text-sm text-muted-foreground mb-3 font-medium">Goals (optional)</p>
                  <p className="text-xs text-muted-foreground mb-2">What do you want in your next role?</p>
                  <div className="flex gap-2 mb-2">
                    <Input
                      value={goalInput}
                      onChange={(e) => setGoalInput(e.target.value)}
                      placeholder="Move into technical leadership..."
                      onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addGoal())}
                    />
                    <Button type="button" variant="secondary" onClick={addGoal}>
                      + Add
                    </Button>
                  </div>
                  {data.goals.length > 0 && (
                    <div className="space-y-2 mt-3">
                      {data.goals.map((goal) => (
                        <div
                          key={goal}
                          className="flex items-center justify-between px-3 py-2 rounded-md bg-elevated text-sm"
                        >
                          <span className="text-foreground">{goal}</span>
                          <button
                            type="button"
                            onClick={() => removeGoal(goal)}
                            className="text-muted-foreground hover:text-error"
                          >
                            &times;
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                  <p className="text-xs text-muted-foreground mt-2">
                    You can flesh out your profile later with your AI assistant.
                  </p>
                </div>
              </div>

              <Button onClick={goNext} className="w-full mt-8">
                Almost done &rarr;
              </Button>
            </div>
          )}

          {/* Step 5: Connect Gmail */}
          {step === 5 && (
            <div className="text-center">
              <button
                type="button"
                onClick={goBack}
                className="absolute top-6 left-6 text-sm text-muted-foreground hover:text-foreground transition-colors"
              >
                &larr; Back
              </button>

              <h1 className="text-2xl font-semibold text-foreground mb-4">
                One more thing
              </h1>
              <p className="text-muted-foreground mb-8">
                Connect Gmail to send emails directly from melting.
              </p>

              <Button
                onClick={() => {
                  // Mock Gmail connection
                  updateData({ gmailConnected: true });
                  goNext();
                }}
                className="mb-4"
              >
                Connect Gmail
              </Button>

              <div>
                <button
                  type="button"
                  className="text-sm text-muted-foreground hover:text-muted-foreground transition-colors"
                  onClick={goNext}
                >
                  Skip for now
                </button>
              </div>

              <p className="text-xs text-muted-foreground mt-8">
                You can always connect later in Settings.
              </p>
            </div>
          )}

          {/* Step 6: Done */}
          {step === 6 && (
            <div className="text-center">
              <h1 className="text-2xl font-semibold text-foreground mb-8">
                You're all set!
              </h1>

              <div className="bg-elevated rounded-lg p-6 text-left mb-8">
                <p className="text-sm text-muted-foreground mb-4">
                  Tip: Ask your AI assistant to enhance your profile
                </p>
                <p className="text-sm text-muted-foreground mb-4">
                  Open your connected AI assistant (Claude, ChatGPT, or Gemini) and try:
                </p>
                <div className="space-y-3">
                  <p className="text-sm text-foreground bg-surface rounded-md px-3 py-2">
                    "Generate my profile summary and extract skills from my resume"
                  </p>
                  <p className="text-sm text-foreground bg-surface rounded-md px-3 py-2">
                    "What companies match my background?"
                  </p>
                  <p className="text-sm text-foreground bg-surface rounded-md px-3 py-2">
                    "Find engineering jobs at Stripe"
                  </p>
                </div>
              </div>

              {saveError && (
                <p className="mb-4 text-sm text-error">{saveError}</p>
              )}

              <Button onClick={handleComplete} disabled={isSaving}>
                {isSaving ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Saving...
                  </>
                ) : (
                  'Go to Dashboard'
                )}
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
