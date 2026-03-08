import { cn } from '@/lib/utils';

interface SourceCardProps {
  source: string;
  label: string;
  total: number;
  newCount: number;
  matchCount: number;
  isSelected: boolean;
  onClick: () => void;
  brandColor: string;
  bgColor: string;
  borderColor: string;
}

export function SourceCard({
  label,
  total,
  newCount,
  matchCount,
  isSelected,
  onClick,
  brandColor,
  bgColor,
  borderColor,
}: SourceCardProps) {
  return (
    <button
      onClick={onClick}
      className={cn(
        'min-w-[140px] px-3 py-2.5 rounded-lg border transition-all cursor-pointer text-left shrink-0',
        isSelected
          ? cn(bgColor, borderColor)
          : 'glass-card hover:bg-elevated/30'
      )}
    >
      <p className={cn('text-sm font-medium', isSelected ? brandColor : 'text-foreground')}>
        {label}
      </p>
      <div className="flex items-center gap-2 mt-1">
        <span className="text-xs text-muted-foreground">{total} signals</span>
        {newCount > 0 && (
          <span className="text-xs px-1.5 py-0.5 rounded-full bg-accent/20 text-accent font-medium">
            {newCount} new
          </span>
        )}
      </div>
      {matchCount > 0 && (
        <p className="text-xs text-success mt-0.5">{matchCount} tracked</p>
      )}
    </button>
  );
}
