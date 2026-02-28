/**
 * ReviewProfileStep
 *
 * Second step in the onboarding flow. Uses progressive disclosure to reduce
 * cognitive load — fields are revealed in three sections as the user fills them in:
 *
 * 1. Essential (always visible, required): First Name, Last Name, LinkedIn, Target Role
 * 2. Professional (auto-advances 500ms after essential complete): Years, Seniority, Function, Background
 * 3. Personal (appears 800ms after professional): GitHub, Top Skills
 *
 * Optional sections show a "Skip for now" button. Skipping disables auto-advance
 * so the user stays in control. All filled fields are saved to the backend on Next,
 * regardless of which sections were skipped.
 */

import { useState, useEffect, useCallback, useRef, type Dispatch, type SetStateAction } from 'react';
import { Sparkles } from 'lucide-react';
import { useOnboardingContext } from '../context';
import {
  CompletionSummary,
  EssentialSection,
  PersonalSection,
  ProfessionalSection,
  SectionContainer,
} from './ReviewProfileStepSections';

/** Get initial form values from user context. */
function getProfileFormValues(
  userContext: {
    first_name?: string;
    last_name?: string;
    linkedin_url?: string;
    github_username?: string;
    profile?: {
      background?: string;
      summary?: string;
      top_skills?: string[];
      skills?: string[];
      experience_years?: number;
      seniority?: string;
      function?: string;
      target_roles?: string[];
    };
  } | null,
): {
  first_name: string;
  last_name: string;
  linkedin_url: string;
  target_role: string;
  github_username: string;
  background: string;
  top_skills: string[];
  experience_years: number | '';
  seniority: string;
  function: string;
} {
  return {
    first_name: String(userContext?.first_name ?? ''),
    last_name: String(userContext?.last_name ?? ''),
    linkedin_url: String(userContext?.linkedin_url ?? ''),
    target_role: String(userContext?.profile?.target_roles?.[0] ?? ''),
    github_username: String(userContext?.github_username ?? ''),
    background: String(
      userContext?.profile?.background ?? userContext?.profile?.summary ?? '',
    ),
    top_skills: Array.isArray(userContext?.profile?.top_skills)
      ? userContext.profile.top_skills
      : Array.isArray(userContext?.profile?.skills)
        ? userContext.profile.skills
        : [],
    experience_years:
      userContext?.profile?.experience_years != null
        ? Number(userContext.profile.experience_years)
        : '',
    seniority: String(userContext?.profile?.seniority ?? ''),
    function: String(userContext?.profile?.function ?? ''),
  };
}

interface SectionsState {
  essential: { visible: boolean; completed: boolean };
  professional: { visible: boolean; completed: boolean; skipped: boolean };
  personal: { visible: boolean; completed: boolean; skipped: boolean };
}

/**
 * Handles timed progressive reveal of sections.
 * Auto-advance is disabled once the user manually skips a section,
 * giving them full control of the flow from that point on.
 */
function useAutoAdvance(
  essentialComplete: boolean,
  sectionsState: SectionsState,
  setSectionsState: Dispatch<SetStateAction<SectionsState>>,
) {
  const [autoAdvanceEnabled, setAutoAdvanceEnabled] = useState(true);

  // essential → professional: 500ms after all required fields are filled
  useEffect(() => {
    if (!autoAdvanceEnabled) return;
    if (!essentialComplete) return;
    if (sectionsState.professional.visible || sectionsState.professional.skipped) return;

    const timer = setTimeout(() => {
      setSectionsState((prev) => ({
        ...prev,
        essential: { ...prev.essential, completed: true },
        professional: { ...prev.professional, visible: true },
      }));
    }, 500);

    return () => clearTimeout(timer);
  }, [essentialComplete, autoAdvanceEnabled, sectionsState.professional.visible, sectionsState.professional.skipped, setSectionsState]);

  // professional → personal: 800ms after professional becomes visible
  useEffect(() => {
    if (!autoAdvanceEnabled) return;
    if (!sectionsState.professional.visible) return;
    if (sectionsState.personal.visible || sectionsState.personal.skipped) return;

    const timer = setTimeout(() => {
      setSectionsState((prev) => ({
        ...prev,
        personal: { ...prev.personal, visible: true },
      }));
    }, 800);

    return () => clearTimeout(timer);
  }, [sectionsState.professional.visible, sectionsState.personal.visible, sectionsState.personal.skipped, autoAdvanceEnabled, setSectionsState]);

  return { disableAutoAdvance: () => setAutoAdvanceEnabled(false) };
}

