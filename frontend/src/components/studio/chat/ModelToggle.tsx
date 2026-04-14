import { cn } from '@/lib/utils';

const FAST_MODEL = 'claude-haiku-4-5';
const SMART_MODEL = 'claude-sonnet-4-6';

interface ModelToggleProps {
  value?: string;
  onChange: (model: string) => void;
  disabled?: boolean;
}

export function ModelToggle({ value = SMART_MODEL, onChange, disabled }: ModelToggleProps) {
  return (
    <div className={cn(
      "flex items-center rounded-md border border-border bg-elevated p-0.5 text-sm",
      disabled && "opacity-50"
    )}>
      <button
        type="button"
        disabled={disabled}
        onClick={() => onChange(FAST_MODEL)}
        className={cn(
          'rounded px-2.5 py-1 text-xs font-medium transition-colors',
          value === FAST_MODEL
            ? 'bg-surface text-foreground shadow-sm'
            : 'text-muted-foreground hover:text-foreground',
          disabled && 'cursor-not-allowed'
        )}
      >
        Fast
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={() => onChange(SMART_MODEL)}
        className={cn(
          'rounded px-2.5 py-1 text-xs font-medium transition-colors',
          value === SMART_MODEL
            ? 'bg-surface text-foreground shadow-sm'
            : 'text-muted-foreground hover:text-foreground',
          disabled && 'cursor-not-allowed'
        )}
      >
        Smart
      </button>
    </div>
  );
}
