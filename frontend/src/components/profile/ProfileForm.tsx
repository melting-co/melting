import { useState, useEffect } from 'react';
import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { ResumeSection } from '@/components/settings/ResumeSection';
import { TagInput } from '@/components/settings/TagInput';
import { SelectDropdown, type SelectOption } from './SelectDropdown';
import { ListItemEditor } from './ListItemEditor';
import { useSettings } from '@/hooks/useSettings';
import type { UserProfile, Skill, Passion, Goal, Value, Function, Seniority } from '@/hooks/useProfile';

// Enum options
const FUNCTION_OPTIONS: SelectOption[] = [
  { value: 'engineering', label: 'Engineering' },
  { value: 'product', label: 'Product' },
  { value: 'design', label: 'Design' },
  { value: 'data', label: 'Data' },
  { value: 'marketing', label: 'Marketing' },
  { value: 'sales', label: 'Sales' },
  { value: 'operations', label: 'Operations' },
  { value: 'finance', label: 'Finance' },
  { value: 'legal', label: 'Legal' },
  { value: 'hr', label: 'HR' },
  { value: 'other', label: 'Other' },
];

const SENIORITY_OPTIONS: SelectOption[] = [
  { value: 'entry', label: 'Entry Level' },
  { value: 'mid', label: 'Mid Level' },
  { value: 'senior', label: 'Senior' },
  { value: 'staff', label: 'Staff' },
  { value: 'principal', label: 'Principal' },
  { value: 'manager', label: 'Manager' },
  { value: 'director', label: 'Director' },
  { value: 'vp', label: 'VP' },
  { value: 'c_level', label: 'C-Level' },
];

const REMOTE_OPTIONS: SelectOption[] = [
  { value: 'remote', label: 'Remote' },
  { value: 'hybrid', label: 'Hybrid' },
  { value: 'onsite', label: 'On-site' },
  { value: 'flexible', label: 'Flexible' },
];

const PROFICIENCY_OPTIONS: SelectOption[] = [
  { value: 'expert', label: 'Expert' },
  { value: 'advanced', label: 'Advanced' },
  { value: 'intermediate', label: 'Intermediate' },
  { value: 'learning', label: 'Learning' },
];

const TIMEFRAME_OPTIONS: SelectOption[] = [
  { value: '', label: 'Not specified' },
  { value: 'short_term', label: 'Short Term (< 1 year)' },
  { value: 'mid_term', label: 'Mid Term (1-3 years)' },
  { value: 'long_term', label: 'Long Term (3+ years)' },
];

const STAGE_OPTIONS = ['Seed', 'Series A', 'Series B', 'Growth', 'Public'];
const SIZE_OPTIONS = ['1-10', '11-50', '51-200', '201-1000', '1000+'];

interface ProfileFormProps {
  profile: UserProfile | null;
  isLoading: boolean;
  error: string | null;
  isSaving: boolean;
  isGenerating: boolean;
  onSave: (updates: Partial<UserProfile>) => Promise<boolean>;
  onGenerateBrief: (formData: Partial<UserProfile>) => Promise<boolean>;
  onRefetch: () => void;
}

