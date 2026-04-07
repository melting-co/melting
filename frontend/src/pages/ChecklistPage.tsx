/**
 * Full-page tasks view with sidebars.
 *
 * Three-column layout:
 * - Left: filters (by type, company, priority) — clickable, client-side
 * - Center: task list with grouping, accordion, inline edit
 * - Right: insights (overdue, due soon, stale tasks)
 *
 * All sidebar data computed from the existing useTasks() call.
 * Zero additional API calls.
 */

import { useState, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Clock, CheckCircle2, Loader2, Plus, ChevronDown, ChevronUp, AlertCircle, X } from 'lucide-react';
import { useTasks } from '@/hooks/useTasks';
import { useAuthenticatedFetch, useContactOutreach } from '@/hooks';
import { TaskItem } from '@/components/tasks/TaskItem';
import { AddTaskForm } from '@/components/tasks/AddTaskForm';
import { TaskFilters, isFilterEmpty, filterLabel } from '@/components/tasks/TaskFilters';
import { TaskInsights } from '@/components/tasks/TaskInsights';
import { ApplicationReviewModal } from '@/components/dashboard';
import { JobDetailModal } from '@/components/pipeline';
import { ConversationView } from '@/components/messaging';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Task } from '@/types/task';
import type { TrackedJob, TrackedContact, PendingDraft } from '@/types';
import type { TaskFilter } from '@/components/tasks/TaskFilters';

type GroupBy = 'flat' | 'company' | 'priority' | 'date';

interface ConversationMessage {
  id: string;
  direction: 'sent' | 'received';
  subject: string;
  body: string;
  timestamp: string;
  sequenceStep?: number;
  status?: string;
  isDraft?: boolean;
  channel?: string;
}

function groupTasks(tasks: Task[], groupBy: GroupBy): { label: string; tasks: Task[] }[] {
  if (groupBy === 'flat') {
    return [{ label: '', tasks }];
  }

  const groups = new Map<string, Task[]>();

  for (const task of tasks) {
    let key: string;
    switch (groupBy) {
      case 'company':
        key = task.company_name ?? 'No Company';
        break;
      case 'priority':
        key = task.priority.charAt(0).toUpperCase() + task.priority.slice(1);
        break;
      case 'date': {
        if (!task.due_date) {
          key = 'No Due Date';
        } else {
          key = new Date(task.due_date).toLocaleDateString('en-US', {
            weekday: 'short',
            month: 'short',
            day: 'numeric',
          });
        }
        break;
      }
    }

    if (!groups.has(key)) {
      groups.set(key, []);
    }
    groups.get(key)!.push(task);
  }

  return Array.from(groups.entries()).map(([label, tasks]) => ({ label, tasks }));
}

function applyFilter(tasks: Task[], filter: TaskFilter): Task[] {
  return tasks.filter(t => {
    if (filter.type && t.type !== filter.type) return false;
    if (filter.company && (t.company_name ?? 'No Company') !== filter.company) return false;
    if (filter.priority && t.priority !== filter.priority) return false;
    return true;
  });
}

