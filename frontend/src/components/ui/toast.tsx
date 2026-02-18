import { X } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { ToastVariant } from '@/contexts/ToastContext';

interface ToastProps {
  title: string;
  description?: string;
  variant: ToastVariant;
  onDismiss: () => void;
}

const variantStyles: Record<ToastVariant, string> = {
  default: 'bg-surface border-border',
  success: 'bg-surface border-success',
  error: 'bg-surface border-error',
};

export function Toast({ title, description, variant, onDismiss }: ToastProps) {
  return (
    <div
      className={cn(
        'pointer-events-auto w-full max-w-sm rounded-lg border p-4 shadow-lg',
        'animate-in slide-in-from-right-full fade-in duration-300',
        variantStyles[variant]
      )}
      role="alert"
    >
      <div className="flex items-start gap-3">
        <div className="flex-1">
          <p className="text-sm font-semibold text-foreground">{title}</p>
          {description && (
            <p className="mt-1 text-sm text-muted-foreground">{description}</p>
          )}
        </div>
        <button
          onClick={onDismiss}
          className="rounded-md p-1 text-muted-foreground hover:text-foreground hover:bg-elevated transition-colors cursor-pointer"
          aria-label="Dismiss"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}

export function ToastContainer({ children }: { children: React.ReactNode }) {
  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 pointer-events-none">
      {children}
    </div>
  );
}
