/**
 * Individual task item component with inline expansion.
 *
 * Displays a task with:
 * - Checkbox for marking complete (server-side via PATCH)
 * - Priority dot (red/yellow/gray)
 * - Title with type badge
 * - Second-line context (company, due date)
 * - Type-specific icon
 *
 * Expanded state (accordion — one at a time):
 * - Description (editable for misc, read-only for system)
 * - Priority picker
 * - Due date input
 * - Title editing (misc only)
 * - Delete button (misc only)
 */

import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Circle,
  CheckCircle2,
  MessageSquare,
  Calendar,
  Eye,
  Send,
  ListTodo,
  Trash2,
  LucideIcon,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Task, TaskType, TaskPriority } from '@/types/task';

interface TypeConfig {
  icon: LucideIcon;
  tagColor: string;
  tagBg: string;
  label: string;
}

const typeConfigs: Record<TaskType, TypeConfig> = {
  respond: {
    icon: MessageSquare,
    tagColor: 'text-amber-600',
    tagBg: 'bg-amber-500/20',
    label: 'Respond',
  },
  interview: {
    icon: Calendar,
    tagColor: 'text-violet-600',
    tagBg: 'bg-violet-500/20',
    label: 'Interview',
  },
  application: {
    icon: Eye,
    tagColor: 'text-emerald-600',
    tagBg: 'bg-emerald-500/20',
    label: 'Apply',
  },
  email: {
    icon: Send,
    tagColor: 'text-accent',
    tagBg: 'bg-accent/20',
    label: 'Email',
  },
  misc: {
    icon: ListTodo,
    tagColor: 'text-slate-500',
    tagBg: 'bg-slate-500/20',
    label: 'Task',
  },
};

const priorityDots: Record<TaskPriority, string> = {
  high: 'bg-red-400',
  medium: 'bg-yellow-400',
  low: 'bg-gray-400',
};

const priorities: { value: TaskPriority; label: string; dot: string }[] = [
  { value: 'high', label: 'High', dot: 'bg-red-400' },
  { value: 'medium', label: 'Med', dot: 'bg-yellow-400' },
  { value: 'low', label: 'Low', dot: 'bg-gray-400' },
];

