import { CheckSquare } from 'lucide-react';
import { cn } from '@/lib/utils';
import { EntityListCard } from './EntityListCard';

interface TaskItem {
  title: string;
  type?: string;
  status?: string;
  due_date?: string;
}

interface TaskResultCardProps {
  label: string;
  items: TaskItem[];
}

function statusColor(status: string): string {
  switch (status.toLowerCase()) {
    case 'completed':
    case 'done':
      return 'bg-green-500/15 text-green-700 dark:text-green-400';
    case 'in_progress':
    case 'in progress':
    case 'active':
      return 'bg-blue-500/15 text-blue-700 dark:text-blue-400';
    case 'overdue':
      return 'bg-red-500/15 text-red-700 dark:text-red-400';
    case 'pending':
    default:
      return 'bg-elevated text-muted-foreground';
  }
}

export function TaskResultCard({ label, items }: TaskResultCardProps) {
  return (
    <EntityListCard<TaskItem>
      label={label}
      items={items}
      icon={CheckSquare}
      renderCompact={(item) => item.title}
      renderExpanded={(item) => (
        <div className="space-y-1.5">
          <p className="text-sm font-medium">{item.title}</p>
          <div className="flex items-center gap-2 flex-wrap">
            {item.type && (
              <span className="inline-flex items-center rounded-full bg-elevated px-2 py-0.5 text-xs text-muted-foreground">
                {item.type}
              </span>
            )}
            {item.status && (
              <span
                className={cn(
                  'inline-flex items-center rounded-full px-2 py-0.5 text-xs',
                  statusColor(item.status)
                )}
              >
                {item.status}
              </span>
            )}
          </div>
          {item.due_date && (
            <p className="text-xs text-muted-foreground">Due: {item.due_date}</p>
          )}
        </div>
      )}
    />
  );
}
