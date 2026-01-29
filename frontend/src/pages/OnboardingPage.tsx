import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Input } from '@/components/ui';
import { cn } from '@/lib/utils';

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
  const [step, setStep] = useState<OnboardingStep>(1);
  const [data, setData] = useState<OnboardingData>(initialData);
  const [skillInput, setSkillInput] = useState('');
  const [goalInput, setGoalInput] = useState('');
  const [isDragging, setIsDragging] = useState(false);

  const updateData = (updates: Partial<OnboardingData>) => {
    setData(prev => ({ ...prev, ...updates }));
  };

  const goBack = () => {
    if (step > 1) setStep((step - 1) as OnboardingStep);
  };

  const goNext = () => {
    if (step < 6) setStep((step + 1) as OnboardingStep);
  };

  const handleFileUpload = (file: File) => {
    if (file.type === 'application/pdf' || file.name.endsWith('.pdf')) {
      updateData({ resumeFile: file });
      goNext();
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFileUpload(file);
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

  const handleComplete = () => {
    // In real app, would save onboarding data
    navigate('/');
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
              <h1 className="text-2xl font-semibold text-primary mb-2">
                Welcome to melting
              </h1>
              <p className="text-secondary mb-8">
                Let's set up your job search.
              </p>

              <div
                className={cn(
                  'border-2 border-dashed rounded-lg p-12 transition-colors cursor-pointer',
                  isDragging ? 'border-accent bg-accent/10' : 'border-border hover:border-secondary'
                )}
                onDrop={handleDrop}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onClick={() => document.getElementById('resume-input')?.click()}
              >
                <input
                  id="resume-input"
                  type="file"
                  accept=".pdf"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) handleFileUpload(file);
                  }}
                />
                <p className="text-primary mb-1">Drop your resume here</p>
                <p className="text-sm text-muted">or click to browse</p>
              </div>

              {data.resumeFile && (
                <p className="mt-4 text-sm text-success">
                  Uploaded: {data.resumeFile.name}
                </p>
              )}

              <button
                type="button"
                className="mt-6 text-sm text-muted hover:text-secondary transition-colors"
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
                  className="text-sm text-secondary hover:text-primary transition-colors"
                >
                  &larr; Back
                </button>
                <span className="text-sm text-muted">Step 1 of 3</span>
              </div>

              <h1 className="text-2xl font-semibold text-primary mb-8 text-center">
                Tell us about yourself
              </h1>

              <div className="space-y-6">
                <div>
                  <p className="text-sm text-secondary mb-3 font-medium">Current Role</p>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs text-muted mb-1.5">Function</label>
                      <select
                        value={data.function}
                        onChange={(e) => updateData({ function: e.target.value })}
                        className="w-full h-10 rounded-md border border-border bg-surface px-3 text-sm text-primary focus:border-accent focus:ring-1 focus:ring-accent focus:outline-none focus-visible:outline-none"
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
                      <label className="block text-xs text-muted mb-1.5">Seniority</label>
                      <select
                        value={data.seniority}
                        onChange={(e) => updateData({ seniority: e.target.value })}
                        className="w-full h-10 rounded-md border border-border bg-surface px-3 text-sm text-primary focus:border-accent focus:ring-1 focus:ring-accent focus:outline-none focus-visible:outline-none"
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
                  <p className="text-sm text-secondary mb-3 font-medium">Years of Experience</p>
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
                  <p className="text-sm text-secondary mb-3 font-medium">Summary (optional)</p>
                  <textarea
                    value={data.summary}
                    onChange={(e) => updateData({ summary: e.target.value })}
                    placeholder="Write a brief professional summary, or ask your AI assistant to generate one from your resume"
                    className="w-full h-24 rounded-md border border-border bg-surface px-3 py-2 text-sm text-primary placeholder:text-muted focus:border-accent focus:ring-1 focus:ring-accent focus:outline-none focus-visible:outline-none resize-none"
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
                  className="text-sm text-secondary hover:text-primary transition-colors"
                >
                  &larr; Back
                </button>
                <span className="text-sm text-muted">Step 2 of 3</span>
              </div>

              <h1 className="text-2xl font-semibold text-primary mb-8 text-center">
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
                  <p className="text-xs text-muted mt-1">comma-separated</p>
                </div>

                <Input
                  label="Minimum Salary"
                  type="text"
                  value={data.minSalary}
                  onChange={(e) => updateData({ minSalary: e.target.value })}
                  placeholder="$180,000"
                />

                <div>
                  <p className="text-sm text-secondary mb-3 font-medium">Remote Preference</p>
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
                            : 'bg-elevated text-secondary hover:text-primary'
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
                  <p className="text-sm text-secondary mb-3 font-medium">Company Stage</p>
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
                            : 'bg-elevated text-secondary hover:text-primary'
                        )}
                      >
                        {stage}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <p className="text-sm text-secondary mb-3 font-medium">Company Size</p>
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
                            : 'bg-elevated text-secondary hover:text-primary'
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
                  className="text-sm text-secondary hover:text-primary transition-colors"
                >
                  &larr; Back
                </button>
                <span className="text-sm text-muted">Step 3 of 3</span>
              </div>

              <h1 className="text-2xl font-semibold text-primary mb-8 text-center">
                What are your strengths?
              </h1>

              <div className="space-y-6">
                <div>
                  <p className="text-sm text-secondary mb-3 font-medium">Skills</p>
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
                          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-md bg-elevated text-sm text-primary"
                        >
                          {skill}
                          <button
                            type="button"
                            onClick={() => removeSkill(skill)}
                            className="text-muted hover:text-error"
                          >
                            &times;
                          </button>
                        </span>
                      ))}
                    </div>
                  )}
                  <p className="text-xs text-muted mt-2">
                    Tip: Add your top 5-10 skills. You can always add more later in Settings.
                  </p>
                </div>

                <div>
                  <p className="text-sm text-secondary mb-3 font-medium">Goals (optional)</p>
                  <p className="text-xs text-muted mb-2">What do you want in your next role?</p>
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
                          <span className="text-primary">{goal}</span>
                          <button
                            type="button"
                            onClick={() => removeGoal(goal)}
                            className="text-muted hover:text-error"
                          >
                            &times;
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                  <p className="text-xs text-muted mt-2">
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
                className="absolute top-6 left-6 text-sm text-secondary hover:text-primary transition-colors"
              >
                &larr; Back
              </button>

              <h1 className="text-2xl font-semibold text-primary mb-4">
                One more thing
              </h1>
              <p className="text-secondary mb-8">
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
                  className="text-sm text-muted hover:text-secondary transition-colors"
                  onClick={goNext}
                >
                  Skip for now
                </button>
              </div>

              <p className="text-xs text-muted mt-8">
                You can always connect later in Settings.
              </p>
            </div>
          )}

          {/* Step 6: Done */}
          {step === 6 && (
            <div className="text-center">
              <h1 className="text-2xl font-semibold text-primary mb-8">
                You're all set!
              </h1>

              <div className="bg-elevated rounded-lg p-6 text-left mb-8">
                <p className="text-sm text-secondary mb-4">
                  Tip: Ask your AI assistant to enhance your profile
                </p>
                <p className="text-sm text-muted mb-4">
                  Open your connected AI assistant (Claude, ChatGPT, or Gemini) and try:
                </p>
                <div className="space-y-3">
                  <p className="text-sm text-primary bg-surface rounded-md px-3 py-2">
                    "Generate my profile summary and extract skills from my resume"
                  </p>
                  <p className="text-sm text-primary bg-surface rounded-md px-3 py-2">
                    "What companies match my background?"
                  </p>
                  <p className="text-sm text-primary bg-surface rounded-md px-3 py-2">
                    "Find engineering jobs at Stripe"
                  </p>
                </div>
              </div>

              <Button onClick={handleComplete}>
                Go to Dashboard
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
