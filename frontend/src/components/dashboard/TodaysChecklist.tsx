/**
 * Today's Tasks section for the dashboard.
 *
 * Uses the unified task system (replaces old checklist):
 * - Server-side completion state (no localStorage)
 * - Shows top 5 pending tasks by priority
 * - Collapsed completed section
 * - Inline add task form
 */

import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Clock, CheckCircle2, Loader2, ChevronDown, ChevronUp, Plus, AlertCircle } from 'lucide-react';
import { useTasks } from '@/hooks/useTasks';
import { TaskItem } from '@/components/tasks/TaskItem';
import { AddTaskForm } from '@/components/tasks/AddTaskForm';
import type { Task } from '@/types/task';

const MAX_VISIBLE_ITEMS = 5;

interface TodaysChecklistProps {
  onTaskAction?: (task: Task) => void;
}

export function TodaysChecklist({ onTaskAction }: TodaysChecklistProps) {
  const { tasks, summary, isLoading, error, refetch, completeTask, reopenTask, updateTask, deleteTask } = useTasks({
    include_completed: true,
  });

  const [isExpanded, setIsExpanded] = useState(true);
  const [showAll, setShowAll] = useState(false);
  const [showCompleted, setShowCompleted] = useState(false);
  const [showAddForm, setShowAddForm] = useState(false);
  const [expandedTaskId, setExpandedTaskId] = useState<string | null>(null);

  // Expose refetch for parent components
  useEffect(() => {
    (window as unknown as { refetchTasks?: () => Promise<void> }).refetchTasks = refetch;
    return () => {
      delete (window as unknown as { refetchTasks?: () => Promise<void> }).refetchTasks;
    };
  }, [refetch]);

  const pendingTasks = tasks.filter((t) => t.status !== 'completed' && t.status !== 'skipped');
  const completedTasks = tasks.filter((t) => t.status === 'completed' || t.status === 'skipped');

  const handleToggle = async (task: Task) => {
    if (task.status === 'completed' || task.status === 'skipped') {
      await reopenTask(task.id);
    } else {
      await completeTask(task.id);
    }
  };

  const hasMoreItems = pendingTasks.length > MAX_VISIBLE_ITEMS;
  const visibleTasks = showAll ? pendingTasks : pendingTasks.slice(0, MAX_VISIBLE_ITEMS);
  const hiddenCount = pendingTasks.length - MAX_VISIBLE_ITEMS;
  const completedCount = summary?.completed ?? completedTasks.length;

  if (isLoading) {
    return (
      <motion.section
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="mb-6"
      >
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 text-muted-foreground" />
            <h2 className="text-sm font-semibold text-foreground">Today's Tasks</h2>
          </div>
          <Loader2 className="w-4 h-4 animate-spin text-muted-foreground" />
        </div>
        <div className="space-y-2">
          {[1, 2, 3].map((i) => (
            <div key={i} className="glass-card p-3 h-16 animate-pulse bg-elevated/50" />
          ))}
        </div>
      </motion.section>
    );
  }

  if (error) {
    return (
      <motion.section
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="mb-6"
      >
        <div className="flex items-center gap-2 mb-3">
          <Clock className="w-4 h-4 text-muted-foreground" />
          <h2 className="text-sm font-semibold text-foreground">Today's Tasks</h2>
        </div>
        <div className="glass-card p-6 flex flex-col items-center justify-center text-center">
          <AlertCircle className="w-8 h-8 text-red-400 mb-2" />
          <p className="text-sm text-muted-foreground">{error}</p>
          <button
            onClick={() => refetch()}
            className="mt-2 text-xs text-accent hover:underline"
          >
            Try again
          </button>
        </div>
      </motion.section>
    );
  }

  if (pendingTasks.length === 0 && completedTasks.length === 0) {
    return (
      <motion.section
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="mb-6"
      >
        <div className="flex items-center gap-2 mb-3">
          <Clock className="w-4 h-4 text-muted-foreground" />
          <h2 className="text-sm font-semibold text-foreground">Today's Tasks</h2>
        </div>
        <div className="glass-card p-6 flex flex-col items-center justify-center text-center">
          <CheckCircle2 className="w-8 h-8 text-success mb-2" />
          <p className="text-sm font-medium text-foreground">You're all caught up!</p>
          <p className="text-xs text-muted-foreground mt-1">No pending tasks</p>
        </div>
        {showAddForm ? (
          <div className="mt-2">
            <AddTaskForm
              onTaskCreated={refetch}
              onCancel={() => setShowAddForm(false)}
            />
          </div>
        ) : (
          <button
            onClick={() => setShowAddForm(true)}
            className="mt-2 w-full py-2 text-xs text-muted-foreground hover:text-foreground transition-colors flex items-center justify-center gap-1 cursor-pointer"
          >
            <Plus className="w-3 h-3" />
            Add task
          </button>
        )}
      </motion.section>
    );
  }

  return (
    <motion.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.1 }}
      className="mb-6"
    >
      {/* Header */}
      <button
        onClick={() => setIsExpanded((prev) => !prev)}
        className="w-full flex items-center justify-between mb-3 group cursor-pointer"
      >
        <div className="flex items-center gap-2">
          <Clock className="w-4 h-4 text-muted-foreground" />
          <h2 className="text-sm font-semibold text-foreground">Today's Tasks</h2>
          <span className="text-xs text-muted-foreground">
            {completedCount}/{(summary?.total ?? tasks.length)} done
          </span>
        </div>
        <div className="flex items-center gap-1">
          {isExpanded ? (
            <ChevronUp className="w-4 h-4 text-muted-foreground group-hover:text-foreground transition-colors" />
          ) : (
            <ChevronDown className="w-4 h-4 text-muted-foreground group-hover:text-foreground transition-colors" />
          )}
        </div>
      </button>

      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            {/* Pending tasks */}
            <div className="space-y-2">
              {visibleTasks.map((task, index) => (
                <TaskItem
                  key={task.id}
                  task={task}
                  onToggle={() => handleToggle(task)}
                  isExpanded={expandedTaskId === task.id}
                  onExpand={() => setExpandedTaskId(prev => prev === task.id ? null : task.id)}
                  onUpdate={updateTask}
                  onDelete={deleteTask}
                  onAction={onTaskAction}
                  index={index}
                />
              ))}
            </div>

            {/* Show more/less */}
            {hasMoreItems && (
              <button
                onClick={() => setShowAll((prev) => !prev)}
                className="w-full mt-2 py-2 text-xs text-muted-foreground hover:text-foreground transition-colors flex items-center justify-center gap-1 cursor-pointer"
              >
                {showAll ? (
                  <>
                    <ChevronUp className="w-3 h-3" />
                    Show less
                  </>
                ) : (
                  <>
                    <ChevronDown className="w-3 h-3" />
                    Show {hiddenCount} more
                  </>
                )}
              </button>
            )}

            {/* Add task */}
            {showAddForm ? (
              <div className="mt-2">
                <AddTaskForm
                  onTaskCreated={refetch}
                  onCancel={() => setShowAddForm(false)}
                />
              </div>
            ) : (
              <button
                onClick={() => setShowAddForm(true)}
                className="w-full mt-2 py-2 text-xs text-muted-foreground hover:text-foreground transition-colors flex items-center justify-center gap-1 cursor-pointer"
              >
                <Plus className="w-3 h-3" />
                Add task
              </button>
            )}

            {/* Completed section */}
            {completedTasks.length > 0 && (
              <div className="mt-3">
                <button
                  onClick={() => setShowCompleted((prev) => !prev)}
                  className="w-full py-2 text-xs text-muted-foreground hover:text-foreground transition-colors flex items-center gap-1 cursor-pointer"
                >
                  {showCompleted ? (
                    <ChevronUp className="w-3 h-3" />
                  ) : (
                    <ChevronDown className="w-3 h-3" />
                  )}
                  Completed ({completedTasks.length})
                </button>
                <AnimatePresence>
                  {showCompleted && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: 'auto' }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ duration: 0.15 }}
                      className="space-y-2 overflow-hidden"
                    >
                      {completedTasks.map((task, index) => (
                        <TaskItem
                          key={task.id}
                          task={task}
                          onToggle={() => handleToggle(task)}
                          isExpanded={expandedTaskId === task.id}
                          onExpand={() => setExpandedTaskId(prev => prev === task.id ? null : task.id)}
                          onUpdate={updateTask}
                          onDelete={deleteTask}
                          index={index}
                        />
                      ))}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.section>
  );
}
