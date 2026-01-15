import { cn } from '@/lib/utils';
import type { ContactWarmth } from '@/types';

const WARMTH_STAGES: { key: ContactWarmth; label: string; color: string }[] = [
  { key: 'cold', label: 'Cold', color: 'blue' },
  { key: 'warm', label: 'Warm', color: 'amber' },
  { key: 'hot', label: 'Hot', color: 'red' },
];

interface WarmthStepperProps {
  warmth: ContactWarmth;
  onWarmthChange?: (warmth: ContactWarmth) => void;
  isUpdating?: boolean;
  size?: 'sm' | 'md';
}

export function WarmthStepper({
  warmth,
  onWarmthChange,
  isUpdating,
  size = 'md',
}: WarmthStepperProps) {
  const currentIndex = WARMTH_STAGES.findIndex((s) => s.key === warmth);

  return (
    <div className="flex items-center justify-center gap-2">
      {WARMTH_STAGES.map((stage, i) => {
        const isActive = i === currentIndex;
        const isPast = i < currentIndex;
        const canClick = onWarmthChange && !isUpdating;

        return (
          <div key={stage.key} className="flex items-center">
            <button
              onClick={() => canClick && onWarmthChange(stage.key)}
              disabled={!canClick}
              className={cn(
                'flex flex-col items-center gap-1 rounded-lg transition-all',
                size === 'md' ? 'px-4 py-2' : 'px-2 py-1',
                canClick && 'hover:bg-elevated cursor-pointer',
                !canClick && 'cursor-default'
              )}
            >
              <div
                className={cn(
                  'rounded-full flex items-center justify-center font-medium transition-all',
                  size === 'md' ? 'w-10 h-10 text-sm' : 'w-7 h-7 text-xs',
                  // Cold styling
                  stage.key === 'cold' && isActive && 'bg-blue-500 text-white',
                  stage.key === 'cold' && !isActive && 'border-2 border-blue-300 text-blue-400',
                  // Warm styling
                  stage.key === 'warm' && isActive && 'bg-amber-500 text-white',
                  stage.key === 'warm' && !isActive && isPast && 'bg-amber-500 text-white',
                  stage.key === 'warm' && !isActive && !isPast && 'border-2 border-amber-300 text-amber-400',
                  // Hot styling
                  stage.key === 'hot' && isActive && 'bg-red-500 text-white',
                  stage.key === 'hot' && !isActive && 'border-2 border-red-300 text-red-400'
                )}
              >
                {stage.key === 'cold' && (isActive ? '❄️' : '○')}
                {stage.key === 'warm' && (isActive || isPast ? '🔥' : '○')}
                {stage.key === 'hot' && (isActive ? '🔥' : '○')}
              </div>
              <span
                className={cn(
                  size === 'md' ? 'text-xs' : 'text-[10px]',
                  isActive ? 'font-medium' : 'text-muted',
                  stage.key === 'cold' && isActive && 'text-blue-600',
                  stage.key === 'warm' && isActive && 'text-amber-600',
                  stage.key === 'hot' && isActive && 'text-red-600'
                )}
              >
                {stage.label}
              </span>
            </button>
            {i < WARMTH_STAGES.length - 1 && (
              <div
                className={cn(
                  'h-0.5 transition-colors',
                  size === 'md' ? 'w-8' : 'w-4',
                  isPast || (i === currentIndex - 1) ? 'bg-amber-400' : 'bg-border'
                )}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
