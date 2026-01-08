import { useMemo, useState } from 'react';
import { Zap, Send, CheckCircle, PauseCircle, ChevronDown, ChevronRight, Plus, Play } from 'lucide-react';
import { ContactOutreachCard } from './ContactOutreachCard';
import { Spinner } from '@/components/ui/spinner';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import type { Sequence, SequenceEnrollment, EnrollmentStatus } from '@/types/pursuit';

interface OutreachListProps {
  sequence: Sequence | null;
  enrollments: SequenceEnrollment[];
  isLoading: boolean;
  onReviewDraft: (enrollment: SequenceEnrollment) => void;
  onViewDetails: (enrollment: SequenceEnrollment) => void;
  onViewConversation?: (enrollment: SequenceEnrollment) => void;
  onCreateSequence?: () => void;
  onActivateSequence?: () => Promise<void>;
}

interface Section {
  id: string;
  title: string;
  icon: React.ReactNode;
  statuses: EnrollmentStatus[];
  defaultExpanded: boolean;
}

const SECTIONS: Section[] = [
  {
    id: 'action',
    title: 'Needs Action',
    icon: <Zap className="h-4 w-4 text-amber-500" />,
    statuses: ['draft_pending', 'responded'],
    defaultExpanded: true,
  },
  {
    id: 'progress',
    title: 'In Progress',
    icon: <Send className="h-4 w-4 text-blue-500" />,
    statuses: ['active'],
    defaultExpanded: true,
  },
  {
    id: 'completed',
    title: 'Completed',
    icon: <CheckCircle className="h-4 w-4 text-green-500" />,
    statuses: ['completed'],
    defaultExpanded: false,
  },
  {
    id: 'paused',
    title: 'Paused',
    icon: <PauseCircle className="h-4 w-4 text-gray-400" />,
    statuses: ['paused'],
    defaultExpanded: false,
  },
];

export function OutreachList({
  sequence,
  enrollments,
  isLoading,
  onReviewDraft,
  onViewDetails,
  onViewConversation,
  onCreateSequence,
  onActivateSequence,
}: OutreachListProps) {
  const [isActivating, setIsActivating] = useState(false);

  const handleActivate = async () => {
    if (!onActivateSequence) return;
    setIsActivating(true);
    try {
      await onActivateSequence();
    } catch (err) {
      console.error('Failed to activate sequence:', err);
    } finally {
      setIsActivating(false);
    }
  };
  const [expandedSections, setExpandedSections] = useState<Set<string>>(() => {
    return new Set(SECTIONS.filter((s) => s.defaultExpanded).map((s) => s.id));
  });

  // Group enrollments by section
  const enrollmentsBySection = useMemo(() => {
    const grouped: Record<string, SequenceEnrollment[]> = {};

    SECTIONS.forEach((section) => {
      grouped[section.id] = enrollments.filter((e) =>
        section.statuses.includes(e.status)
      );
    });

    return grouped;
  }, [enrollments]);

  const toggleSection = (sectionId: string) => {
    setExpandedSections((prev) => {
      const next = new Set(prev);
      if (next.has(sectionId)) {
        next.delete(sectionId);
      } else {
        next.add(sectionId);
      }
      return next;
    });
  };

  if (isLoading && enrollments.length === 0) {
    return (
      <div className="flex items-center justify-center py-12">
        <Spinner size="md" />
      </div>
    );
  }

  if (!sequence) {
    return (
      <div className="text-center py-8">
        <p className="text-sm text-muted-foreground mb-2">No outreach sequence yet.</p>
        <p className="text-xs text-muted-foreground mb-4">
          Create a sequence to start reaching out to contacts.
        </p>
        {onCreateSequence && (
          <Button
            size="sm"
            onClick={onCreateSequence}
            className="gap-1"
          >
            <Plus className="h-4 w-4" />
            Create Sequence
          </Button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Sequence header */}
      <div className="flex items-center justify-between mb-3">
        <span className="text-sm font-medium text-muted-foreground">
          {sequence.name || 'Outreach Sequence'}
        </span>
        {sequence.status === 'draft' && onActivateSequence && (
          <Button
            size="sm"
            variant="default"
            onClick={handleActivate}
            disabled={isActivating}
            className="h-7 text-xs px-3"
          >
            <Play className="h-3.5 w-3.5 mr-1.5" />
            {isActivating ? 'Starting...' : 'Start Sequence'}
          </Button>
        )}
      </div>

      {/* Sections */}
      {SECTIONS.map((section) => {
        const sectionEnrollments = enrollmentsBySection[section.id] || [];
        const isEmpty = sectionEnrollments.length === 0;
        const isExpanded = expandedSections.has(section.id);

        // Hide empty non-action sections
        if (isEmpty && section.id !== 'action') {
          return null;
        }

        return (
          <div key={section.id}>
            {/* Section header */}
            <button
              onClick={() => toggleSection(section.id)}
              className={cn(
                'flex items-center gap-2 w-full py-1.5 text-left cursor-pointer',
                'hover:bg-muted/50 rounded transition-colors -mx-1 px-1'
              )}
            >
              {isExpanded ? (
                <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5 text-muted-foreground" />
              )}
              {section.icon}
              <span className="text-sm font-medium">{section.title}</span>
              <span className="text-xs text-muted-foreground bg-muted px-1.5 py-0.5 rounded">
                {sectionEnrollments.length}
              </span>
            </button>

            {/* Section content */}
            {isExpanded && (
              <div className="mt-2 space-y-2 ml-5">
                {isEmpty ? (
                  section.id === 'action' && sequence.status === 'draft' && enrollments.length > 0 ? (
                    <p className="text-xs text-muted-foreground py-2">
                      Click "Start Sequence" to generate drafts for your enrolled contacts
                    </p>
                  ) : (
                    <p className="text-xs text-muted-foreground py-2">No contacts</p>
                  )
                ) : (
                  sectionEnrollments.map((enrollment) => (
                    <ContactOutreachCard
                      key={enrollment.id}
                      enrollment={enrollment}
                      onReviewDraft={() => onReviewDraft(enrollment)}
                      onViewDetails={() => onViewDetails(enrollment)}
                      onViewConversation={onViewConversation ? () => onViewConversation(enrollment) : undefined}
                    />
                  ))
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