export function ReviewProfileStep() {
  const { userContext, updateData, saveProfile, setStepOverride, clearError } =
    useOnboardingContext();

  const initialValues = getProfileFormValues(userContext);

  // ─── Form state ─────────────────────────────────────────────────────────────
  const [firstName, setFirstName] = useState(initialValues.first_name);
  const [lastName, setLastName] = useState(initialValues.last_name);
  const [linkedinUrl, setLinkedinUrl] = useState(initialValues.linkedin_url);
  const [targetRole, setTargetRole] = useState(initialValues.target_role);
  const [githubUsername, setGithubUsername] = useState(initialValues.github_username);
  const [background, setBackground] = useState(initialValues.background);
  const [topSkills, setTopSkills] = useState<string[]>(initialValues.top_skills);
  const [experienceYears, setExperienceYears] = useState<number | ''>(
    initialValues.experience_years,
  );
  const [seniority, setSeniority] = useState(initialValues.seniority);
  const [jobFunction, setJobFunction] = useState(initialValues.function);
  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});

  // ─── Section state ───────────────────────────────────────────────────────────
  const [sectionsState, setSectionsState] = useState<SectionsState>({
    essential: { visible: true, completed: false },
    professional: { visible: false, completed: false, skipped: false },
    personal: { visible: false, completed: false, skipped: false },
  });

  // Sync form when userContext loads or updates
  useEffect(() => {
    const values = getProfileFormValues(userContext);
    setFirstName(values.first_name);
    setLastName(values.last_name);
    setLinkedinUrl(values.linkedin_url);
    setTargetRole(values.target_role);
    setGithubUsername(values.github_username);
    setBackground(values.background);
    setTopSkills(values.top_skills);
    setExperienceYears(values.experience_years);
    setSeniority(values.seniority);
    setJobFunction(values.function);
  }, [userContext]);

  // ─── Section navigation ──────────────────────────────────────────────────────

  const essentialComplete =
    firstName.trim() !== '' &&
    lastName.trim() !== '' &&
    linkedinUrl.trim() !== '' &&
    targetRole.trim() !== '';

  const { disableAutoAdvance } = useAutoAdvance(essentialComplete, sectionsState, setSectionsState);

  const skipSection = useCallback(
    (sectionName: 'professional' | 'personal') => {
      // User is taking manual control — stop auto-advance
      disableAutoAdvance();
      setSectionsState((prev) => {
        const updated = {
          ...prev,
          [sectionName]: { ...prev[sectionName], skipped: true, visible: false },
        };
        // Immediately reveal personal when professional is skipped
        if (sectionName === 'professional' && !updated.personal.visible && !updated.personal.skipped) {
          updated.personal = { ...updated.personal, visible: true };
        }
        return updated;
      });
    },
    [disableAutoAdvance],
  );

  // ─── Accessibility: focus section heading when it slides in ──────────────────

  const professionalRef = useRef<HTMLDivElement>(null);
  const personalRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!sectionsState.professional.visible) return;
    const timer = setTimeout(() => professionalRef.current?.focus(), 550);
    return () => clearTimeout(timer);
  }, [sectionsState.professional.visible]);

  useEffect(() => {
    if (!sectionsState.personal.visible) return;
    const timer = setTimeout(() => personalRef.current?.focus(), 900);
    return () => clearTimeout(timer);
  }, [sectionsState.personal.visible]);

  // ─── Completion tracking (derived from field values) ─────────────────────────

  const professionalHasData =
    background.trim() !== '' ||
    experienceYears !== '' ||
    seniority !== '' ||
    jobFunction.trim() !== '';

  const personalHasData = githubUsername.trim() !== '' || topSkills.length > 0;

  const sectionsCompleted = {
    essential: { completed: essentialComplete },
    professional: {
      completed: professionalHasData,
      skipped: sectionsState.professional.skipped,
    },
    personal: {
      completed: personalHasData,
      skipped: sectionsState.personal.skipped,
    },
  };

  // Show summary once the professional section has appeared or been skipped
  const showSummary =
    sectionsState.professional.visible || sectionsState.professional.skipped;

  // ─── Validation & submission ─────────────────────────────────────────────────

  const canProceed = essentialComplete;

  const validate = useCallback((): string | null => {
    const errors: Record<string, string> = {};
    if (!firstName.trim()) errors.first_name = 'First name is required';
    if (!lastName.trim()) errors.last_name = 'Last name is required';
    if (!linkedinUrl.trim()) errors.linkedin_url = 'LinkedIn URL is required';
    if (!targetRole.trim()) errors.target_role = 'Target role is required';
    setValidationErrors(errors);
    return Object.keys(errors).length > 0 ? Object.values(errors)[0]! : null;
  }, [firstName, lastName, linkedinUrl, targetRole]);

  const handleNext = useCallback(async (): Promise<boolean> => {
    clearError();
    const err = validate();
    if (err) return false;

    const updates = {
      first_name: firstName.trim() || undefined,
      last_name: lastName.trim() || undefined,
      linkedin_url: linkedinUrl.trim() || undefined,
      target_roles: targetRole.trim() ? [targetRole.trim()] : undefined,
      github_username: githubUsername.trim() || undefined,
      background: background.trim() || undefined,
      top_skills: topSkills,
      experience_years: experienceYears !== '' ? experienceYears : undefined,
      seniority: seniority.trim() || undefined,
      function: jobFunction.trim() || undefined,
    };

    updateData({ profileReviewed: true });

    // Save only — navigation is owned by OnboardingModal.handleNext
    return await saveProfile(updates);
  }, [
    firstName,
    lastName,
    linkedinUrl,
    targetRole,
    githubUsername,
    background,
    topSkills,
    experienceYears,
    seniority,
    jobFunction,
    validate,
    updateData,
    saveProfile,
    clearError,
  ]);

  useEffect(() => {
    setStepOverride({ canProceed, onNext: handleNext });
    return () => setStepOverride(null);
  }, [canProceed, handleNext, setStepOverride]);

  // ─── Render ──────────────────────────────────────────────────────────────────

  return (
    <div data-step="review_profile" className="space-y-4" aria-live="polite">
      {/* AI fill tip */}
      <div className="flex gap-3 rounded-lg border border-primary/20 bg-primary/5 p-4">
        <Sparkles className="w-4 h-4 text-primary mt-0.5 shrink-0" />
        <div className="space-y-0.5">
          <p className="text-sm font-medium text-foreground">Let AI fill your profile for you</p>
          <p className="text-xs text-muted-foreground">
            Connect your AI assistant (last step) and say{' '}
            <span className="font-medium text-foreground">"Fill my profile from my resume"</span>
            {' '}— it'll populate everything automatically.
          </p>
        </div>
      </div>

      {/* Section 1: Essential — always visible */}
      <SectionContainer visible={sectionsState.essential.visible}>
        <EssentialSection
          firstName={firstName}
          setFirstName={setFirstName}
          lastName={lastName}
          setLastName={setLastName}
          linkedinUrl={linkedinUrl}
          setLinkedinUrl={setLinkedinUrl}
          targetRole={targetRole}
          setTargetRole={setTargetRole}
          validationErrors={validationErrors}
        />
      </SectionContainer>

      {/* Section 2: Professional — appears after essential is complete */}
      <SectionContainer visible={sectionsState.professional.visible}>
        <div ref={professionalRef} tabIndex={-1} className="outline-none">
          <ProfessionalSection
            background={background}
            setBackground={setBackground}
            experienceYears={experienceYears}
            setExperienceYears={setExperienceYears}
            seniority={seniority}
            setSeniority={setSeniority}
            jobFunction={jobFunction}
            setJobFunction={setJobFunction}
            onSkip={() => skipSection('professional')}
          />
        </div>
      </SectionContainer>

      {/* Section 3: Personal — appears after professional */}
      <SectionContainer visible={sectionsState.personal.visible}>
        <div ref={personalRef} tabIndex={-1} className="outline-none">
          <PersonalSection
            githubUsername={githubUsername}
            setGithubUsername={setGithubUsername}
            topSkills={topSkills}
            setTopSkills={setTopSkills}
            onSkip={() => skipSection('personal')}
          />
        </div>
      </SectionContainer>

      {/* Completion summary — visible once optional sections have appeared */}
      <SectionContainer visible={showSummary}>
        <CompletionSummary sections={sectionsCompleted} />
      </SectionContainer>
    </div>
  );
}
