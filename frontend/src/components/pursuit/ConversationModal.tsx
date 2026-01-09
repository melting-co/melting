import { useEffect, useRef, useCallback, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useConversation, type EnrollmentContext } from '@/hooks/useConversation';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import { ConversationThread } from './ConversationThread';
import { EnrollmentAdvanceModal } from './EnrollmentAdvanceModal';
import type {
  EnrollmentContact,
  ContactRelationship,
  SequenceEnrollment,
  SequenceStatus,
} from '@/types/pursuit';

interface ConversationModalProps {
  open: boolean;
  contactId: string | null;
  contact?: EnrollmentContact | null;
  enrollment?: SequenceEnrollment | null;
  relationship?: ContactRelationship | null;
  sequenceStatus?: SequenceStatus;
  companyId?: string;
  onClose: () => void;
  onEnrich?: (contactId: string) => Promise<void>;
  isEnriching?: boolean;
  onPause?: (enrollmentId: string) => Promise<void>;
  onResume?: (enrollmentId: string) => Promise<void>;
  onUnenroll?: (enrollmentId: string) => Promise<void>;
  onUpdateRelationship?: (
    contactId: string,
    data: Partial<ContactRelationship>
  ) => Promise<void>;
}

export function ConversationModal({
  open,
  contactId,
  contact,
  enrollment,
  relationship: relationshipProp,
  sequenceStatus,
  companyId,
  onClose,
  onEnrich,
  isEnriching,
  onPause,
  onResume,
  onUnenroll,
  onUpdateRelationship,
}: ConversationModalProps) {
  const overlayRef = useRef<HTMLDivElement>(null);
  const authenticatedFetch = useAuthenticatedFetch();
  const { messages, isLoading, isSending, error, sendReply } =
    useConversation(open ? contactId : null);

  // State for enrollment advance modal
  const [enrollmentAdvanceContext, setEnrollmentAdvanceContext] = useState<EnrollmentContext | null>(null);

  // Handle escape key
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

  const handleSendReply = useCallback(
    async (subject: string, body: string, receivedMessageId?: string) => {
      const result = await sendReply(subject, body, companyId, receivedMessageId);

      // If we got enrollment context, show the advance modal
      if (result.success && result.enrollmentContext) {
        setEnrollmentAdvanceContext(result.enrollmentContext);
      }

      return result.success;
    },
    [sendReply, companyId]
  );

  // Handle advancing enrollment from active status
  const handleAdvanceEnrollment = useCallback(async () => {
    if (!enrollmentAdvanceContext || !companyId) return;

    const response = await authenticatedFetch(
      API_ENDPOINTS.SEQUENCE.ADVANCE_FROM_ACTIVE(
        companyId,
        enrollmentAdvanceContext.enrollment_id
      ),
      { method: 'POST' }
    );

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.message || 'Failed to advance enrollment');
    }
  }, [authenticatedFetch, companyId, enrollmentAdvanceContext]);

  // Handle closing the enrollment modal without advancing
  const handleKeepAwaiting = useCallback(() => {
    // Just close the modal - no action needed
  }, []);

  if (!open || !contactId) return null;

  const contactName = contact
    ? `${contact.first_name} ${contact.last_name}`.trim()
    : 'Contact';
  const contactEmail = contact?.email;
  const relationship = relationshipProp ?? enrollment?.relationship;

  const modalContent = (
    <div
      ref={overlayRef}
      className="fixed inset-0 z-50"
      onClick={(e) => {
        if (e.target === overlayRef.current) onClose();
      }}
    >
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" />

      {/* Modal container - center + right layout */}
      <div className="absolute inset-4 md:inset-8 lg:inset-12 flex gap-0 animate-in fade-in-0 zoom-in-95">
        {/* Left/Center: Conversation Thread */}
        <div className="flex-1 bg-background rounded-l-lg border border-r-0 border-border shadow-xl flex flex-col overflow-hidden">
          {/* Header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-border">
            <div>
              <h2 className="text-lg font-semibold text-foreground">
                Conversation with {contactName}
              </h2>
              {contactEmail && (
                <p className="text-sm text-muted-foreground">{contactEmail}</p>
              )}
            </div>
            <button
              onClick={onClose}
              className="p-2 rounded-md bg-muted/50 hover:bg-muted text-muted-foreground hover:text-foreground transition-colors"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          {/* Thread */}
          <ConversationThread
            messages={messages}
            isLoading={isLoading}
            isSending={isSending}
            error={error}
            contactName={contactName}
            contactEmail={contactEmail}
            onSendReply={handleSendReply}
          />
        </div>

        {/* Right: Contact Panel */}
        <div className="w-80 lg:w-96 bg-background rounded-r-lg border border-border shadow-xl flex flex-col overflow-hidden">
          <ContactSidePanel
            contact={contact}
            enrollment={enrollment}
            sequenceStatus={sequenceStatus}
            relationship={relationship}
            onEnrich={onEnrich}
            isEnriching={isEnriching}
            onPause={onPause}
            onResume={onResume}
            onUnenroll={onUnenroll}
            onUpdateRelationship={onUpdateRelationship}
          />
        </div>
      </div>
    </div>
  );

  return (
    <>
      {createPortal(modalContent, document.body)}

      {/* Enrollment advance modal - shown when sending to ACTIVE contact */}
      {enrollmentAdvanceContext && companyId && (
        <EnrollmentAdvanceModal
          open={!!enrollmentAdvanceContext}
          enrollmentContext={enrollmentAdvanceContext}
          companyId={companyId}
          onAdvance={handleAdvanceEnrollment}
          onKeepAwaiting={handleKeepAwaiting}
          onClose={() => setEnrollmentAdvanceContext(null)}
        />
      )}
    </>
  );
}

