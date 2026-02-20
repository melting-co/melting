import { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { cn } from '@/lib/utils';

interface DialogProps {
  open: boolean;
  onClose: () => void;
  children: React.ReactNode;
  className?: string;
  /** Position of the dialog: 'center' (default), 'left' (fills left side), or 'right' (slide-out panel from right) */
  position?: 'center' | 'left' | 'right';
}

export function Dialog({ open, onClose, children, className, position = 'center' }: DialogProps) {
  const overlayRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };

    if (open) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }

    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [open, onClose]);

  if (!open) return null;

  const isLeft = position === 'left';
  const isRight = position === 'right';

  const dialogContent = (
    <div
      ref={overlayRef}
      className={cn('fixed inset-0', (isLeft || isRight) ? 'z-[60]' : 'z-50')}
      onClick={(e) => {
        if (e.target === overlayRef.current) onClose();
      }}
    >
      {/* Backdrop */}
      <div
        className={cn(
          'absolute inset-0 backdrop-blur-sm',
          (isLeft || isRight) ? 'bg-black/30' : 'bg-black/50'
        )}
        onClick={onClose}
      />

      {/* Content */}
      <div
        className={cn(
          'absolute overflow-y-auto scrollbar-hide',
          'bg-background shadow-xl border border-border',
          'animate-in fade-in-0',
          isLeft && 'top-0 left-0 bottom-0 right-[420px] rounded-r-lg border-l-0 slide-in-from-left-2',
          isRight && 'top-0 right-0 bottom-0 w-[480px] rounded-l-lg border-r-0 slide-in-from-right-2',
          !isLeft && !isRight && 'top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-2xl max-h-[85vh] rounded-lg zoom-in-95',
          className
        )}
      >
        {children}
      </div>
    </div>
  );

  // Use portal to render outside parent stacking context
  return createPortal(dialogContent, document.body);
}

interface DialogHeaderProps {
  children: React.ReactNode;
  onClose?: () => void;
}

export function DialogHeader({ children, onClose }: DialogHeaderProps) {
  return (
    <div className="flex items-start justify-between p-6 border-b border-border">
      <div className="flex-1">{children}</div>
      {onClose && (
        <button
          onClick={onClose}
          className="p-1 rounded-md hover:bg-elevated transition-colors ml-4 cursor-pointer"
        >
          <X className="h-5 w-5 text-muted-foreground hover:text-foreground transition-colors" />
        </button>
      )}
    </div>
  );
}

export function DialogTitle({ children }: { children: React.ReactNode }) {
  return <h2 className="text-xl font-semibold text-foreground">{children}</h2>;
}

export function DialogDescription({ children }: { children: React.ReactNode }) {
  return <p className="text-sm text-muted-foreground mt-1">{children}</p>;
}

export function DialogContent({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn('p-6', className)}>{children}</div>;
}

export function DialogFooter({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-end gap-3 p-6 border-t border-border">
      {children}
    </div>
  );
}
