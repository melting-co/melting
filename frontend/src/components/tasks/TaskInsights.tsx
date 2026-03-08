/**
 * Right sidebar insights for the tasks page.
 *
 * Three sections — Overdue, Due Soon, Stale Tasks — all computed
 * client-side from the existing tasks array. Zero API calls.
 */

import { useMemo } from 'react';
import { motion } from 'framer-motion';
import { AlertTriangle, Clock, Hourglass } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Task } from '@/types/task';

// ─── Helpers ─────────────────────────────────────────────────────

function parseDateLocal(dateStr: string): Date {
  const datePart = dateStr.split('T')[0] ?? dateStr;
  const year = parseInt(datePart.substring(0, 4), 10);
  const month = parseInt(datePart.substring(5, 7), 10);
  const day = parseInt(datePart.substring(8, 10), 10);
  return new Date(year, month - 1, day);
}

function todayLocal(): Date {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}

function daysDiff(dateStr: string): number {
  const date = parseDateLocal(dateStr);
  const today = todayLocal();
  return Math.round((date.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
}

function formatRelative(diff: number, dateStr: string): string {
  if (diff < 0) return `${Math.abs(diff)}d overdue`;
  if (diff === 0) return 'Today';
  if (diff === 1) return 'Tomorrow';
  const date = parseDateLocal(dateStr);
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

const MAX_DUE_SOON = 5;
const MAX_STALE = 5;
const DUE_SOON_DAYS = 3;
const STALE_DAYS = 7;

// ─── Component ───────────────────────────────────────────────────

interface TaskInsightsProps {
  tasks: Task[];
  onTaskAction?: (task: Task) => void;
}

export function TaskInsights({ tasks, onTaskAction }: TaskInsightsProps) {
  const pending = useMemo(() => tasks.filter(t => t.status !== 'completed' && t.status !== 'skipped'), [tasks]);

  // Overdue tasks
  const overdue = useMemo(() =>
    pending
      .filter(t => t.due_date && daysDiff(t.due_date) < 0)
      .sort((a, b) => daysDiff(a.due_date!) - daysDiff(b.due_date!)),
    [pending]
  );

  // Due soon (today through DUE_SOON_DAYS, not overdue)
  const dueSoon = useMemo(() =>
    pending
      .filter(t => {
        if (!t.due_date) return false;
        const diff = daysDiff(t.due_date);
        return diff >= 0 && diff <= DUE_SOON_DAYS;
      })
      .sort((a, b) => daysDiff(a.due_date!) - daysDiff(b.due_date!))
      .slice(0, MAX_DUE_SOON),
    [pending]
  );

  // Stale tasks — pending tasks created more than STALE_DAYS ago, oldest first
  const staleTasks = useMemo(() =>
    pending
      .filter(t => {
        if (!t.created_at) return false;
        const age = -daysDiff(t.created_at);
        return age >= STALE_DAYS;
      })
      .sort((a, b) => {
        const ageA = -daysDiff(a.created_at);
        const ageB = -daysDiff(b.created_at);
        return ageB - ageA; // oldest first
      })
      .slice(0, MAX_STALE),
    [pending]
  );

  const hasContent = overdue.length > 0 || dueSoon.length > 0 || staleTasks.length > 0;
  if (!hasContent) return null;

  return (
    <motion.aside
      initial={{ opacity: 0, x: 12 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: 0.15 }}
      className="space-y-4"
    >
      {/* Overdue */}
      {overdue.length > 0 && (
        <div className="glass-card p-3 border-red-500/20">
          <div className="flex items-center gap-1.5 mb-2">
            <AlertTriangle className="w-3.5 h-3.5 text-red-400" />
            <h3 className="text-xs font-semibold text-red-400 uppercase tracking-wide">
              Overdue ({overdue.length})
            </h3>
          </div>
          <div className="space-y-1">
            {overdue.map(task => (
              <button
                key={task.id}
                onClick={() => onTaskAction?.(task)}
                className="w-full text-left px-2 py-1.5 rounded-md hover:bg-elevated/50 transition-colors cursor-pointer"
              >
                <p className="text-xs text-foreground truncate">{task.title}</p>
                <p className="text-[10px] text-red-400">
                  {formatRelative(daysDiff(task.due_date!), task.due_date!)}
                  {task.company_name && ` · ${task.company_name}`}
                </p>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Due Soon */}
      {dueSoon.length > 0 && (
        <div className="glass-card p-3">
          <div className="flex items-center gap-1.5 mb-2">
            <Clock className="w-3.5 h-3.5 text-amber-400" />
            <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
              Due Soon
            </h3>
          </div>
          <div className="space-y-1">
            {dueSoon.map(task => {
              const diff = daysDiff(task.due_date!);
              return (
                <button
                  key={task.id}
                  onClick={() => onTaskAction?.(task)}
                  className="w-full text-left px-2 py-1.5 rounded-md hover:bg-elevated/50 transition-colors cursor-pointer"
                >
                  <p className="text-xs text-foreground truncate">{task.title}</p>
                  <p className={cn(
                    'text-[10px]',
                    diff === 0 ? 'text-amber-400' : 'text-muted-foreground'
                  )}>
                    {formatRelative(diff, task.due_date!)}
                    {task.company_name && ` · ${task.company_name}`}
                  </p>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Stale Tasks */}
      {staleTasks.length > 0 && (
        <div className="glass-card p-3 border-orange-500/20">
          <div className="flex items-center gap-1.5 mb-2">
            <Hourglass className="w-3.5 h-3.5 text-orange-400" />
            <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wide">
              Stale Tasks
            </h3>
          </div>
          <div className="space-y-1">
            {staleTasks.map(task => {
              const age = -daysDiff(task.created_at);
              return (
                <button
                  key={task.id}
                  onClick={() => onTaskAction?.(task)}
                  className="w-full text-left px-2 py-1.5 rounded-md hover:bg-elevated/50 transition-colors cursor-pointer"
                >
                  <p className="text-xs text-foreground truncate">{task.title}</p>
                  <p className="text-[10px] text-orange-400">
                    Created {age}d ago
                    {task.company_name && ` · ${task.company_name}`}
                  </p>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </motion.aside>
  );
}