// ============================================================================
// Contact Side Panel (simplified version of ContactDetailPanel for the modal)
// ============================================================================

interface ContactSidePanelProps {
  contact?: EnrollmentContact | null;
  enrollment?: SequenceEnrollment | null;
  sequenceStatus?: SequenceStatus;
  relationship?: ContactRelationship | null;
  onEnrich?: (contactId: string) => Promise<void>;
  isEnriching?: boolean;
  onPause?: (enrollmentId: string) => Promise<void>;
  onResume?: (enrollmentId: string) => Promise<void>;
  onUnenroll?: (enrollmentId: string) => Promise<void>;
  onUpdateRelationship?: (
    contactId: string,
    data: Partial<ContactRelationship>
  ) => Promise<void>;
}

import {
  User,
  Mail,
  Briefcase,
  Linkedin,
  Sparkles,
  Loader2,
  Pause,
  Play,
  UserMinus,
  ExternalLink,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';

function ContactSidePanel({
  contact,
  enrollment,
  sequenceStatus: _sequenceStatus,
  relationship,
  onEnrich,
  isEnriching,
  onPause,
  onResume,
  onUnenroll,
  onUpdateRelationship,
}: ContactSidePanelProps) {
  // Note: sequenceStatus is available via props but not currently displayed
  const [notes, setNotes] = useState(relationship?.notes || '');
  const [isSavingNotes, setIsSavingNotes] = useState(false);

  const contactName = contact
    ? `${contact.first_name} ${contact.last_name}`.trim()
    : 'Contact';
  const isEnriched = !!contact?.enriched_at;
  const canEnrich = contact && !isEnriched && onEnrich;

  const handleSaveNotes = async () => {
    if (!contact || !onUpdateRelationship) return;
    setIsSavingNotes(true);
    try {
      await onUpdateRelationship(contact.id, { notes });
    } finally {
      setIsSavingNotes(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-4 py-4 border-b border-border">
        <div className="flex items-start gap-3">
          <div className="h-10 w-10 rounded-full bg-primary/10 flex items-center justify-center flex-shrink-0">
            <User className="h-5 w-5 text-primary" />
          </div>
          <div className="min-w-0 flex-1">
            <h3 className="font-semibold text-foreground truncate">
              {contactName}
            </h3>
            {contact?.title && (
              <p className="text-sm text-muted-foreground truncate">
                {contact.title}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Content - scrollable */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Contact Info */}
        <div className="space-y-2">
          {contact?.email && (
            <div className="flex items-center gap-2 text-sm">
              <Mail className="h-4 w-4 text-muted-foreground" />
              <span className="text-foreground truncate">{contact.email}</span>
            </div>
          )}
          {contact?.title && (
            <div className="flex items-center gap-2 text-sm">
              <Briefcase className="h-4 w-4 text-muted-foreground" />
              <span className="text-foreground">{contact.title}</span>
            </div>
          )}
          {contact?.linkedin_url && (
            <a
              href={contact.linkedin_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-2 text-sm text-primary hover:underline"
            >
              <Linkedin className="h-4 w-4" />
              <span>LinkedIn Profile</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>

        {/* Enrich button */}
        {canEnrich && (
          <Button
            variant="outline"
            size="sm"
            className="w-full"
            onClick={() => onEnrich(contact.id)}
            disabled={isEnriching}
          >
            {isEnriching ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Enriching...
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4 mr-2" />
                Enrich Contact
              </>
            )}
          </Button>
        )}


        {/* Notes */}
        {relationship && onUpdateRelationship && (
          <div className="space-y-2">
            <label className="text-sm font-medium text-foreground">Notes</label>
            <Textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Add notes about this contact..."
              className="min-h-[80px] resize-none text-sm"
            />
            {notes !== (relationship.notes || '') && (
              <Button
                size="sm"
                onClick={handleSaveNotes}
                disabled={isSavingNotes}
                className="w-full"
              >
                {isSavingNotes ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Saving...
                  </>
                ) : (
                  'Save Notes'
                )}
              </Button>
            )}
          </div>
        )}

        {/* Sequence Status */}
        {enrollment && (
          <div className="space-y-2 pt-2 border-t border-border">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-foreground">
                Sequence
              </span>
              <span
                className={cn(
                  'text-xs px-2 py-0.5 rounded-full',
                  enrollment.status === 'active' && 'bg-amber-100 text-amber-700',
                  enrollment.status === 'draft_pending' &&
                    'bg-amber-100 text-amber-700',
                  enrollment.status === 'awaiting_response' &&
                    'bg-blue-100 text-blue-700',
                  enrollment.status === 'paused' && 'bg-gray-100 text-gray-700',
                  enrollment.status === 'engaged' && 'bg-green-100 text-green-700',
                  enrollment.status === 'exhausted' && 'bg-gray-100 text-gray-700'
                )}
              >
                {enrollment.status === 'active'
                  ? 'Ready for Draft'
                  : enrollment.status === 'draft_pending'
                    ? 'Draft Ready'
                    : enrollment.status === 'awaiting_response'
                      ? 'Awaiting Response'
                      : enrollment.status === 'engaged'
                        ? 'Replied'
                        : enrollment.status === 'exhausted'
                          ? 'Exhausted'
                          : enrollment.status.charAt(0).toUpperCase() +
                            enrollment.status.slice(1)}
              </span>
            </div>

            {enrollment.step_info && (
              <div className="text-sm text-muted-foreground">
                Step {enrollment.step_info.step_number} of{' '}
                {enrollment.step_info.total_steps}
              </div>
            )}

            {/* Sequence actions */}
            <div className="flex gap-2 pt-2">
              {enrollment.status === 'active' && onPause && (
                <Button
                  variant="outline"
                  size="sm"
                  className="flex-1"
                  onClick={() => onPause(enrollment.id)}
                >
                  <Pause className="h-4 w-4 mr-1" />
                  Pause
                </Button>
              )}
              {enrollment.status === 'paused' && onResume && (
                <Button
                  variant="outline"
                  size="sm"
                  className="flex-1"
                  onClick={() => onResume(enrollment.id)}
                >
                  <Play className="h-4 w-4 mr-1" />
                  Resume
                </Button>
              )}
              {onUnenroll && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-red-600 hover:text-red-700 hover:bg-red-50"
                  onClick={() => onUnenroll(enrollment.id)}
                >
                  <UserMinus className="h-4 w-4 mr-1" />
                  Remove
                </Button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