export function ProfileForm({
  profile,
  isLoading,
  error,
  isSaving,
  isGenerating,
  onSave,
  onGenerateBrief,
  onRefetch,
}: ProfileFormProps) {
  // Resume and basic profile operations from useSettings
  const {
    userInfo,
    resumeInfo,
    uploadResume,
    downloadResume,
    deleteResume,
    updateUserInfo,
    isSaving: isResumeSaving,
  } = useSettings();

  // Local state for basic identity fields (from user_info)
  const [basicInfo, setBasicInfo] = useState({
    first_name: '',
    last_name: '',
    linkedin_url: '',
    github_username: '',
  });
  const [hasBasicInfoChanges, setHasBasicInfoChanges] = useState(false);

  // Initialize basic info from user_info
  useEffect(() => {
    if (userInfo) {
      setBasicInfo({
        first_name: userInfo.first_name || '',
        last_name: userInfo.last_name || '',
        linkedin_url: userInfo.linkedin_url || '',
        github_username: userInfo.github_username || '',
      });
      setHasBasicInfoChanges(false);
    }
  }, [userInfo]);

  // Default empty profile structure
  const emptyProfile: Partial<UserProfile> = {
    summary: '',
    function: undefined,
    secondary_functions: [],
    seniority: undefined,
    current_title: '',
    target_titles: [],
    years_experience: 0,
    years_in_function: 0,
    industries: [],
    skills: [],
    passions: [],
    goals: [],
    values: [],
    preferred_stages: [],
    preferred_sizes: [],
    preferred_industries: [],
    min_salary: undefined,
    remote_preference: undefined,
    locations: [],
  };

  // Local form state
  const [formState, setFormState] = useState<Partial<UserProfile>>(emptyProfile);
  const [hasChanges, setHasChanges] = useState(false);

  // Initialize form state from profile (or use empty defaults)
  useEffect(() => {
    if (profile) {
      setFormState(profile);
    } else {
      setFormState(emptyProfile);
    }
    setHasChanges(false);
  }, [profile]);

  // Update a single field
  const updateField = <K extends keyof UserProfile>(field: K, value: UserProfile[K]) => {
    setFormState((prev) => ({ ...prev, [field]: value }));
    setHasChanges(true);
  };

  // Update basic info field
  const updateBasicInfo = (field: keyof typeof basicInfo, value: string) => {
    setBasicInfo((prev) => ({ ...prev, [field]: value }));
    setHasBasicInfoChanges(true);
  };

  // Handle save - saves both profile and basic info
  const handleSave = async () => {
    let profileSuccess = true;
    let basicInfoSuccess = true;

    // Save profile changes (only if profile exists - otherwise user needs to Generate first)
    if (hasChanges && profile) {
      profileSuccess = await onSave(formState);
    }

    // Save basic info changes
    if (hasBasicInfoChanges) {
      basicInfoSuccess = await updateUserInfo({
        first_name: basicInfo.first_name || undefined,
        last_name: basicInfo.last_name || undefined,
        linkedin_url: basicInfo.linkedin_url || undefined,
        github_username: basicInfo.github_username || undefined,
      });
    }

    if (profileSuccess && basicInfoSuccess) {
      setHasChanges(false);
      setHasBasicInfoChanges(false);
    }
  };

  // Combined has changes check
  const hasAnyChanges = hasChanges || hasBasicInfoChanges;

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Spinner size="lg" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-center p-6">
        <p className="text-error mb-4">{error}</p>
        <Button onClick={onRefetch} variant="secondary">
          Try Again
        </Button>
      </div>
    );
  }

  // Save button component for reuse
  // Disabled until profile brief is generated (profile exists)
  const canSave = profile && hasAnyChanges;
  const SaveButton = () => (
    <div className="flex justify-end">
      <Button onClick={handleSave} disabled={!canSave || isSaving || isResumeSaving}>
        {isSaving || isResumeSaving ? 'Saving...' : !profile ? 'Generate Profile Brief First' : hasAnyChanges ? 'Save Changes' : 'No Changes'}
      </Button>
    </div>
  );

  return (
    <div className="space-y-4">
      {/* Resume Section */}
      <ResumeSection
        resumeInfo={resumeInfo}
        onUpload={uploadResume}
        onDownload={downloadResume}
        onDelete={deleteResume}
        isSaving={isResumeSaving}
      />

      {/* Basic Information */}
      <CollapsibleCard title="Basic Information">
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <Input
              label="First Name"
              value={basicInfo.first_name}
              onChange={(e) => updateBasicInfo('first_name', e.target.value)}
              placeholder="Your first name"
            />
            <Input
              label="Last Name"
              value={basicInfo.last_name}
              onChange={(e) => updateBasicInfo('last_name', e.target.value)}
              placeholder="Your last name"
            />
          </div>
          <Input
            label="LinkedIn URL"
            value={basicInfo.linkedin_url}
            onChange={(e) => updateBasicInfo('linkedin_url', e.target.value)}
            placeholder="linkedin.com/in/your-profile"
          />
          <Input
            label="GitHub Username"
            value={basicInfo.github_username}
            onChange={(e) => updateBasicInfo('github_username', e.target.value)}
            placeholder="your-github-username"
          />
        </div>
      </CollapsibleCard>

      {/* Generate Profile CTA - shown when no profile exists */}
      {!profile && (
        <div className="bg-accent/10 border border-accent/20 rounded-lg p-6 text-center space-y-4">
          <div>
            <h3 className="text-lg font-medium text-primary mb-2">Generate Your Profile with AI</h3>
            <p className="text-secondary text-sm">
              Based on your resume and basic information, AI will generate your complete profile including skills, experience, goals, and a professional summary.
            </p>
            <p className="text-muted text-xs mt-2">
              You can edit any field after generation.
            </p>
          </div>
          <Button
            onClick={() => onGenerateBrief(formState)}
            disabled={isGenerating || !resumeInfo}
            size="lg"
            className="min-w-[200px]"
          >
            {isGenerating ? (
              <span className="flex items-center gap-2">
                <Spinner size="sm" />
                Generating Profile...
              </span>
            ) : !resumeInfo ? (
              'Upload Resume First'
            ) : (
              'Generate Profile'
            )}
          </Button>
          {isGenerating && (
            <p className="text-muted text-xs mt-2">This may take 20-30 seconds...</p>
          )}
        </div>
      )}

      {/* Profile sections - only shown after profile is generated */}
      {profile && (
        <>
        {/* Role Identity */}
        <CollapsibleCard title="Role Identity">
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <SelectDropdown
              label="Primary Function"
              value={formState.function || ''}
              options={FUNCTION_OPTIONS}
              onChange={(v) => updateField('function', v as Function)}
              placeholder="Select function..."
            />
            <SelectDropdown
              label="Seniority"
              value={formState.seniority || ''}
              options={SENIORITY_OPTIONS}
              onChange={(v) => updateField('seniority', v as Seniority)}
              placeholder="Select seniority..."
            />
          </div>
          <Input
            label="Current Title"
            value={formState.current_title || ''}
            onChange={(e) => updateField('current_title', e.target.value)}
            placeholder="e.g., Senior Software Engineer"
          />
          <div className="grid grid-cols-2 gap-4">
            <Input
              label="Years of Experience"
              type="number"
              min={0}
              value={formState.years_experience?.toString() || ''}
              onChange={(e) => updateField('years_experience', parseInt(e.target.value) || 0)}
              placeholder="0"
            />
            <Input
              label="Years in Function"
              type="number"
              min={0}
              value={formState.years_in_function?.toString() || ''}
              onChange={(e) => updateField('years_in_function', parseInt(e.target.value) || 0)}
              placeholder="0"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Secondary Functions
            </label>
            <TagInput
              tags={formState.secondary_functions || []}
              onChange={(tags) => updateField('secondary_functions', tags as Function[])}
              placeholder="Add secondary functions..."
            />
          </div>
        </div>
      </CollapsibleCard>

      {/* Target Roles */}
      <CollapsibleCard title="Target Roles">
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Target Job Titles
            </label>
            <TagInput
              tags={formState.target_titles || []}
              onChange={(tags) => updateField('target_titles', tags)}
              placeholder="Add target titles..."
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Industries (Background)
            </label>
            <TagInput
              tags={formState.industries || []}
              onChange={(tags) => updateField('industries', tags)}
              placeholder="Add industries you have experience in..."
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Preferred Industries
            </label>
            <TagInput
              tags={formState.preferred_industries || []}
              onChange={(tags) => updateField('preferred_industries', tags)}
              placeholder="Add industries you want to work in..."
            />
          </div>
        </div>
      </CollapsibleCard>

      {/* Skills */}
      <CollapsibleCard title="Skills">
        <ListItemEditor<Skill>
          items={formState.skills || []}
          onUpdate={(skills) => updateField('skills', skills)}
          getItemTitle={(skill) => `${skill.name} (${skill.proficiency})`}
          addButtonLabel="Add Skill"
          emptyMessage="No skills added yet"
          renderItem={(skill, _index, onUpdate) => (
            <SkillForm skill={skill} onUpdate={onUpdate} />
          )}
          renderAddForm={(onAdd, onCancel) => (
            <SkillAddForm onAdd={onAdd} onCancel={onCancel} />
          )}
        />
      </CollapsibleCard>

      {/* Passions */}
      <CollapsibleCard title="Passions">
        <ListItemEditor<Passion>
          items={formState.passions || []}
          onUpdate={(passions) => updateField('passions', passions)}
          getItemTitle={(passion) => passion.topic}
          addButtonLabel="Add Passion"
          emptyMessage="No passions added yet"
          renderItem={(passion, _index, onUpdate) => (
            <PassionForm passion={passion} onUpdate={onUpdate} />
          )}
          renderAddForm={(onAdd, onCancel) => (
            <PassionAddForm onAdd={onAdd} onCancel={onCancel} />
          )}
        />
      </CollapsibleCard>

      {/* Goals */}
      <CollapsibleCard title="Goals">
        <ListItemEditor<Goal>
          items={formState.goals || []}
          onUpdate={(goals) => updateField('goals', goals)}
          getItemTitle={(goal) => goal.goal}
          addButtonLabel="Add Goal"
          emptyMessage="No goals added yet"
          renderItem={(goal, _index, onUpdate) => (
            <GoalForm goal={goal} onUpdate={onUpdate} />
          )}
          renderAddForm={(onAdd, onCancel) => (
            <GoalAddForm onAdd={onAdd} onCancel={onCancel} />
          )}
        />
      </CollapsibleCard>

      {/* Values */}
      <CollapsibleCard title="Values">
        <ListItemEditor<Value>
          items={formState.values || []}
          onUpdate={(values) => updateField('values', values)}
          getItemTitle={(value) => value.value}
          addButtonLabel="Add Value"
          emptyMessage="No values added yet"
          renderItem={(value, _index, onUpdate) => (
            <ValueForm value={value} onUpdate={onUpdate} />
          )}
          renderAddForm={(onAdd, onCancel) => (
            <ValueAddForm onAdd={onAdd} onCancel={onCancel} />
          )}
        />
      </CollapsibleCard>

      {/* Job Preferences */}
      <CollapsibleCard title="Job Preferences">
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <Input
              label="Minimum Salary"
              type="number"
              min={0}
              value={formState.min_salary?.toString() || ''}
              onChange={(e) => updateField('min_salary', parseInt(e.target.value) || undefined)}
              placeholder="e.g., 150000"
            />
            <SelectDropdown
              label="Remote Preference"
              value={formState.remote_preference || ''}
              options={REMOTE_OPTIONS}
              onChange={(v) => updateField('remote_preference', v)}
              placeholder="Select preference..."
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Preferred Locations
            </label>
            <TagInput
              tags={formState.locations || []}
              onChange={(tags) => updateField('locations', tags)}
              placeholder="Add locations..."
            />
          </div>
        </div>
      </CollapsibleCard>

      {/* Company Preferences */}
      <CollapsibleCard title="Company Preferences">
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Preferred Company Stages
            </label>
            <MultiSelectTags
              options={STAGE_OPTIONS}
              selected={formState.preferred_stages || []}
              onChange={(tags) => updateField('preferred_stages', tags)}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Preferred Company Sizes
            </label>
            <MultiSelectTags
              options={SIZE_OPTIONS}
              selected={formState.preferred_sizes || []}
              onChange={(tags) => updateField('preferred_sizes', tags)}
            />
          </div>
        </div>
      </CollapsibleCard>

      {/* Profile Brief - Generated from profile data above */}
      <CollapsibleCard title="Profile Brief">
        <div className="space-y-3">
          <Textarea
            value={formState.summary || ''}
            onChange={(e) => updateField('summary', e.target.value)}
            placeholder="Your profile brief..."
            autoResize
            className="min-h-[120px]"
          />
          <p className="text-xs text-muted">
            Edit directly or ask the Profile Coach to help refine it.
          </p>
        </div>
      </CollapsibleCard>

      {/* Bottom Save Button */}
      <SaveButton />
      </>
      )}
    </div>
  );
}

