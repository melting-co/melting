/**
 * ReviewProfileStepSections
 *
 * Progressive disclosure sections for the Review Profile step.
 * Splits the 10-field form into three logical groups to reduce cognitive load:
 *
 * - SectionContainer: animated wrapper (slide-in / collapse)
 * - CompletedField: wraps an input, shows a green ✓ badge when the field has a value
 * - EssentialSection: required fields — First Name, Last Name, LinkedIn, Target Role
 * - ProfessionalSection: optional — Years, Seniority, Function, Background (skippable)
 * - PersonalSection: optional — GitHub, Top Skills (skippable)
 * - CompletionSummary: badge row showing section completion status
 */

import { cn } from '@/lib/utils';
import { Briefcase, Check, Sparkles, User } from 'lucide-react';
import { AutoResizeTextarea, TagInputField } from '@/components/onboarding/form';
import { Badge, Button, Input } from '@/components/ui';

const SENIORITY_LEVELS = [
  'junior',
  'mid',
  'senior',
  'staff',
  'principal',
  'director',
  'vp',
  'c-level',
];

function FieldLabel({ label, required }: { label: string; required?: boolean }) {
  return (
    <label className="text-xs text-muted-foreground mb-1.5 block">
      {label}
      {required && <span className="text-error ml-0.5">*</span>}
    </label>
  );
}

/** Wraps a field input — shows a green checkmark inside the right edge when the field has a value. */
function CompletedField({ value, children }: { value: string; children: React.ReactNode }) {
  const hasValue = value.trim() !== '';
  return (
    <div className="relative">
      {children}
      {hasValue && (
        <div className="absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none animate-scale-in">
          <div className="w-4 h-4 bg-success rounded-full flex items-center justify-center">
            <Check className="w-2.5 h-2.5 text-white" />
          </div>
        </div>
      )}
    </div>
  );
}

/** Animated wrapper — slides in when visible, collapses when hidden. */
export function SectionContainer({
  visible,
  children,
}: {
  visible: boolean;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        'transition-all duration-500 ease-out',
        visible
          ? 'opacity-100 translate-y-0 max-h-[1000px]'
          : 'opacity-0 translate-y-4 max-h-0 overflow-hidden pointer-events-none',
      )}
    >
      {children}
    </div>
  );
}

// ─── Skip Button ─────────────────────────────────────────────────────────────

/** Enhanced skip affordance — less guilt, more encouragement. */
function SkipButton({ onSkip, sectionLabel }: { onSkip: () => void; sectionLabel: string }) {
  return (
    <div className="flex items-center gap-2 text-sm text-muted-foreground">
      <span>Not ready to share this?</span>
      <Button
        variant="ghost"
        size="sm"
        onClick={onSkip}
        aria-label={`Skip ${sectionLabel}`}
        className="text-primary hover:text-primary/80 p-0 h-auto font-medium"
      >
        Skip for now
      </Button>
    </div>
  );
}

// ─── Completion Summary ───────────────────────────────────────────────────────

export interface SectionsCompleted {
  essential: { completed: boolean };
  professional: { completed: boolean; skipped: boolean };
  personal: { completed: boolean; skipped: boolean };
}

/** Badge row showing which sections are filled, skipped, or pending. */
export function CompletionSummary({ sections }: { sections: SectionsCompleted }) {
  const showProfessional = !sections.professional.skipped;
  const showPersonal = !sections.personal.skipped;

  return (
    <div className="bg-secondary/30 rounded-lg p-4 space-y-2">
      <p className="text-xs font-semibold text-muted-foreground uppercase tracking-widest">
        Profile completeness
      </p>
      <div className="flex flex-wrap gap-2">
        <Badge variant={sections.essential.completed ? 'default' : 'secondary'}>
          Basics {sections.essential.completed ? '✓' : '○'}
        </Badge>
        {showProfessional && (
          <Badge variant={sections.professional.completed ? 'default' : 'outline'}>
            Experience {sections.professional.completed ? '✓' : '○'}
          </Badge>
        )}
        {showPersonal && (
          <Badge variant={sections.personal.completed ? 'default' : 'outline'}>
            Personal {sections.personal.completed ? '✓' : '○'}
          </Badge>
        )}
      </div>
    </div>
  );
}

// ─── Essential Section ────────────────────────────────────────────────────────

export interface EssentialSectionProps {
  firstName: string;
  setFirstName: (v: string) => void;
  lastName: string;
  setLastName: (v: string) => void;
  linkedinUrl: string;
  setLinkedinUrl: (v: string) => void;
  targetRole: string;
  setTargetRole: (v: string) => void;
  validationErrors: Record<string, string>;
}

