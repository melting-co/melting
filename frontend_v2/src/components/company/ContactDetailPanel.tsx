import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  Mail,
  Linkedin,
  Phone,
  MapPin,
  Copy,
  Check,
  Send,
  Loader2,
  Sparkles,
  ArrowRight,
  UserPlus,
} from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Badge,
} from '@/components/ui';
import { WarmthStepper } from '@/components/contact';
import { EnrollSequenceModal } from '@/components/contact/modals';
import { cn } from '@/lib/utils';
import { useEnrichContact, useTrackedContactDetails, useContactEnrollment, useTrackContact } from '@/hooks';
import type { Contact, TrackedContact, ContactTrackingStatus, ContactWarmth } from '@/types';

interface ContactDetailPanelProps {
  contact: Contact | TrackedContact | null;
  open: boolean;
  onClose: () => void;
  companyName?: string;
  isTracked?: boolean;
  onContactUpdated?: (contact: Contact) => void;
  onContactTracked?: () => void;
}

function SequenceProgressStepper({
  progress,
}: {
  progress: TrackedContact['sequence_progress'];
}) {
  if (!progress) return null;

  return (
    <div className="flex items-center gap-1.5">
      {Array.from({ length: progress.total_steps }).map((_, i) => {
        const stepNum = i + 1;
        const isComplete = stepNum < progress.current_step;
        const isCurrent = stepNum === progress.current_step;
        const isPending = stepNum > progress.current_step;

        return (
          <div key={i} className="flex items-center">
            <div
              className={cn(
                'w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-medium',
                isComplete && 'bg-accent text-white',
                isCurrent && 'border-2 border-accent text-accent',
                isPending && 'border border-border text-muted'
              )}
            >
              {isComplete ? '✓' : stepNum}
            </div>
            {i < progress.total_steps - 1 && (
              <div
                className={cn(
                  'w-4 h-0.5 mx-0.5',
                  isComplete ? 'bg-accent' : 'bg-border'
                )}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

// Type guard to check if contact is a TrackedContact
function isTrackedContact(contact: Contact | TrackedContact | null): contact is TrackedContact {
  return contact !== null && 'tracking' in contact && contact.tracking !== undefined;
}

export function ContactDetailPanel({
  contact,
  open,
  onClose,
  companyName,
  isTracked = false,
  onContactUpdated,
  onContactTracked,
}: ContactDetailPanelProps) {
  const tracked = contact && isTrackedContact(contact) ? contact : null;
  const [copiedEmail, setCopiedEmail] = useState(false);
  const [enrichedData, setEnrichedData] = useState<Partial<Contact> | null>(null);
  const [showEnrollModal, setShowEnrollModal] = useState(false);
  const { enrichContact, isEnriching } = useEnrichContact();

  // Reset enriched data when contact changes
  useEffect(() => {
    setEnrichedData(null);
    setCopiedEmail(false);
  }, [contact?.id]);
  const { trackContact, isLoading: isTracking } = useTrackContact();

  // Fetch tracking details for tracked contacts
  const { tracking: trackingDetails, refetch: refetchTracking } = useTrackedContactDetails(
    contact?.id,
    isTracked
  );

  // Enrollment functionality
  const { enrollContact, isEnrolling } = useContactEnrollment(
    contact?.id ?? '',
    () => {
      setShowEnrollModal(false);
      refetchTracking(); // Refresh tracking details to update enrollment status
    }
  );

  const handleEnroll = async (sequenceId: string) => {
    return await enrollContact({ sequence_id: sequenceId });
  };

  // Check if contact can be enrolled (tracked but not enrolled)
  const isEnrolled = tracked?.tracking?.is_enrolled || trackingDetails?.is_enrolled;
  const canEnroll = (isTracked || tracked) && !isEnrolled;

  // Merge enriched data with original contact
  const displayContact = contact ? { ...contact, ...enrichedData } : null;

  const handleEnrich = async () => {
    if (!contact) return;
    const result = await enrichContact(contact.id);
    if (result) {
      setEnrichedData(result);
      onContactUpdated?.(result);
    }
  };

  const handleTrackContact = async () => {
    if (!contact) return;
    const result = await trackContact({ contactId: contact.id });
    if (result) {
      onContactTracked?.();
    }
  };

  if (!contact) return null;

  const handleCopyEmail = async () => {
    if (displayContact?.email) {
      await navigator.clipboard.writeText(displayContact.email);
      setCopiedEmail(true);
      setTimeout(() => setCopiedEmail(false), 2000);
    }
  };

  const getStatusBadgeVariant = (
    status: ContactTrackingStatus
  ): 'default' | 'secondary' | 'success' | 'warning' | 'error' | 'outline' => {
    switch (status) {
      case 'responded':
      case 'converted':
        return 'success';
      case 'draft_pending':
        return 'warning';
      case 'awaiting_response':
        return 'default';
      case 'bounced':
      case 'unsubscribed':
        return 'error';
      default:
        return 'secondary';
    }
  };

  const getStatusLabel = (status: ContactTrackingStatus) => {
    switch (status) {
      case 'identified':
        return 'Identified';
      case 'enrolled':
        return 'Enrolled';
      case 'draft_pending':
        return 'Draft Ready';
      case 'awaiting_response':
        return 'Awaiting Reply';
      case 'responded':
        return 'Replied';
      case 'converted':
        return 'Converted';
      case 'unsubscribed':
        return 'Unsubscribed';
      case 'bounced':
        return 'Bounced';
      default:
        return status;
    }
  };

  const fullName = `${displayContact?.first_name ?? ''} ${displayContact?.last_name ?? ''}`;
  const warmth: ContactWarmth = tracked?.tracking?.warmth || trackingDetails?.warmth || 'cold';

  return (
    <>
    <Dialog open={open && !showEnrollModal} onClose={onClose} position="right">
      <DialogHeader onClose={onClose}>
        <DialogTitle>{fullName}</DialogTitle>
        <p className="text-sm text-secondary mt-1">
          {displayContact?.title}
          {companyName && ` · ${companyName}`}
        </p>
      </DialogHeader>

      <DialogContent>
        <div className="space-y-6">
          {/* Warmth Stepper - for tracked contacts */}
          {(isTracked || tracked) && (
            <div className="py-2">
              <WarmthStepper warmth={warmth} size="sm" />
            </div>
          )}

          {/* Contact Info */}
          <div className="space-y-3">
            {displayContact?.email ? (
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm">
                  <Mail className="h-4 w-4 text-muted" />
                  <span className="text-primary">{displayContact.email}</span>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    onClick={handleCopyEmail}
                    className="p-1.5 rounded hover:bg-elevated text-muted hover:text-secondary transition-colors"
                    title="Copy email"
                  >
                    {copiedEmail ? (
                      <Check className="h-4 w-4 text-success" />
                    ) : (
                      <Copy className="h-4 w-4" />
                    )}
                  </button>
                  <a
                    href={`mailto:${displayContact.email}`}
                    className="p-1.5 rounded hover:bg-elevated text-muted hover:text-secondary transition-colors"
                    title="Send email"
                  >
                    <Send className="h-4 w-4" />
                  </a>
                </div>
              </div>
            ) : (
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm">
                  <Mail className="h-4 w-4 text-muted" />
                  <span className="text-muted italic">No email</span>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={handleEnrich}
                  disabled={isEnriching}
                >
                  {isEnriching ? (
                    <Loader2 className="h-3 w-3 animate-spin mr-1" />
                  ) : (
                    <Sparkles className="h-3 w-3 mr-1" />
                  )}
                  Get Email
                </Button>
              </div>
            )}

            {displayContact?.linkedin_url && (
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm">
                  <Linkedin className="h-4 w-4 text-muted" />
                  <span className="text-primary truncate max-w-[200px]">
                    {displayContact.linkedin_url.replace('https://linkedin.com/in/', '')}
                  </span>
                </div>
                <a
                  href={displayContact.linkedin_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-accent hover:text-accent-hover"
                >
                  Open
                </a>
              </div>
            )}

            {displayContact?.phone && (
              <div className="flex items-center gap-2 text-sm">
                <Phone className="h-4 w-4 text-muted" />
                <span className="text-primary">{displayContact.phone}</span>
              </div>
            )}

            {displayContact?.location && (
              <div className="flex items-center gap-2 text-sm">
                <MapPin className="h-4 w-4 text-muted" />
                <span className="text-secondary">{displayContact.location}</span>
              </div>
            )}
          </div>

          {/* Outreach Status - for tracked contacts */}
          {tracked?.tracking && (
            <div className="bg-surface rounded-lg border border-border p-4">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm font-medium text-primary">
                  Outreach Status
                </span>
                <Badge variant={getStatusBadgeVariant(tracked.tracking.status)}>
                  {getStatusLabel(tracked.tracking.status)}
                </Badge>
              </div>

              {tracked?.sequence_progress && (
                <>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs text-muted">
                      {tracked?.sequence_progress.sequence_name}
                    </span>
                    <SequenceProgressStepper
                      progress={tracked?.sequence_progress}
                    />
                  </div>
                  {tracked?.sequence_progress.last_action && (
                    <p className="text-xs text-secondary">
                      Last: {tracked?.sequence_progress.last_action}
                    </p>
                  )}
                  {tracked?.sequence_progress.next_action_date && (
                    <p className="text-xs text-muted mt-1">
                      Next step:{' '}
                      {new Date(
                        tracked?.sequence_progress.next_action_date
                      ).toLocaleDateString('en-US', {
                        month: 'short',
                        day: 'numeric',
                      })}
                    </p>
                  )}
                </>
              )}

              {!tracked.tracking.is_enrolled &&
                tracked.tracking.status === 'identified' && (
                  <p className="text-xs text-muted">Not enrolled in any sequence</p>
                )}
            </div>
          )}
        </div>
      </DialogContent>

      {/* Footer */}
      <div className="p-6 border-t border-border">
        {/* Track Contact button (untracked) or Manage Relationship link (tracked) */}
        {isTracked || tracked ? (
          <Link
            to={`/contacts/${contact.id}`}
            onClick={onClose}
            className="flex items-center justify-between w-full p-3 bg-accent/10 hover:bg-accent/20 rounded-lg transition-colors group"
          >
            <span className="font-medium text-accent">Manage Relationship</span>
            <ArrowRight className="h-4 w-4 text-accent group-hover:translate-x-1 transition-transform" />
          </Link>
        ) : (
          <Button
            className="w-full"
            onClick={handleTrackContact}
            disabled={isTracking}
          >
            {isTracking ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <UserPlus className="h-4 w-4 mr-2" />
            )}
            Track Contact
          </Button>
        )}

        {/* Enroll in Sequence Button */}
        {canEnroll && (
          <Button
            variant="secondary"
            className="w-full mt-4"
            onClick={() => setShowEnrollModal(true)}
          >
            <UserPlus className="h-4 w-4 mr-2" />
            Enroll in Sequence
          </Button>
        )}

        {/* Quick Actions */}
        {displayContact?.phone && (
          <div className="flex items-center gap-2 mt-4">
            <Button
              variant="secondary"
              size="sm"
              className="flex-1"
              onClick={() => window.location.href = `tel:${displayContact.phone}`}
            >
              <Phone className="h-4 w-4 mr-1" />
              Call
            </Button>
          </div>
        )}
      </div>
    </Dialog>

    {/* Enroll in Sequence Modal - must be outside Dialog to avoid z-index issues */}
    {contact && (
      <EnrollSequenceModal
        open={showEnrollModal}
        onClose={() => setShowEnrollModal(false)}
        companyId={contact.company_id}
        contactEmail={displayContact?.email}
        onSubmit={handleEnroll}
        isLoading={isEnrolling}
      />
    )}
  </>
  );
}
