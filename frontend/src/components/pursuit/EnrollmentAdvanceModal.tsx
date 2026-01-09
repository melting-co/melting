import { useState } from 'react';
import { createPortal } from 'react-dom';
import { X, FastForward, Clock, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { EnrollmentContext } from '@/hooks/useConversation';

interface EnrollmentAdvanceModalProps {
  open: boolean;
  enrollmentContext: EnrollmentContext;
  companyId: string;
  onAdvance: () => Promise<void>;
  onKeepAwaiting: () => void;
  onClose: () => void;
}

export function EnrollmentAdvanceModal({
  open,
  enrollmentContext,
  companyId: _companyId,
  onAdvance,
  onKeepAwaiting,
  onClose,
}: EnrollmentAdvanceModalProps) {
  const [isAdvancing, setIsAdvancing] = useState(false);

  if (!open) return null;

  const { contact_name, current_step, total_steps } = enrollmentContext;
  const isOnLastStep = current_step >= total_steps;

  const handleAdvance = async () => {
    setIsAdvancing(true);
    try {
      await onAdvance();
      onClose();
    } catch (err) {
      console.error('Failed to advance enrollment:', err);
    } finally {
      setIsAdvancing(false);
    }
  };

  const handleKeepAwaiting = () => {
    onKeepAwaiting();
    onClose();
  };

  const modalContent = (
    <div className="fixed inset-0 z-[60] flex items-center justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/50 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative bg-background rounded-lg border border-border shadow-xl w-full max-w-md mx-4 animate-in fade-in-0 zoom-in-95">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <h2 className="text-lg font-semibold text-foreground">
            Message Sent
          </h2>
          <button
            onClick={onClose}
            className="p-1.5 rounded-md hover:bg-muted text-muted-foreground hover:text-foreground transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Content */}
        <div className="px-6 py-5 space-y-4">
          <p className="text-sm text-foreground">
            You sent a message to <span className="font-medium">{contact_name}</span>.
          </p>

          <p className="text-sm text-muted-foreground">
            This contact is currently on step {current_step} of {total_steps} in your outreach sequence.
          </p>

          <div className="bg-muted/50 rounded-lg p-4 space-y-3">
            <p className="text-sm font-medium text-foreground">
              What would you like to do?
            </p>

            <div className="space-y-2">
              {/* Advance option */}
              <button
                onClick={handleAdvance}
                disabled={isAdvancing}
                className="w-full flex items-start gap-3 p-3 rounded-md border border-border bg-background hover:bg-muted/50 transition-colors text-left disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <FastForward className="h-5 w-5 text-primary flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-foreground">
                    {isOnLastStep ? 'Complete sequence' : 'Advance to next step'}
                  </p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    {isOnLastStep
                      ? 'Mark this contact as finished with the sequence'
                      : `Move to step ${current_step + 1} of ${total_steps}`}
                  </p>
                </div>
                {isAdvancing && (
                  <Loader2 className="h-4 w-4 animate-spin text-primary ml-auto" />
                )}
              </button>

              {/* Keep awaiting option */}
              <button
                onClick={handleKeepAwaiting}
                disabled={isAdvancing}
                className="w-full flex items-start gap-3 p-3 rounded-md border border-border bg-background hover:bg-muted/50 transition-colors text-left disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Clock className="h-5 w-5 text-blue-500 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-foreground">
                    Keep awaiting response
                  </p>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Stay on step {current_step} until they reply
                  </p>
                </div>
              </button>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-border flex justify-end">
          <Button variant="ghost" size="sm" onClick={onClose}>
            Dismiss
          </Button>
        </div>
      </div>
    </div>
  );

  return createPortal(modalContent, document.body);
}
