import { useState, type ReactNode } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import { cn } from '@/lib/utils';

interface CollapsibleCardProps {
  title: string;
  children: ReactNode;
  defaultExpanded?: boolean;
  /** Optional content to show in the header next to the title (e.g., buttons) */
  headerActions?: ReactNode;
  className?: string;
}

export function CollapsibleCard({
  title,
  children,
  defaultExpanded = true,
  headerActions,
  className,
}: CollapsibleCardProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  return (
    <div
      className={cn(
        'rounded-lg border border-border bg-surface text-foreground shadow-sm',
        className
      )}
    >
      <div className="flex items-center justify-between p-6">
        <button
          className="flex items-center gap-2 text-left"
          onClick={() => setIsExpanded(!isExpanded)}
        >
          <h3 className="text-xl font-semibold leading-none tracking-tight">
            {title}
          </h3>
          <div className="text-muted-foreground">
            {isExpanded ? (
              <ChevronUp className="w-5 h-5" />
            ) : (
              <ChevronDown className="w-5 h-5" />
            )}
          </div>
        </button>
        {headerActions && (
          <div className="flex items-center gap-2">{headerActions}</div>
        )}
      </div>

      {isExpanded && <div className="p-6 pt-0">{children}</div>}
    </div>
  );
}
