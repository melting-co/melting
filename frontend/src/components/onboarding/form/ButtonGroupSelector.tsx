/**
 * ButtonGroupSelector
 *
 * Reusable single or multi-select button group. Extracted from ProfilePage
 * pattern (Remote Preference, Company Stage, Company Size, Tone).
 *
 * @example
 * // Single select (e.g. Remote Preference, Tone)
 * <ButtonGroupSelector
 *   mode="single"
 *   options={['remote', 'hybrid', 'onsite']}
 *   value={remotePreference}
 *   onChange={setRemotePreference}
 *   label="Remote Preference"
 * />
 *
 * @example
 * // Multi select (e.g. Company Stages)
 * <ButtonGroupSelector
 *   mode="multi"
 *   options={COMPANY_STAGES}
 *   value={companyStages}
 *   onChange={setCompanyStages}
 *   label="Preferred Company Stage"
 *   getLabel={(v) => STAGE_LABELS[v] ?? v}
 * />
 */

import { cn } from '@/lib/utils';

export interface ButtonGroupOption {
  value: string;
  label?: string;
}

export interface ButtonGroupSelectorSingleProps {
  mode: 'single';
  options: ButtonGroupOption[] | string[];
  value: string;
  onChange: (value: string) => void;
  label?: string;
  hint?: string;
  className?: string;
  disabled?: boolean;
  /** Custom label lookup (e.g. STAGE_LABELS) */
  getLabel?: (value: string) => string;
}

export interface ButtonGroupSelectorMultiProps {
  mode: 'multi';
  options: ButtonGroupOption[] | string[];
  value: string[];
  onChange: (value: string[]) => void;
  label?: string;
  hint?: string;
  className?: string;
  disabled?: boolean;
  getLabel?: (value: string) => string;
}

export type ButtonGroupSelectorProps =
  | ButtonGroupSelectorSingleProps
  | ButtonGroupSelectorMultiProps;

const SELECTED_CLASS =
  'bg-primary/15 text-primary border border-primary/30';
const UNSELECTED_CLASS =
  'bg-secondary text-muted-foreground border border-transparent hover:text-foreground';

function normalizeOptions(
  options: ButtonGroupOption[] | string[]
): ButtonGroupOption[] {
  return options.map((opt) =>
    typeof opt === 'string' ? { value: opt, label: opt } : opt
  );
}

function getDisplayLabel(
  opt: ButtonGroupOption,
  getLabel?: (value: string) => string
): string {
  if (getLabel) return getLabel(opt.value);
  return opt.label ?? opt.value.charAt(0).toUpperCase() + opt.value.slice(1).replace(/-/g, ' ');
}

export function ButtonGroupSelector(props: ButtonGroupSelectorProps) {
  const {
    options,
    label,
    hint,
    className,
    disabled = false,
    getLabel,
  } = props;

  const normalizedOptions = normalizeOptions(options);

  const isSingle = props.mode === 'single';
  const selectedValues = isSingle
    ? (props.value ? [props.value] : [])
    : props.value;

  const handleClick = (optValue: string) => {
    if (disabled) return;

    if (isSingle) {
      (props as ButtonGroupSelectorSingleProps).onChange(optValue);
    } else {
      const current = (props as ButtonGroupSelectorMultiProps).value;
      const next = current.includes(optValue)
        ? current.filter((v) => v !== optValue)
        : [...current, optValue];
      (props as ButtonGroupSelectorMultiProps).onChange(next);
    }
  };

  return (
    <div className={cn('space-y-2', className)}>
      {(label || hint) && (
        <label className="text-xs text-muted-foreground mb-2 block">
          {label}
          {hint && <span className="text-muted-foreground"> {hint}</span>}
        </label>
      )}
      <div className="flex flex-wrap gap-2">
        {normalizedOptions.map((opt) => {
          const isSelected = selectedValues.includes(opt.value);
          return (
            <button
              key={opt.value}
              type="button"
              onClick={() => handleClick(opt.value)}
              disabled={disabled}
              className={cn(
                'px-3 py-1.5 rounded-full text-xs font-medium transition-all cursor-pointer disabled:cursor-not-allowed disabled:opacity-50',
                isSelected ? SELECTED_CLASS : UNSELECTED_CLASS
              )}
            >
              {getDisplayLabel(opt, getLabel)}
            </button>
          );
        })}
      </div>
    </div>
  );
}