export function ChecklistPage() {
  const { tasks, summary, isLoading, error, refetch, completeTask, reopenTask, updateTask, deleteTask } = useTasks({
    include_completed: true,
  });
  const authenticatedFetch = useAuthenticatedFetch();

  const [groupBy, setGroupBy] = useState<GroupBy>('flat');
  const [showAddForm, setShowAddForm] = useState(false);
  const [showCompleted, setShowCompleted] = useState(false);
  const [expandedTaskId, setExpandedTaskId] = useState<string | null>(null);
  const [filter, setFilter] = useState<TaskFilter>({});

  // Modal state for task actions
  const [selectedJob, setSelectedJob] = useState<TrackedJob | null>(null);
  const [selectedContact, setSelectedContact] = useState<TrackedContact | null>(null);
  const [selectedReviewItem, setSelectedReviewItem] = useState<Task | null>(null);
  const [contactMessages, setContactMessages] = useState<ConversationMessage[]>([]);
  const [contactDraft, setContactDraft] = useState<PendingDraft | null>(null);
  const [isLoadingModal, setIsLoadingModal] = useState(false);

  const contactOutreach = useContactOutreach(selectedContact?.id ?? '', () => {
    refetch();
  });

  const pendingTasks = tasks.filter((t) => t.status !== 'completed' && t.status !== 'skipped');
  const completedTasks = tasks.filter((t) => t.status === 'completed' || t.status === 'skipped');
  const completedCount = summary?.completed ?? completedTasks.length;
  const totalCount = summary?.total ?? tasks.length;

  // Apply client-side filter
  const filteredTasks = applyFilter(pendingTasks, filter);

  const handleToggle = async (task: Task) => {
    if (task.status === 'completed' || task.status === 'skipped') {
      await reopenTask(task.id);
    } else {
      await completeTask(task.id);
    }
  };

  // Task action handlers — open modals from expanded task panel or sidebar
  const openJobModal = useCallback(
    async (jobId: string) => {
      setIsLoadingModal(true);
      try {
        const response = await authenticatedFetch<{ status: string; data: TrackedJob }>(
          API_ENDPOINTS.TRACKING_JOBS.GET(jobId)
        );
        if (response.status === 'success' && response.data) {
          setSelectedJob(response.data);
        }
      } catch (err) {
        console.error('Failed to fetch job:', err);
      } finally {
        setIsLoadingModal(false);
      }
    },
    [authenticatedFetch]
  );

  const openConversationModal = useCallback(
    async (contactId: string) => {
      setIsLoadingModal(true);
      try {
        const contactResponse = await authenticatedFetch<{ status: string; data: TrackedContact }>(
          API_ENDPOINTS.TRACKING_CONTACTS.GET(contactId)
        );
        if (contactResponse.status === 'success' && contactResponse.data) {
          setSelectedContact(contactResponse.data);
          try {
            const threadsResponse = await authenticatedFetch<{ status: string; data: { messages: ConversationMessage[]; draft: PendingDraft | null } }>(
              API_ENDPOINTS.TRACKING_CONTACTS.THREADS(contactId)
            );
            if (threadsResponse.status === 'success' && threadsResponse.data) {
              setContactMessages(threadsResponse.data.messages ?? []);
              setContactDraft(threadsResponse.data.draft ?? null);
            }
          } catch {
            setContactMessages([]);
            setContactDraft(null);
          }
        }
      } catch (err) {
        console.error('Failed to fetch contact:', err);
      } finally {
        setIsLoadingModal(false);
      }
    },
    [authenticatedFetch]
  );

  const handleTaskAction = useCallback(
    async (task: Task) => {
      switch (task.type) {
        case 'respond':
        case 'email':
          if (task.contact_id) await openConversationModal(task.contact_id);
          break;
        case 'application':
          if (task.job_id) setSelectedReviewItem(task);
          break;
        case 'interview':
          if (task.job_id) await openJobModal(task.job_id);
          break;
      }
    },
    [openJobModal, openConversationModal]
  );

  const handleSendDraft = useCallback(
    async (editedSubject?: string, editedBody?: string, attachResume?: boolean) => {
      await contactOutreach.sendDraft(editedSubject, editedBody, attachResume);
      setSelectedContact(null);
      setContactMessages([]);
      setContactDraft(null);
    },
    [contactOutreach]
  );

  const handleSkip = useCallback(async () => {
    await contactOutreach.skipContact();
    setSelectedContact(null);
  }, [contactOutreach]);

  const handlePause = useCallback(async () => {
    await contactOutreach.pauseSequence();
    setSelectedContact(null);
  }, [contactOutreach]);

  const handleSaveDraft = useCallback(
    async (subject: string, body: string) => {
      await contactOutreach.saveDraft({ subject, body });
      if (selectedContact) {
        try {
          const threadsResponse = await authenticatedFetch<{ status: string; data: { messages: ConversationMessage[]; draft: PendingDraft | null } }>(
            API_ENDPOINTS.TRACKING_CONTACTS.THREADS(selectedContact.id)
          );
          if (threadsResponse.status === 'success' && threadsResponse.data) {
            setContactDraft(threadsResponse.data.draft ?? null);
          }
        } catch {
          // Ignore error
        }
      }
    },
    [contactOutreach, selectedContact, authenticatedFetch]
  );

  const grouped = groupTasks(filteredTasks, groupBy);
  const hasActiveFilter = !isFilterEmpty(filter);

  if (isLoading) {
    return (
      <div className="max-w-7xl mx-auto px-6 py-8">
        <div className="flex items-center gap-3 mb-6">
          <Clock className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">Tasks</h1>
          <Loader2 className="w-5 h-5 animate-spin text-muted-foreground ml-auto" />
        </div>
        <div className="space-y-3">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="glass-card p-4 h-20 animate-pulse bg-elevated/50" />
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-7xl mx-auto px-6 py-8">
        <div className="flex items-center gap-3 mb-6">
          <Clock className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">Tasks</h1>
        </div>
        <div className="glass-card p-12 flex flex-col items-center justify-center text-center">
          <AlertCircle className="w-12 h-12 text-red-500 mb-4" />
          <p className="text-sm text-muted-foreground">{error}</p>
          <button
            onClick={() => refetch()}
            className="mt-3 text-sm text-accent hover:underline"
          >
            Try again
          </button>
        </div>
      </div>
    );
  }

  if (pendingTasks.length === 0 && completedTasks.length === 0) {
    return (
      <div className="max-w-7xl mx-auto px-6 py-8">
        <div className="flex items-center gap-3 mb-6">
          <Clock className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">Tasks</h1>
        </div>
        <div className="glass-card p-12 flex flex-col items-center justify-center text-center">
          <CheckCircle2 className="w-12 h-12 text-success mb-4" />
          <p className="text-lg font-medium text-foreground">You're all caught up!</p>
          <p className="text-sm text-muted-foreground mt-2">
            No pending tasks. Check back later or add more companies to track.
          </p>
        </div>
        {showAddForm ? (
          <div className="mt-4">
            <AddTaskForm
              onTaskCreated={refetch}
              onCancel={() => setShowAddForm(false)}
            />
          </div>
        ) : (
          <button
            onClick={() => setShowAddForm(true)}
            className="mt-4 w-full py-2 text-sm text-muted-foreground hover:text-foreground transition-colors flex items-center justify-center gap-1 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            Add task
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-6 py-8">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center gap-3 mb-6"
      >
        <Clock className="w-5 h-5 text-muted-foreground" />
        <h1 className="text-xl font-semibold text-foreground">Tasks</h1>
        <span className="text-sm text-muted-foreground ml-2">
          {completedCount}/{totalCount} done
        </span>

        {/* Grouping dropdown */}
        <select
          value={groupBy}
          onChange={(e) => setGroupBy(e.target.value as GroupBy)}
          className="ml-auto bg-transparent text-xs text-muted-foreground border border-border rounded-md px-2 py-1 outline-none focus:border-accent/40"
        >
          <option value="flat">Flat</option>
          <option value="company">By Company</option>
          <option value="priority">By Priority</option>
          <option value="date">By Date</option>
        </select>
      </motion.div>

      {/* 3-column layout */}
      <div className="grid grid-cols-1 lg:grid-cols-[240px_1fr_260px] gap-6">
        {/* Left sidebar — Filters */}
        <div className="hidden lg:block">
          <div className="sticky top-20">
            <TaskFilters
              tasks={tasks}
              activeFilter={filter}
              onFilterChange={setFilter}
            />
          </div>
        </div>

        {/* Center — Task list */}
        <div>
          {/* Active filter chip */}
          {hasActiveFilter && (
            <div className="flex items-center gap-2 mb-3">
              <span className="text-xs text-muted-foreground">Filtered:</span>
              <button
                onClick={() => setFilter({})}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-accent/20 text-accent text-xs hover:bg-accent/30 transition-colors"
              >
                {filterLabel(filter)}
                <X className="w-3 h-3" />
              </button>
              <span className="text-xs text-muted-foreground">
                {filteredTasks.length} of {pendingTasks.length} tasks
              </span>
            </div>
          )}

          {/* Task groups */}
          <div className="space-y-6">
            {grouped.map((group) => (
              <div key={group.label || 'flat'}>
                {group.label && (
                  <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">
                    {group.label}
                  </h3>
                )}
                <div className="space-y-3">
                  {group.tasks.map((task, index) => (
                    <TaskItem
                      key={task.id}
                      task={task}
                      onToggle={() => handleToggle(task)}
                      isExpanded={expandedTaskId === task.id}
                      onExpand={() => setExpandedTaskId(prev => prev === task.id ? null : task.id)}
                      onUpdate={updateTask}
                      onDelete={deleteTask}
                      onAction={handleTaskAction}
                      index={index}
                    />
                  ))}
                </div>
              </div>
            ))}

            {/* No results for filter */}
            {hasActiveFilter && filteredTasks.length === 0 && (
              <div className="glass-card p-8 text-center">
                <p className="text-sm text-muted-foreground">No tasks match this filter</p>
                <button
                  onClick={() => setFilter({})}
                  className="mt-2 text-xs text-accent hover:underline"
                >
                  Clear filter
                </button>
              </div>
            )}
          </div>

          {/* Add task */}
          {showAddForm ? (
            <div className="mt-4">
              <AddTaskForm
                onTaskCreated={refetch}
                onCancel={() => setShowAddForm(false)}
              />
            </div>
          ) : (
            <button
              onClick={() => setShowAddForm(true)}
              className="mt-4 w-full py-2 text-sm text-muted-foreground hover:text-foreground transition-colors flex items-center justify-center gap-1 cursor-pointer"
            >
              <Plus className="w-4 h-4" />
              Add task
            </button>
          )}

          {/* Completed section */}
          {completedTasks.length > 0 && (
            <div className="mt-6">
              <button
                onClick={() => setShowCompleted((prev) => !prev)}
                className="w-full py-2 text-sm text-muted-foreground hover:text-foreground transition-colors flex items-center gap-1 cursor-pointer"
              >
                {showCompleted ? (
                  <ChevronUp className="w-4 h-4" />
                ) : (
                  <ChevronDown className="w-4 h-4" />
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
                    className="space-y-3 overflow-hidden"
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
                        onAction={handleTaskAction}
                        index={index}
                      />
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}
        </div>

        {/* Right sidebar — Insights */}
        <div className="hidden lg:block">
          <div className="sticky top-20">
            <TaskInsights
              tasks={tasks}
              onTaskAction={handleTaskAction}
            />
          </div>
        </div>
      </div>

      {/* Job Detail Modal */}
      <JobDetailModal
        job={selectedJob}
        open={!!selectedJob}
        onClose={() => setSelectedJob(null)}
      />

      {/* Application Review Modal */}
      <ApplicationReviewModal
        open={!!selectedReviewItem}
        onClose={() => setSelectedReviewItem(null)}
        item={selectedReviewItem}
      />

      {/* Conversation Modal */}
      <ConversationView
        open={!!selectedContact}
        onClose={() => {
          setSelectedContact(null);
          setContactMessages([]);
          setContactDraft(null);
        }}
        contact={selectedContact}
        messages={contactMessages}
        pendingDraft={contactDraft}
        onSendDraft={handleSendDraft}
        onSaveDraft={handleSaveDraft}
        onSkip={handleSkip}
        onPause={handlePause}
        isSending={contactOutreach.isSending}
        isSaving={contactOutreach.isSavingDraft}
        isSkipping={contactOutreach.isUpdatingSequence}
        isPausing={contactOutreach.isUpdatingSequence}
        error={contactOutreach.error}
      />

      {/* Loading overlay for modal fetches */}
      {isLoadingModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <Loader2 className="h-8 w-8 animate-spin text-white" />
        </div>
      )}
    </div>
  );
}
