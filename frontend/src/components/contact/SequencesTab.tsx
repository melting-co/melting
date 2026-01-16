import { Zap, Plus, ChevronRight, MessageCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button, Badge } from '@/components/ui';
import type { ContactWarmth } from '@/types';

// Tracking shape from useContactTrackingData hook
interface TrackingData {
  id: string;
  status: string;
  warmth: ContactWarmth;
  sequence_id?: string;
  sequence_step?: number;
  notes?: string;
  is_enrolled: boolean;
  last_contact_at?: string;
  last_response_at?: string;
  enrollment_status?: string;
  current_step?: number;
}

interface SequencesTabProps {
  tracking: TrackingData | null;
  companyId?: string;
  onEnroll?: () => void;
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  });
}

export function SequencesTab({
  tracking,
  companyId,
  onEnroll,
}: SequencesTabProps) {
  // Check if contact recently responded (within 30 days)
  const hasRecentResponse = tracking?.last_response_at &&
    (Date.now() - new Date(tracking.last_response_at).getTime()) < 30 * 24 * 60 * 60 * 1000;

  const isEnrolled = tracking?.is_enrolled && tracking?.sequence_id;
  const warmth = tracking?.warmth;

  // Active sequence
  if (isEnrolled) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-medium text-primary">Current Sequence</h3>
        </div>

        <Link
          to={companyId ? `/companies/${companyId}?tab=outreach` : '#'}
          className="block bg-surface rounded-lg border border-border p-4 hover:border-accent/50 transition-colors"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Zap className="h-4 w-4 text-accent" />
              <span className="font-medium text-primary">
                Outreach Sequence
              </span>
            </div>
            <Badge variant="success">
              {tracking.enrollment_status === 'draft_pending' ? 'Draft Ready' :
               tracking.enrollment_status === 'awaiting_response' ? 'Awaiting Reply' :
               'Active'}
            </Badge>
          </div>
          <p className="text-xs text-muted mt-2">
            Step {tracking.sequence_step || tracking.current_step || 1} • {tracking.enrollment_status?.replace(/_/g, ' ')}
          </p>
          <div className="flex items-center justify-end mt-2 text-xs text-accent">
            <span>View in company outreach</span>
            <ChevronRight className="h-3 w-3 ml-1" />
          </div>
        </Link>
      </div>
    );
  }

  // Responded success state
  if (hasRecentResponse && (warmth === 'warm' || warmth === 'hot')) {
    return (
      <div className="text-center py-12">
        <div className="bg-success/10 rounded-full w-16 h-16 flex items-center justify-center mx-auto mb-4">
          <MessageCircle className="h-8 w-8 text-success" />
        </div>
        <h3 className="text-lg font-medium text-primary mb-2">Contact responded!</h3>
        <p className="text-secondary text-sm mb-2">
          This contact replied to your outreach and the sequence was completed.
        </p>
        <p className="text-xs text-muted mb-4">
          Last response: {formatDate(tracking.last_response_at!)}
        </p>
        {onEnroll && (
          <Button variant="outline" onClick={onEnroll}>
            <Plus className="h-4 w-4 mr-1" />
            Re-enroll in Sequence
          </Button>
        )}
      </div>
    );
  }

  // Default empty state
  return (
    <div className="text-center py-12">
      <Zap className="h-12 w-12 text-muted mx-auto mb-4" />
      <h3 className="text-lg font-medium text-primary mb-2">Not enrolled in any sequence</h3>
      <p className="text-secondary text-sm mb-4">
        Enroll this contact in a sequence to automate outreach.
      </p>
      {onEnroll && (
        <Button onClick={onEnroll}>
          <Plus className="h-4 w-4 mr-1" />
          Enroll in Sequence
        </Button>
      )}
    </div>
  );
}
