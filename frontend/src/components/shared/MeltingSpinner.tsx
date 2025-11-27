import { cn } from '@/lib/utils';

export type MeltingStatus = 'idle' | 'loading' | 'success' | 'error';

interface MeltingSpinnerProps {
  status: MeltingStatus;
  className?: string;
}

/**
 * Melting theme spinner:
 * - idle: no emoji
 * - loading: 🧊 spinning (ice cube melting)
 * - success: 💧 (melted to water)
 * - error: ❄️ (frozen/failed)
 */
export function MeltingSpinner({ status, className }: MeltingSpinnerProps) {
  if (status === 'idle') return null;

  const emoji = status === 'loading' ? '🧊' : status === 'success' ? '💧' : '❄️';

  return (
    <span
      className={cn(
        'inline-block',
        status === 'loading' && 'animate-spin',
        className
      )}
    >
      {emoji}
    </span>
  );
}