// =============================================================================
// Multi-Select Tags Component
// =============================================================================

interface MultiSelectTagsProps {
  options: string[];
  selected: string[];
  onChange: (selected: string[]) => void;
}

function MultiSelectTags({ options, selected, onChange }: MultiSelectTagsProps) {
  const toggleOption = (option: string) => {
    if (selected.includes(option)) {
      onChange(selected.filter((s) => s !== option));
    } else {
      onChange([...selected, option]);
    }
  };

  return (
    <div className="flex flex-wrap gap-2">
      {options.map((option) => (
        <button
          key={option}
          type="button"
          onClick={() => toggleOption(option)}
          className={`px-3 py-1.5 rounded-md text-sm transition-colors focus-visible:outline-none ${
            selected.includes(option)
              ? 'bg-accent text-white'
              : 'bg-elevated text-secondary hover:bg-surface'
          }`}
        >
          {option}
        </button>
      ))}
    </div>
  );
}

// =============================================================================
// Skill Form Components
// =============================================================================

interface SkillFormProps {
  skill: Skill;
  onUpdate: (updates: Partial<Skill>) => void;
}

function SkillForm({ skill, onUpdate }: SkillFormProps) {
  return (
    <div className="space-y-3">
      <Input
        label="Skill Name"
        value={skill.name}
        onChange={(e) => onUpdate({ name: e.target.value })}
        placeholder="e.g., Python"
      />
      <div className="grid grid-cols-2 gap-3">
        <SelectDropdown
          label="Proficiency"
          value={skill.proficiency}
          options={PROFICIENCY_OPTIONS}
          onChange={(v) => onUpdate({ proficiency: v })}
        />
        <Input
          label="Years"
          type="number"
          min={0}
          value={skill.years?.toString() || ''}
          onChange={(e) => onUpdate({ years: parseInt(e.target.value) || undefined })}
          placeholder="Optional"
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-primary mb-1.5">Description</label>
        <Textarea
          value={skill.description}
          onChange={(e) => onUpdate({ description: e.target.value })}
          placeholder="Describe your experience with this skill..."
          autoResize
        />
      </div>
    </div>
  );
}

