import { cn } from '@/lib/utils';

interface NotificationBadgeProps {
  count: number;
  className?: string;
}

/**
 * A small badge that displays a notification count.
 * Designed to be positioned relative to a parent element.
 */
export function NotificationBadge({ count, className }: NotificationBadgeProps) {
  if (count === 0) {
    return null;
  }

  const displayCount = count > 99 ? '99+' : count.toString();

  return (
    <span
      className={cn(
        'inline-flex items-center justify-center',
        'min-w-[18px] h-[18px] px-1.5',
        'text-[10px] font-semibold',
        'bg-red-500 text-white',
        'rounded-full',
        className
      )}
    >
      {displayCount}
    </span>
  );
}
