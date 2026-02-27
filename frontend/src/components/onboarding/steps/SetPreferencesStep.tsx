/**
 * SetPreferencesStep
 *
 * Third step in the onboarding flow. Collects job search preferences:
 * target roles, locations, min salary, remote preference, company stages,
 * company sizes, and industries. All fields optional.
 *
 * - Pre-fills from data.preferences and userContext if available
 * - Auto-saves to backend before advancing to MCP step
 */

import { useState, useEffect, useCallback } from 'react';
import { Target, Building2 } from 'lucide-react';
import { Input } from '@/components/ui';
import {
  TagInputField,
  ButtonGroupSelector,
} from '@/components/onboarding/form';
import { useOnboardingContext } from '../context';
import type { OnboardingPreferences } from '../types';
import type { UserContext } from '@/hooks/useProfile';

// Constants - match ProfilePage PreferencesTab
const REMOTE_PREFERENCES = ['remote', 'hybrid', 'onsite', 'flexible'];
const COMPANY_STAGES = ['pre-seed', 'seed', 'series_a', 'series_b', 'series_c', 'growth', 'public'];
const COMPANY_SIZES = ['1-10', '11-50', '51-200', '201-1000', '1000+'];
const STAGE_LABELS: Record<string, string> = {
  'pre-seed': 'Pre-Seed',
  'seed': 'Seed',
  'series_a': 'Series A',
  'series_b': 'Series B',
  'series_c': 'Series C',
  'growth': 'Growth',
  'public': 'Public',
};

/** Get initial preferences from data.preferences and userContext. */
function getPreferencesValues(
  preferences: OnboardingPreferences | undefined,
  userContext: UserContext | null
): {
  targetRoles: string[];
  locations: string[];
  minSalary: number | '';
  remotePreference: string;
  companyStages: string[];
  companySizes: string[];
  industries: string[];
} {
  const profile = userContext?.profile;
  const targetRoles = preferences?.targetRoles?.length
    ? preferences.targetRoles
    : userContext?.profile?.target_roles ?? [];
  const locations = preferences?.locations?.length
    ? preferences.locations
    : profile?.locations ?? profile?.location_preferences ?? [];
  const minSalary = preferences?.minSalary ?? profile?.min_salary ?? profile?.salary_min ?? '';
  const remotePreference = preferences?.remotePreference ?? profile?.remote_preference ?? '';
  const companyStages = preferences?.companyStages ?? profile?.company_stages ?? profile?.preferred_stages ?? [];
  const companySizes = preferences?.companySizes ?? profile?.company_sizes ?? profile?.target_company_sizes ?? profile?.preferred_sizes ?? [];
  const industries = preferences?.industries ?? profile?.industries ?? profile?.target_industries ?? [];

  return {
    targetRoles: Array.isArray(targetRoles) ? targetRoles : [],
    locations: Array.isArray(locations) ? locations : [],
    minSalary: minSalary === '' ? '' : Number(minSalary),
    remotePreference: String(remotePreference),
    companyStages: Array.isArray(companyStages) ? companyStages : [],
    companySizes: Array.isArray(companySizes) ? companySizes : [],
    industries: Array.isArray(industries) ? industries : [],
  };
}

function FieldLabel({
  label,
  hint,
}: {
  label: string;
  hint?: string;
}) {
  return (
    <label className="text-xs text-muted-foreground mb-1.5 block flex items-center gap-1">
      {label}
      {hint && <span className="text-muted-foreground"> {hint}</span>}
    </label>
  );
}

