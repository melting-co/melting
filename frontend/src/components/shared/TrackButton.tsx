import { useState, useRef, useEffect } from 'react';
import { ChevronDown, Plus, X, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import {
  type JobStatus,
  type ContactStatus,
  JOB_STATUSES,
  CONTACT_STATUSES,
} from './StatusBadge';

type StatusOption = { value: string; label: string };

interface TrackButtonProps {
  currentStatus: JobStatus | ContactStatus | null;
  type: 'job' | 'contact';
  onTrack: (status: string) => Promise<void>;
  onUpdateStatus: (status: string) => Promise<void>;
  onUntrack: () => Promise<void>;
  disabled?: boolean;
  className?: string;
  openUpward?: boolean;
}

export function TrackButton({
  currentStatus,
  type,
  onTrack,
  onUpdateStatus,
  onUntrack,
  disabled = false,
  className,
  openUpward = false,
}: TrackButtonProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const statuses: StatusOption[] = type === 'job' ? JOB_STATUSES : CONTACT_STATUSES;
  const isTracked = currentStatus !== null;

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleStatusSelect = async (status: string) => {
    setIsLoading(true);
    try {
      if (isTracked) {
        await onUpdateStatus(status);
      } else {
        await onTrack(status);
      }
      setIsOpen(false);
    } finally {
      setIsLoading(false);
    }
  };

  const handleUntrack = async (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsLoading(true);
    try {
      await onUntrack();
      setIsOpen(false);
    } finally {
      setIsLoading(false);
    }
  };

  const currentLabel = isTracked
    ? statuses.find((s) => s.value === currentStatus)?.label || currentStatus
    : 'Track';

  return (
    <div className={cn('relative', className)} ref={dropdownRef}>
      <Button
        variant={isTracked ? 'secondary' : 'outline'}
        size="sm"
        onClick={(e) => {
          e.stopPropagation();
          setIsOpen(!isOpen);
        }}
        disabled={disabled || isLoading}
        className="gap-1 min-w-[100px]"
      >
        {isLoading ? (
          <Loader2 className="h-3 w-3 animate-spin" />
        ) : isTracked ? (
          <ChevronDown className="h-3 w-3" />
        ) : (
          <Plus className="h-3 w-3" />
        )}
        {currentLabel}
      </Button>

      {isOpen && (
        <div className={cn(
          "absolute right-0 z-50 min-w-[140px] rounded-md border border-border bg-surface shadow-lg",
          openUpward ? "bottom-full mb-1" : "top-full mt-1"
        )}>
          <div className="py-1">
            {statuses.map((status) => (
              <button
                key={status.value}
                onClick={(e) => {
                  e.stopPropagation();
                  handleStatusSelect(status.value);
                }}
                className={cn(
                  'w-full px-3 py-1.5 text-left text-sm hover:bg-elevated transition-colors',
                  currentStatus === status.value && 'bg-elevated text-accent'
                )}
              >
                {status.label}
              </button>
            ))}
            {isTracked && (
              <>
                <div className="border-t border-border my-1" />
                <button
                  onClick={handleUntrack}
                  className="w-full px-3 py-1.5 text-left text-sm text-error hover:bg-error/10 transition-colors flex items-center gap-2"
                >
                  <X className="h-3 w-3" />
                  Untrack
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
