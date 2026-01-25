import { useNavigate } from 'react-router-dom';
import { FileText, MessageSquare, Calendar } from 'lucide-react';
import { cn } from '@/lib/utils';

interface ActionBarProps {
  draftsReady: number;
  repliesPending: number;
  deadlinesSoon: number;
}

interface ActionItemProps {
  icon: React.ElementType;
  count: number;
  label: string;
  onClick?: () => void;
  variant: 'accent' | 'success' | 'warning';
}

function ActionItem({ icon: Icon, count, label, onClick, variant }: ActionItemProps) {
  if (count === 0) return null;

  const variantStyles = {
    accent: 'bg-accent/10 text-accent hover:bg-accent/20',
    success: 'bg-success/10 text-success hover:bg-success/20',
    warning: 'bg-warning/10 text-warning hover:bg-warning/20',
  };

  return (
    <button
      onClick={onClick}
      className={cn(
        'flex items-center gap-2 px-3 py-2 rounded-md text-sm font-medium transition-colors',
        variantStyles[variant]
      )}
    >
      <Icon className="h-4 w-4" />
      <span>{count} {label}</span>
    </button>
  );
}

export function ActionBar({ draftsReady, repliesPending, deadlinesSoon }: ActionBarProps) {
  const navigate = useNavigate();
  const totalActions = draftsReady + repliesPending + deadlinesSoon;

  if (totalActions === 0) return null;

  return (
    <div className="rounded-lg border border-border bg-surface px-4 py-3">
      <div className="flex items-center gap-2">
        <span className="text-xs font-medium text-secondary uppercase tracking-wide mr-2">
          Action Needed
        </span>
        <div className="flex items-center gap-2">
          <ActionItem
            icon={FileText}
            count={draftsReady}
            label={draftsReady === 1 ? 'draft ready' : 'drafts ready'}
            onClick={() => navigate('/outreach')}
            variant="accent"
          />
          <ActionItem
            icon={MessageSquare}
            count={repliesPending}
            label={repliesPending === 1 ? 'reply to review' : 'replies to review'}
            onClick={() => navigate('/outreach')}
            variant="success"
          />
          <ActionItem
            icon={Calendar}
            count={deadlinesSoon}
            label={deadlinesSoon === 1 ? 'deadline soon' : 'deadlines soon'}
            onClick={() => navigate('/pipeline')}
            variant="warning"
          />
        </div>
      </div>
    </div>
  );
}
