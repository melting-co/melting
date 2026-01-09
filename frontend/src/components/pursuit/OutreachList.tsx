import { useMemo, useState } from 'react';
import { Zap, Clock, PauseCircle, UserX, ChevronDown, ChevronRight } from 'lucide-react';
import { ContactOutreachCard } from './ContactOutreachCard';
import { Spinner } from '@/components/ui/spinner';
import { cn } from '@/lib/utils';
import type { Sequence, SequenceEnrollment, EnrollmentStatus } from '@/types/pursuit';

interface OutreachListProps {
  sequence: Sequence | null;
  enrollments: SequenceEnrollment[];
  isLoading: boolean;
  onReviewDraft: (enrollment: SequenceEnrollment) => void;
  onViewDetails: (enrollment: SequenceEnrollment) => void;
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
    statuses: ['draft_pending', 'active'],
    defaultExpanded: true,
  },
  {
    id: 'awaiting',
    title: 'Awaiting Response',
    icon: <Clock className="h-4 w-4 text-blue-500" />,
    statuses: ['awaiting_response'],
    defaultExpanded: true,
  },
  {
    id: 'paused',
    title: 'Paused',
    icon: <PauseCircle className="h-4 w-4 text-gray-400" />,
    statuses: ['paused'],
    defaultExpanded: false,
  },
  {
    id: 'exhausted',
    title: 'Exhausted',
    icon: <UserX className="h-4 w-4 text-gray-400" />,
    statuses: ['exhausted'],
    defaultExpanded: false,
  },
];

export function OutreachList({
  sequence,
  enrollments,
  isLoading,
  onReviewDraft,
  onViewDetails,
}: OutreachListProps) {
  const [expandedSections, setExpandedSections] = useState<Set<string>>(() => {
    return new Set(SECTIONS.filter((s) => s.defaultExpanded).map((s) => s.id));
  });

  // Group enrollments by section based on explicit status
  // Engaged contacts (status='engaged') are shown separately in EngagedContactsList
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

  if (!sequence || enrollments.length === 0) {
    return (
      <div className="text-center py-8">
        <p className="text-sm text-muted-foreground">No contacts enrolled yet.</p>
        <p className="text-xs text-muted-foreground mt-1">
          Add contacts from the Contacts tab to start outreach.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">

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
                  <p className="text-xs text-muted-foreground py-2">No contacts</p>
                ) : (
                  sectionEnrollments.map((enrollment) => (
                    <ContactOutreachCard
                      key={enrollment.id}
                      enrollment={enrollment}
                      onReviewDraft={() => onReviewDraft(enrollment)}
                      onViewDetails={() => onViewDetails(enrollment)}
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
