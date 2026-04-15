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
      <ToggleButton
        label="Fast"
        hint="Haiku — quick lookups and simple tasks"
        active={value === FAST_MODEL}
        disabled={disabled}
        onClick={() => onChange(FAST_MODEL)}
      />
      <ToggleButton
        label="Smart"
        hint="Sonnet — research, applications, and complex workflows"
        active={value === SMART_MODEL}
        disabled={disabled}
        onClick={() => onChange(SMART_MODEL)}
      />
    </div>
  );
}

function ToggleButton({
  label,
  hint,
  active,
  disabled,
  onClick,
}: {
  label: string;
  hint: string;
  active: boolean;
  disabled?: boolean;
  onClick: () => void;
}) {
  return (
    <div className="relative group">
      <button
        type="button"
        disabled={disabled}
        onClick={onClick}
        className={cn(
          'rounded px-2.5 py-1 text-xs font-medium transition-colors',
          active
            ? 'bg-surface text-foreground shadow-sm'
            : 'text-muted-foreground hover:text-foreground',
          disabled && 'cursor-not-allowed'
        )}
      >
        {label}
      </button>
      <div className="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-2 opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap rounded-md bg-foreground px-2.5 py-1.5 text-[11px] text-background shadow-lg">
        {hint}
        <div className="absolute top-full left-1/2 -translate-x-1/2 border-4 border-transparent border-t-foreground" />
      </div>
    </div>
  );
}
