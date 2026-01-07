import { User, Loader2, Sparkles, Check, Plus } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import type { ContactMatch } from '@/types/hunt';
import type { SequenceEnrollment } from '@/types/pursuit';

interface Contact {
  id: string;
  name: string;
  title?: string;
  email?: string;
  linkedin_url?: string;
}

interface HuntContactCardProps {
  match: ContactMatch;
  contact?: Contact;
  sequenceExists: boolean;
  enrollment?: SequenceEnrollment;
  isEnriching?: boolean;
  isEnrolling?: boolean;
  onEnrollInSequence: (contactId: string) => Promise<void>;
  onEnrich?: (contactId: string) => Promise<void>;
  onClick?: (contactId: string) => void;
}

export function HuntContactCard({
  match,
  contact,
  sequenceExists: _sequenceExists, // Used by parent for logic, not needed in card
  enrollment,
  isEnriching,
  isEnrolling,
  onEnrollInSequence,
  onEnrich,
  onClick,
}: HuntContactCardProps) {
  // Contact is enriched if it has an email (Apollo enrichment reveals email)
  const isEnriched = !!contact?.email;
  const showEnrichButton = contact && !isEnriched && !isEnriching && onEnrich;
  const isEnrolled = !!enrollment;

  const handleEnrichClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    onEnrich?.(match.contact_id);
  };

  const handleEnrollClick = async (e: React.MouseEvent) => {
    e.stopPropagation();
    await onEnrollInSequence(match.contact_id);
  };

  // Get enrollment step info for display
  const getEnrollmentLabel = () => {
    if (!enrollment) return '';
    const currentStep = enrollment.current_step || 1;
    const totalSteps = enrollment.step_info?.total_steps || 1;
    return `Enrolled · Step ${currentStep}/${totalSteps}`;
  };

  return (
    <Card
      className="p-4 hover:border-accent/50 transition-colors cursor-pointer"
      onClick={() => onClick?.(match.contact_id)}
    >
      <div className="flex items-start gap-3">
        <div className="h-10 w-10 rounded-lg bg-elevated flex items-center justify-center shrink-0">
          <User className="h-5 w-5 text-muted" />
        </div>
        <div className="flex-1 min-w-0">
          <h4 className="text-sm font-medium text-primary truncate">
            {contact?.name || 'Loading...'}
          </h4>
          {contact?.title && (
            <p className="text-xs text-muted mt-0.5">{contact.title}</p>
          )}
          <p className="text-xs text-secondary mt-1 italic">"{match.reason}"</p>
          {/* Enrich button row */}
          {(showEnrichButton || isEnriching || isEnriched) && (
            <div className="mt-2" onClick={(e) => e.stopPropagation()}>
              {showEnrichButton && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={handleEnrichClick}
                  className="h-7 text-xs"
                >
                  <Sparkles className="h-3 w-3 mr-1" />
                  Get Email
                </Button>
              )}
              {isEnriching && (
                <span className="inline-flex items-center text-xs text-muted">
                  <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                  Enriching...
                </span>
              )}
              {isEnriched && !isEnriching && (
                <span className="inline-flex items-center text-xs text-success">
                  <Check className="h-3 w-3 mr-1" />
                  {contact.email}
                </span>
              )}
            </div>
          )}
        </div>

        {/* Sequence enrollment button */}
        <div className="shrink-0" onClick={(e) => e.stopPropagation()}>
          {!isEnrolled ? (
            <Button
              size="sm"
              variant="default"
              onClick={handleEnrollClick}
              disabled={isEnrolling}
              className="gap-1"
            >
              {isEnrolling ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <Plus className="h-3 w-3" />
              )}
              Enroll in Sequence
            </Button>
          ) : (
            <Button
              size="sm"
              variant="secondary"
              disabled
              className="gap-1"
            >
              <Check className="h-3 w-3" />
              {getEnrollmentLabel()}
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}
