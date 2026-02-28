/**
 * AutoResizeTextarea
 *
 * Textarea that automatically grows to fit its content using useRef and
 * scrollHeight. Extracted from ProfilePage pattern (Background, Pitch).
 *
 * Supports both controlled and uncontrolled usage.
 *
 * @example
 * <AutoResizeTextarea
 *   value={pitch}
 *   onChange={(e) => setPitch(e.target.value)}
 *   placeholder="A brief intro..."
 *   minHeight={80}
 * />
 */

import {
  useRef,
  useEffect,
  useCallback,
  type TextareaHTMLAttributes,
} from 'react';
import { cn } from '@/lib/utils';

const DEFAULT_CLASS =
  'w-full p-3 rounded-lg bg-secondary border border-border text-foreground text-sm resize-none focus:outline-none focus:border-primary overflow-hidden';

export interface AutoResizeTextareaProps
  extends Omit<
    TextareaHTMLAttributes<HTMLTextAreaElement>,
    'value' | 'defaultValue'
  > {
  /** Controlled value */
  value?: string;
  /** Uncontrolled default value */
  defaultValue?: string;
  /** Min height in pixels (default: 80) */
  minHeight?: number;
  /** Additional class names */
  className?: string;
}

export function AutoResizeTextarea({
  value,
  defaultValue,
  onChange,
  minHeight = 80,
  className,
  ...rest
}: AutoResizeTextareaProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const autoResize = useCallback(
    (el: HTMLTextAreaElement | null) => {
      if (el) {
        el.style.height = 'auto';
        el.style.height = `${Math.max(minHeight, el.scrollHeight)}px`;
      }
    },
    [minHeight]
  );

  useEffect(() => {
    autoResize(textareaRef.current);
  }, [value, defaultValue, autoResize]);

  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    autoResize(e.target);
    onChange?.(e);
  };

  const isControlled = value !== undefined;

  return (
    <textarea
      ref={textareaRef}
      {...(isControlled
        ? { value }
        : defaultValue !== undefined
          ? { defaultValue }
          : {})}
      onChange={handleChange}
      style={{ minHeight }}
      className={cn(DEFAULT_CLASS, className)}
      {...rest}
    />
  );
}