interface SkillAddFormProps {
  onAdd: (skill: Skill) => void;
  onCancel: () => void;
}

function SkillAddForm({ onAdd, onCancel }: SkillAddFormProps) {
  const [skill, setSkill] = useState<Skill>({
    name: '',
    proficiency: 'intermediate',
    description: '',
  });

  const handleAdd = () => {
    if (skill.name.trim()) {
      onAdd(skill);
    }
  };

  return (
    <div className="space-y-3">
      <Input
        label="Skill Name"
        value={skill.name}
        onChange={(e) => setSkill({ ...skill, name: e.target.value })}
        placeholder="e.g., Python"
      />
      <div className="grid grid-cols-2 gap-3">
        <SelectDropdown
          label="Proficiency"
          value={skill.proficiency}
          options={PROFICIENCY_OPTIONS}
          onChange={(v) => setSkill({ ...skill, proficiency: v })}
        />
        <Input
          label="Years"
          type="number"
          min={0}
          value={skill.years?.toString() || ''}
          onChange={(e) => setSkill({ ...skill, years: parseInt(e.target.value) || undefined })}
          placeholder="Optional"
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-primary mb-1.5">Description</label>
        <Textarea
          value={skill.description}
          onChange={(e) => setSkill({ ...skill, description: e.target.value })}
          placeholder="Describe your experience with this skill..."
          autoResize
        />
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="button" size="sm" onClick={handleAdd} disabled={!skill.name.trim()}>
          Add Skill
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Passion Form Components
// =============================================================================

interface PassionFormProps {
  passion: Passion;
  onUpdate: (updates: Partial<Passion>) => void;
}

function PassionForm({ passion, onUpdate }: PassionFormProps) {
  return (
    <div className="space-y-3">
      <Input
        label="Topic"
        value={passion.topic}
        onChange={(e) => onUpdate({ topic: e.target.value })}
        placeholder="e.g., Machine Learning"
      />
      <div>
        <label className="block text-sm font-medium text-primary mb-1.5">Description</label>
        <Textarea
          value={passion.description}
          onChange={(e) => onUpdate({ description: e.target.value })}
          placeholder="What excites you about this topic?"
          autoResize
        />
      </div>
    </div>
  );
}

interface PassionAddFormProps {
  onAdd: (passion: Passion) => void;
  onCancel: () => void;
}

function PassionAddForm({ onAdd, onCancel }: PassionAddFormProps) {
  const [passion, setPassion] = useState<Passion>({ topic: '', description: '' });

  const handleAdd = () => {
    if (passion.topic.trim()) {
      onAdd(passion);
    }
  };

  return (
    <div className="space-y-3">
      <Input
        label="Topic"
        value={passion.topic}
        onChange={(e) => setPassion({ ...passion, topic: e.target.value })}
        placeholder="e.g., Machine Learning"
      />
      <div>
        <label className="block text-sm font-medium text-primary mb-1.5">Description</label>
        <Textarea
          value={passion.description}
          onChange={(e) => setPassion({ ...passion, description: e.target.value })}
          placeholder="What excites you about this topic?"
          autoResize
        />
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="button" size="sm" onClick={handleAdd} disabled={!passion.topic.trim()}>
          Add Passion
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Goal Form Components
// =============================================================================

interface GoalFormProps {
  goal: Goal;
  onUpdate: (updates: Partial<Goal>) => void;
}

function GoalForm({ goal, onUpdate }: GoalFormProps) {
  return (
    <div className="space-y-3">
      <Input
        label="Goal"
        value={goal.goal}
        onChange={(e) => onUpdate({ goal: e.target.value })}
        placeholder="e.g., Become a tech lead"
      />
      <SelectDropdown
        label="Timeframe"
        value={goal.timeframe || ''}
        options={TIMEFRAME_OPTIONS}
        onChange={(v) => onUpdate({ timeframe: v || undefined })}
      />
      <div>
        <label className="block text-sm font-medium text-primary mb-1.5">Description</label>
        <Textarea
          value={goal.description || ''}
          onChange={(e) => onUpdate({ description: e.target.value || undefined })}
          placeholder="Describe your goal in more detail..."
          autoResize
        />
      </div>
    </div>
  );
}

interface GoalAddFormProps {
  onAdd: (goal: Goal) => void;
  onCancel: () => void;
}

function GoalAddForm({ onAdd, onCancel }: GoalAddFormProps) {
  const [goal, setGoal] = useState<Goal>({ goal: '' });

  const handleAdd = () => {
    if (goal.goal.trim()) {
      onAdd(goal);
    }
  };

  return (
    <div className="space-y-3">
      <Input
        label="Goal"
        value={goal.goal}
        onChange={(e) => setGoal({ ...goal, goal: e.target.value })}
        placeholder="e.g., Become a tech lead"
      />
      <SelectDropdown
        label="Timeframe"
        value={goal.timeframe || ''}
        options={TIMEFRAME_OPTIONS}
        onChange={(v) => setGoal({ ...goal, timeframe: v || undefined })}
      />
      <div>
        <label className="block text-sm font-medium text-primary mb-1.5">Description</label>
        <Textarea
          value={goal.description || ''}
          onChange={(e) => setGoal({ ...goal, description: e.target.value || undefined })}
          placeholder="Describe your goal in more detail..."
          autoResize
        />
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="button" size="sm" onClick={handleAdd} disabled={!goal.goal.trim()}>
          Add Goal
        </Button>
      </div>
    </div>
  );
}

// =============================================================================
// Value Form Components
// =============================================================================

interface ValueFormProps {
  value: Value;
  onUpdate: (updates: Partial<Value>) => void;
}

function ValueForm({ value, onUpdate }: ValueFormProps) {
  return (
    <div className="space-y-3">
      <Input
        label="Value"
        value={value.value}
        onChange={(e) => onUpdate({ value: e.target.value })}
        placeholder="e.g., Work-life balance"
      />
      <div>
        <label className="block text-sm font-medium text-primary mb-1.5">Description</label>
        <Textarea
          value={value.description}
          onChange={(e) => onUpdate({ description: e.target.value })}
          placeholder="Why is this important to you?"
          autoResize
        />
      </div>
    </div>
  );
}

interface ValueAddFormProps {
  onAdd: (value: Value) => void;
  onCancel: () => void;
}

function ValueAddForm({ onAdd, onCancel }: ValueAddFormProps) {
  const [value, setValue] = useState<Value>({ value: '', description: '' });

  const handleAdd = () => {
    if (value.value.trim()) {
      onAdd(value);
    }
  };

  return (
    <div className="space-y-3">
      <Input
        label="Value"
        value={value.value}
        onChange={(e) => setValue({ ...value, value: e.target.value })}
        placeholder="e.g., Work-life balance"
      />
      <div>
        <label className="block text-sm font-medium text-primary mb-1.5">Description</label>
        <Textarea
          value={value.description}
          onChange={(e) => setValue({ ...value, description: e.target.value })}
          placeholder="Why is this important to you?"
          autoResize
        />
      </div>
      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="button" size="sm" onClick={handleAdd} disabled={!value.value.trim()}>
          Add Value
        </Button>
      </div>
    </div>
  );
}
