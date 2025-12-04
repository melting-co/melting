import { cn } from '@/lib/utils';
import { formatPercentage } from '@/lib/formatters';

interface UsageBarProps {
  used: number;
  limit: number;
  showPercentage?: boolean;
  className?: string;
}

/**
 * Progress bar showing usage percentage with color thresholds
 * Green: 0-75%, Orange: 75-90%, Red: 90%+
 */
export function UsageBar({
  used,
  limit,
  showPercentage = true,
  className,
}: UsageBarProps) {
  const ratio = limit > 0 ? Math.min(used / limit, 1) : 0;
  const percentage = ratio * 100;

  // Determine color based on usage percentage
  const getBarColor = () => {
    if (percentage >= 90) return 'bg-red-500';
    if (percentage >= 75) return 'bg-yellow-500';
    return 'bg-green-500';
  };

  return (
    <div className={cn('flex items-center gap-2', className)}>
      <div className="flex-1 h-2 bg-elevated rounded-full overflow-hidden">
        <div
          className={cn('h-full rounded-full transition-all', getBarColor())}
          style={{ width: `${percentage}%` }}
        />
      </div>
      {showPercentage && (
        <span className="text-xs text-secondary w-10 text-right">
          {formatPercentage(ratio)}
        </span>
      )}
    </div>
  );
}
