/**
 * TagInputField
 *
 * Reusable field for adding/removing tags (badges) with an input and add button.
 * Extracted from ProfilePage pattern (Badge + Input + Add button).
 *
 * Supports both controlled and uncontrolled usage.
 *
 * @example
 * // Controlled
 * <TagInputField value={skills} onChange={setSkills} placeholder="Add a skill..." />
 *
 * @example
 * // With label and hint
 * <TagInputField
 *   value={roles}
 *   onChange={setRoles}
 *   label="Target Roles"
 *   hint="(job titles you're looking for)"
 *   placeholder="Add a role..."
 * />
 */

import { useState, useCallback } from 'react';
import { Plus, X } from 'lucide-react';
import { Badge, Button, Input } from '@/components/ui';
import { cn } from '@/lib/utils';

export interface TagInputFieldProps {
  /** Current tags (controlled mode) */
  value?: string[];
  /** Callback when tags change (controlled mode) */
  onChange?: (values: string[]) => void;
  /** Initial values (uncontrolled mode) */
  defaultValue?: string[];
  /** Placeholder for the input */
  placeholder?: string;
  /** Label for the add button */
  addButtonLabel?: string;
  /** Optional label above the field */
  label?: string;
  /** Optional hint text (e.g. "(5-10 prioritized skills)") */
  hint?: string;
  /** Max width for the input (e.g. "max-w-xs", "max-w-sm") */
  inputClassName?: string;
  /** Additional class for the container */
  className?: string;
  /** Disabled state */
  disabled?: boolean;
  /** Called when a tag is added */
  onAdd?: (value: string) => void;
  /** Called when a tag is removed */
  onRemove?: (value: string) => void;
  /** Custom badge render for each tag */
  renderTag?: (tag: string, onRemove: () => void) => React.ReactNode;
}

const DEFAULT_BADGE_CLASS =
  'bg-secondary/50 text-foreground text-xs h-7 pl-2.5 pr-1.5 flex items-center gap-1';

export function TagInputField({
  value,
  onChange,
  defaultValue = [],
  placeholder = 'Add...',
  addButtonLabel = 'Add',
  label,
  hint,
  inputClassName = 'max-w-xs',
  className,
  disabled = false,
  onAdd,
  onRemove,
  renderTag,
}: TagInputFieldProps) {
  const [internalValues, setInternalValues] = useState<string[]>(defaultValue);
  const [inputValue, setInputValue] = useState('');

  const isControlled = value !== undefined;
  const values = isControlled ? value : internalValues;

  const updateValues = useCallback(
    (newValues: string[]) => {
      if (!isControlled) {
        setInternalValues(newValues);
      }
      onChange?.(newValues);
    },
    [isControlled, onChange]
  );

  const handleAdd = useCallback(() => {
    const trimmed = inputValue.trim();
    if (!trimmed || values.includes(trimmed)) return;

    const newValues = [...values, trimmed];
    updateValues(newValues);
    setInputValue('');
    onAdd?.(trimmed);
  }, [inputValue, values, updateValues, onAdd]);

  const handleRemove = useCallback(
    (tagToRemove: string) => {
      const newValues = values.filter((v) => v !== tagToRemove);
      updateValues(newValues);
      onRemove?.(tagToRemove);
    },
    [values, updateValues, onRemove]
  );

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLInputElement>) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        handleAdd();
      }
    },
    [handleAdd]
  );

  return (
    <div className={cn('space-y-2', className)}>
      {(label || hint) && (
        <label className="text-xs text-muted-foreground mb-2 block">
          {label}
          {hint && <span className="text-muted-foreground"> {hint}</span>}
        </label>
      )}
      <div className="flex flex-wrap gap-2 mb-3">
        {values.map((tag) =>
          renderTag ? (
            renderTag(tag, () => handleRemove(tag))
          ) : (
            <Badge
              key={tag}
              variant="outline"
              className={cn(DEFAULT_BADGE_CLASS)}
            >
              {tag}
              <button
                type="button"
                onClick={() => handleRemove(tag)}
                disabled={disabled}
                className="ml-0.5 hover:text-destructive transition-colors cursor-pointer disabled:cursor-not-allowed"
                aria-label={`Remove ${tag}`}
              >
                <X className="w-3 h-3" />
              </button>
            </Badge>
          )
        )}
      </div>
      <div className="flex gap-2">
        <Input
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          className={cn('bg-secondary border-border', inputClassName)}
        />
        <Button
          type="button"
          size="sm"
          variant="secondary"
          onClick={handleAdd}
          disabled={disabled}
          className="cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5 mr-1" /> {addButtonLabel}
        </Button>
      </div>
    </div>
  );
}
