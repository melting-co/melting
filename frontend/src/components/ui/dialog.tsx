import { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { cn } from '@/lib/utils';

interface DialogProps {
  open: boolean;
  onClose: () => void;
  children: React.ReactNode;
  className?: string;
  /** Position of the dialog: 'center' (default), 'left', 'right', or 'fullscreen' */
  position?: 'center' | 'left' | 'right' | 'fullscreen';
  /** Whether clicking overlay or pressing Escape closes the dialog. Default true. */
  dismissible?: boolean;
}

export function Dialog({
  open,
  onClose,
  children,
  className,
  position = 'center',
  dismissible = true,
}: DialogProps) {
  const overlayRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && dismissible) onClose();
    };

    if (open) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }

    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [open, onClose, dismissible]);

  if (!open) return null;

  const isLeft = position === 'left';
  const isRight = position === 'right';
  const isFullscreen = position === 'fullscreen';

  const dialogContent = (
    <div
      ref={overlayRef}
      className={cn('fixed inset-0', (isLeft || isRight || isFullscreen) ? 'z-[60]' : 'z-50')}
      onClick={
        dismissible
          ? (e) => {
              if (e.target === overlayRef.current) onClose();
            }
          : undefined
      }
    >
      {/* Backdrop */}
      <div
        className={cn(
          'absolute inset-0 backdrop-blur-sm',
          (isLeft || isRight) ? 'bg-black/30' : 'bg-black/50'
        )}
        onClick={dismissible ? onClose : undefined}
      />

      {/* Content */}
      <div
        className={cn(
          'absolute overflow-y-auto scrollbar-hide',
          'bg-background shadow-xl border border-border',
          'animate-in fade-in-0',
          isLeft && 'top-0 left-0 bottom-0 right-[420px] rounded-r-lg border-l-0 slide-in-from-left-2',
          isRight && 'top-0 right-0 bottom-0 w-[480px] rounded-l-lg border-r-0 slide-in-from-right-2',
          isFullscreen &&
            'inset-0 w-full h-full max-w-none max-h-none rounded-none border-0 zoom-in-95',
          !isLeft && !isRight && !isFullscreen &&
            'top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-full max-w-2xl max-h-[85vh] rounded-lg zoom-in-95',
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

export function DialogFooter({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'flex items-center justify-end gap-3 p-6 border-t border-border',
        className
      )}
    >
      {children}
    </div>
  );
}
