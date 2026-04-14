import { Wrench } from 'lucide-react';
import { cn } from '@/lib/utils';

interface InlineToolChipProps {
  label: string;
  count?: number;
  className?: string;
}

export function InlineToolChip({ label, count, className }: InlineToolChipProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full bg-elevated px-2 py-0.5 text-xs text-muted-foreground',
        className
      )}
    >
      <Wrench className="h-3 w-3 shrink-0" />
      {label}
      {count && count > 1 && (
        <span className="text-[10px] opacity-60">×{count}</span>
      )}
    </span>
  );
}