function formatDueDate(dateStr: string): string {
  // Parse as local midnight to avoid timezone-related off-by-one errors
  const datePart = dateStr.split('T')[0] ?? dateStr;
  const year = parseInt(datePart.substring(0, 4), 10);
  const month = parseInt(datePart.substring(5, 7), 10);
  const day = parseInt(datePart.substring(8, 10), 10);
  const date = new Date(year, month - 1, day);
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const diffMs = date.getTime() - today.getTime();
  const diffDays = Math.round(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays < 0) return 'Overdue';
  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Tomorrow';
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

const actionLabels: Partial<Record<TaskType, string>> = {
  application: 'Review Application',
  interview: 'View Job',
  respond: 'View Conversation',
  email: 'View Conversation',
};

interface TaskItemProps {
  task: Task;
  onToggle: () => void;
  isExpanded: boolean;
  onExpand: () => void;
  onUpdate: (taskId: string, updates: Partial<Pick<Task, 'title' | 'description' | 'priority' | 'due_date'>>) => Promise<boolean>;
  onDelete?: (taskId: string) => Promise<boolean>;
  onAction?: (task: Task) => void;
  index?: number;
}

export function TaskItem({ task, onToggle, isExpanded, onExpand, onUpdate, onDelete, onAction, index = 0 }: TaskItemProps) {
  const config = typeConfigs[task.type];
  const Icon = config.icon;
  const isCompleted = task.status === 'completed' || task.status === 'skipped';
  const isMisc = task.type === 'misc';

  // Local edit state
  const [editTitle, setEditTitle] = useState(task.title);
  const [editDescription, setEditDescription] = useState(task.description ?? '');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const titleRef = useRef<HTMLInputElement>(null);
  const descRef = useRef<HTMLTextAreaElement>(null);

  // Sync local state when task changes
  useEffect(() => {
    setEditTitle(task.title);
    setEditDescription(task.description ?? '');
  }, [task.title, task.description]);

  // Reset confirm delete when collapsing
  useEffect(() => {
    if (!isExpanded) setConfirmDelete(false);
  }, [isExpanded]);

  const handleTitleBlur = () => {
    const trimmed = editTitle.trim();
    if (trimmed && trimmed !== task.title) {
      onUpdate(task.id, { title: trimmed });
    } else {
      setEditTitle(task.title);
    }
  };

  const handleDescriptionBlur = () => {
    const trimmed = editDescription.trim();
    if (trimmed !== (task.description ?? '')) {
      onUpdate(task.id, { description: trimmed || null });
    }
  };

  const handlePriorityChange = (priority: TaskPriority) => {
    if (priority !== task.priority) {
      onUpdate(task.id, { priority });
    }
  };

  const handleDueDateChange = (value: string) => {
    onUpdate(task.id, { due_date: value || null });
  };

  const handleDelete = async () => {
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    if (onDelete) {
      await onDelete(task.id);
    }
  };

  // Parse due_date to input value format (YYYY-MM-DD)
  const dueDateValue = task.due_date ? (task.due_date.split('T')[0] ?? '') : '';

  return (
    <div>
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: index * 0.03 }}
        className={cn(
          'glass-card p-3 flex items-center gap-3 transition-all group cursor-pointer hover:border-accent/20',
          isCompleted && 'opacity-50',
          isExpanded && 'border-accent/20'
        )}
        onClick={onExpand}
      >
        {/* Checkbox */}
        <button
          onClick={(e) => {
            e.stopPropagation();
            onToggle();
          }}
          className="shrink-0 p-0.5 rounded-full hover:bg-elevated transition-colors"
          aria-label={isCompleted ? 'Reopen task' : 'Complete task'}
        >
          {isCompleted ? (
            <CheckCircle2 className="w-5 h-5 text-success" />
          ) : (
            <Circle className="w-5 h-5 text-muted-foreground" />
          )}
        </button>

        {/* Priority dot */}
        <div
          className={cn('shrink-0 w-2 h-2 rounded-full', priorityDots[task.priority])}
          title={`${task.priority} priority`}
        />

        {/* Content */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-0.5">
            <span
              className={cn(
                'text-sm font-medium text-foreground truncate',
                isCompleted && 'line-through'
              )}
            >
              {task.title}
            </span>
            <span
              className={cn(
                'text-[10px] px-1.5 py-0.5 rounded-md font-medium uppercase tracking-wide',
                config.tagBg,
                config.tagColor
              )}
            >
              {config.label}
            </span>
          </div>
          <p className="text-xs text-muted-foreground truncate">
            {task.company_name && task.company_name}
            {task.contact_name && (task.company_name ? ` — ${task.contact_name}` : task.contact_name)}
            {task.due_date && (
              <span className={cn(
                'ml-1',
                formatDueDate(task.due_date) === 'Overdue' && task.status === 'pending' && 'text-red-500'
              )}>
                {(task.company_name || task.contact_name) ? ' · ' : ''}
                {formatDueDate(task.due_date)}
              </span>
            )}
            {!task.company_name && !task.contact_name && !task.due_date && task.description && task.description}
          </p>
        </div>

        {/* Type icon */}
        <div className="shrink-0 w-8 h-8 rounded-lg bg-elevated flex items-center justify-center">
          <Icon className={cn('w-4 h-4', config.tagColor)} />
        </div>
      </motion.div>

      {/* Expanded panel */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.15 }}
            className="overflow-hidden"
          >
            <div className="glass-card border-t-0 rounded-t-none p-4 space-y-3">
              {/* Title (editable for misc only) */}
              {isMisc ? (
                <input
                  ref={titleRef}
                  type="text"
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  onBlur={handleTitleBlur}
                  onClick={(e) => e.stopPropagation()}
                  className="w-full bg-transparent text-sm font-medium text-foreground border-b border-border/50 pb-1 outline-none focus:border-accent/40"
                  placeholder="Task title"
                />
              ) : (
                <p className="text-sm font-medium text-foreground border-b border-border/50 pb-1">
                  {task.title}
                </p>
              )}

              {/* Description */}
              {isMisc ? (
                <textarea
                  ref={descRef}
                  value={editDescription}
                  onChange={(e) => setEditDescription(e.target.value)}
                  onBlur={handleDescriptionBlur}
                  onClick={(e) => e.stopPropagation()}
                  className="w-full bg-transparent text-xs text-muted-foreground border border-transparent rounded-md p-2 outline-none focus:border-border/60 resize-none min-h-[60px]"
                  placeholder="Add a description..."
                  rows={3}
                />
              ) : task.description ? (
                <p className="text-xs text-muted-foreground">{task.description}</p>
              ) : null}

              {/* Priority + Due date row */}
              <div className="flex items-center gap-4 flex-wrap">
                {/* Priority picker */}
                <div className="flex items-center gap-1">
                  {priorities.map((p) => (
                    <button
                      key={p.value}
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handlePriorityChange(p.value);
                      }}
                      className={cn(
                        'flex items-center gap-1 px-2 py-1 rounded-md text-xs transition-colors',
                        task.priority === p.value
                          ? 'bg-elevated text-foreground'
                          : 'text-muted-foreground hover:text-foreground'
                      )}
                    >
                      <div className={cn('w-1.5 h-1.5 rounded-full', p.dot)} />
                      {p.label}
                    </button>
                  ))}
                </div>

                {/* Due date */}
                <input
                  type="date"
                  value={dueDateValue}
                  onChange={(e) => {
                    e.stopPropagation();
                    handleDueDateChange(e.target.value);
                  }}
                  onClick={(e) => e.stopPropagation()}
                  className="bg-transparent text-xs text-muted-foreground border border-transparent rounded-md px-2 py-1 outline-none focus:border-border/60"
                />
              </div>

              {/* Action button for system tasks */}
              {!isMisc && onAction && actionLabels[task.type] && (
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onAction(task);
                  }}
                  className="text-xs text-accent hover:underline"
                >
                  {actionLabels[task.type]}
                </button>
              )}

              {/* Delete for misc tasks */}
              {isMisc && onDelete && (
                <div className="flex justify-end pt-1">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete();
                    }}
                    className={cn(
                      'flex items-center gap-1 text-xs px-2 py-1 rounded-md transition-colors',
                      confirmDelete
                        ? 'bg-red-500/20 text-red-500'
                        : 'text-muted-foreground hover:text-red-500'
                    )}
                  >
                    <Trash2 className="w-3 h-3" />
                    {confirmDelete ? 'Confirm delete' : 'Delete'}
                  </button>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