export function SetPreferencesStep() {
  const {
    data,
    userContext,
    updateData,
    savePreferences,
    goNext,
    setStepOverride,
    clearError,
  } = useOnboardingContext();

  const initialValues = getPreferencesValues(data.preferences, userContext);

  const [targetRoles, setTargetRoles] = useState<string[]>(initialValues.targetRoles);
  const [locations, setLocations] = useState<string[]>(initialValues.locations);
  const [minSalary, setMinSalary] = useState<number | ''>(initialValues.minSalary);
  const [remotePreference, setRemotePreference] = useState<string>(initialValues.remotePreference);
  const [companyStages, setCompanyStages] = useState<string[]>(initialValues.companyStages);
  const [companySizes, setCompanySizes] = useState<string[]>(initialValues.companySizes);
  const [industries, setIndustries] = useState<string[]>(initialValues.industries);

  const buildPreferences = useCallback((): OnboardingPreferences => ({
    targetRoles: targetRoles.length > 0 ? targetRoles : undefined,
    locations: locations.length > 0 ? locations : undefined,
    minSalary: minSalary !== '' ? minSalary : undefined,
    remotePreference: remotePreference || undefined,
    companyStages: companyStages.length > 0 ? companyStages : undefined,
    companySizes: companySizes.length > 0 ? companySizes : undefined,
    industries: industries.length > 0 ? industries : undefined,
  }), [targetRoles, locations, minSalary, remotePreference, companyStages, companySizes, industries]);

  const handleNext = useCallback(async () => {
    clearError();
    const prefs = buildPreferences();
    updateData({ preferences: prefs });
    const success = await savePreferences(prefs);
    if (success) {
      goNext();
    }
  }, [buildPreferences, updateData, savePreferences, goNext, clearError]);

  // All optional - can always proceed
  const canProceed = true;

  useEffect(() => {
    setStepOverride({
      canProceed,
      onNext: handleNext,
    });
    return () => setStepOverride(null);
  }, [canProceed, handleNext, setStepOverride]);

  const inputClass = 'bg-secondary border-border';

  return (
    <div data-step="set_preferences" className="space-y-6">
      <p className="text-sm text-muted-foreground">
        Optional: Tell us your job preferences so we can surface better matches. You can skip or fill later.
      </p>

      {/* Job Targets */}
      <div className="glass-card p-6 space-y-5">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <Target className="w-3.5 h-3.5" /> Job Targets
        </h3>

        {/* Target Roles */}
        <div className="space-y-2">
          <FieldLabel
            label="Target Roles"
            hint="(job titles you're looking for)"
          />
          <TagInputField
            value={targetRoles}
            onChange={setTargetRoles}
            placeholder="Add a role..."
          />
        </div>

        {/* Minimum Salary */}
        <div className="grid grid-cols-2 gap-4">
          <div>
            <FieldLabel label="Minimum Salary" hint="(annual USD)" />
            <Input
              type="number"
              value={minSalary}
              onChange={(e) => {
                setMinSalary(e.target.value ? parseInt(e.target.value, 10) : '');
              }}
              placeholder="e.g., 150000"
              className={inputClass}
            />
          </div>
        </div>

        {/* Remote Preference */}
        <ButtonGroupSelector
          mode="single"
          options={REMOTE_PREFERENCES}
          value={remotePreference}
          onChange={setRemotePreference}
          label="Remote Preference"
        />

        {/* Preferred Locations */}
        <div className="space-y-2">
          <FieldLabel
            label="Preferred Locations"
            hint='(or "Remote" if fully flexible)'
          />
          <TagInputField
            value={locations}
            onChange={setLocations}
            placeholder="Add a location..."
          />
        </div>
      </div>

      {/* Company Preferences */}
      <div className="glass-card p-6 space-y-5">
        <h3 className="text-xs font-semibold tracking-widest text-muted-foreground uppercase flex items-center gap-2">
          <Building2 className="w-3.5 h-3.5" /> Company Preferences
        </h3>

        <ButtonGroupSelector
          mode="multi"
          options={COMPANY_STAGES}
          value={companyStages}
          onChange={setCompanyStages}
          label="Preferred Company Stage"
          getLabel={(v) => STAGE_LABELS[v] ?? v}
        />

        <ButtonGroupSelector
          mode="multi"
          options={COMPANY_SIZES}
          value={companySizes}
          onChange={setCompanySizes}
          label="Preferred Company Size"
        />

        <TagInputField
          value={industries}
          onChange={setIndustries}
          label="Preferred Industries"
          placeholder="Add an industry..."
        />
      </div>
    </div>
  );
}