/** Required fields: First Name, Last Name, LinkedIn URL, Target Role. Always visible. */
export function EssentialSection({
  firstName,
  setFirstName,
  lastName,
  setLastName,
  linkedinUrl,
  setLinkedinUrl,
  targetRole,
  setTargetRole,
  validationErrors,
}: EssentialSectionProps) {
  const inputClass = 'bg-secondary border-border';
  const inputErrorClass = 'border-error focus:border-error';

  return (
    <div className="glass-card p-6 space-y-5">
      <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
        <User className="w-3.5 h-3.5" /> Let's start with the basics
      </h3>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <FieldLabel label="First Name" required />
          <CompletedField value={firstName}>
            <Input
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              placeholder="First name"
              className={`${inputClass} ${validationErrors.first_name ? inputErrorClass : ''}`}
              aria-invalid={!!validationErrors.first_name}
              aria-describedby={validationErrors.first_name ? 'err-first_name' : undefined}
            />
          </CompletedField>
          {validationErrors.first_name && (
            <p id="err-first_name" className="text-xs text-error mt-1">
              {validationErrors.first_name}
            </p>
          )}
        </div>
        <div>
          <FieldLabel label="Last Name" required />
          <CompletedField value={lastName}>
            <Input
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              placeholder="Last name"
              className={`${inputClass} ${validationErrors.last_name ? inputErrorClass : ''}`}
              aria-invalid={!!validationErrors.last_name}
              aria-describedby={validationErrors.last_name ? 'err-last_name' : undefined}
            />
          </CompletedField>
          {validationErrors.last_name && (
            <p id="err-last_name" className="text-xs text-error mt-1">
              {validationErrors.last_name}
            </p>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <FieldLabel label="LinkedIn Profile" required />
          <CompletedField value={linkedinUrl}>
            <Input
              value={linkedinUrl}
              onChange={(e) => setLinkedinUrl(e.target.value)}
              placeholder="https://linkedin.com/in/yourname"
              className={`${inputClass} ${validationErrors.linkedin_url ? inputErrorClass : ''}`}
              aria-invalid={!!validationErrors.linkedin_url}
              aria-describedby={validationErrors.linkedin_url ? 'err-linkedin_url' : undefined}
            />
          </CompletedField>
          {validationErrors.linkedin_url && (
            <p id="err-linkedin_url" className="text-xs text-error mt-1">
              {validationErrors.linkedin_url}
            </p>
          )}
        </div>
        <div>
          <FieldLabel label="Target Role" required />
          <CompletedField value={targetRole}>
            <Input
              value={targetRole}
              onChange={(e) => setTargetRole(e.target.value)}
              placeholder="e.g. Software Engineer"
              className={`${inputClass} ${validationErrors.target_role ? inputErrorClass : ''}`}
              aria-invalid={!!validationErrors.target_role}
              aria-describedby={validationErrors.target_role ? 'err-target_role' : undefined}
            />
          </CompletedField>
          {validationErrors.target_role && (
            <p id="err-target_role" className="text-xs text-error mt-1">
              {validationErrors.target_role}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

// ─── Professional Section ─────────────────────────────────────────────────────

export interface ProfessionalSectionProps {
  background: string;
  setBackground: (v: string) => void;
  experienceYears: number | '';
  setExperienceYears: (v: number | '') => void;
  seniority: string;
  setSeniority: (v: string) => void;
  jobFunction: string;
  setJobFunction: (v: string) => void;
  onSkip: () => void;
}

/** Optional experience fields: Background, Years, Seniority, Function. */
export function ProfessionalSection({
  background,
  setBackground,
  experienceYears,
  setExperienceYears,
  seniority,
  setSeniority,
  jobFunction,
  setJobFunction,
  onSkip,
}: ProfessionalSectionProps) {
  const inputClass = 'bg-secondary border-border';

  return (
    <div className="glass-card p-6 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <Briefcase className="w-3.5 h-3.5" /> Tell us about your experience
        </h3>
        <SkipButton onSkip={onSkip} sectionLabel="experience details" />
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div>
          <FieldLabel label="Years of Experience" />
          <Input
            type="number"
            min={0}
            value={experienceYears}
            onChange={(e) => {
              const val = e.target.value ? parseInt(e.target.value, 10) : '';
              setExperienceYears(val === '' ? '' : Math.max(0, val));
            }}
            placeholder="0"
            className={inputClass}
          />
        </div>
        <div>
          <FieldLabel label="Seniority Level" />
          <select
            value={seniority}
            onChange={(e) => setSeniority(e.target.value)}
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
          <FieldLabel label="Function" />
          <Input
            value={jobFunction}
            onChange={(e) => setJobFunction(e.target.value)}
            placeholder="e.g., Engineering, Product"
            className={inputClass}
          />
        </div>
      </div>

      <div>
        <FieldLabel label="Background" />
        <AutoResizeTextarea
          value={background}
          onChange={(e) => setBackground(e.target.value)}
          placeholder="Describe your career journey and what drives you..."
          minHeight={120}
        />
        <p className="text-xs text-muted-foreground mt-1">
          Don't worry about perfection – just share what excites you about your work
        </p>
      </div>
    </div>
  );
}

// ─── Personal Section ─────────────────────────────────────────────────────────

export interface PersonalSectionProps {
  githubUsername: string;
  setGithubUsername: (v: string) => void;
  topSkills: string[];
  setTopSkills: (v: string[]) => void;
  onSkip: () => void;
}

/** Optional personal fields: GitHub Username, Top Skills. */
export function PersonalSection({
  githubUsername,
  setGithubUsername,
  topSkills,
  setTopSkills,
  onSkip,
}: PersonalSectionProps) {
  const inputClass = 'bg-secondary border-border';

  return (
    <div className="glass-card p-6 space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <Sparkles className="w-3.5 h-3.5" /> Add your personal touch
        </h3>
        <SkipButton onSkip={onSkip} sectionLabel="personal details" />
      </div>

      <div>
        <FieldLabel label="GitHub Username" />
        <Input
          value={githubUsername}
          onChange={(e) => setGithubUsername(e.target.value)}
          placeholder="username"
          className={inputClass}
        />
        <p className="text-xs text-muted-foreground mt-1">
          We love seeing your code, but no pressure!
        </p>
      </div>

      <TagInputField
        value={topSkills}
        onChange={setTopSkills}
        label="Top Skills"
        hint="Think about what you'd want to be known for"
        placeholder="Add a skill..."
      />
    </div>
  );
}
