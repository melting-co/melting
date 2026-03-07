/**
 * Query hook for fetching tasks from the unified task system.
 *
 * Replaces useChecklist — tasks are now persistent in the database
 * instead of aggregated on-the-fly. Completion state is server-side.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import type { Task, TaskSummary, TasksResponse } from '@/types/task';

interface ApiResponse {
  status: 'success' | 'failed';
  data?: TasksResponse;
  message?: string;
}

interface UseTasksOptions {
  status?: string;
  type?: string;
  priority?: string;
  company_id?: string;
  job_id?: string;
  contact_id?: string;
  include_completed?: boolean;
  sort_by?: string;
}

interface UseTasksResult {
  tasks: Task[];
  summary: TaskSummary | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  completeTask: (taskId: string) => Promise<boolean>;
  reopenTask: (taskId: string) => Promise<boolean>;
  deleteTask: (taskId: string) => Promise<boolean>;
  updateTask: (taskId: string, updates: Partial<Pick<Task, 'title' | 'description' | 'priority' | 'due_date'>>) => Promise<boolean>;
}

export function useTasks(options: UseTasksOptions = {}): UseTasksResult {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [summary, setSummary] = useState<TaskSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTasks = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const params = new URLSearchParams();
      if (options.status) params.set('status', options.status);
      if (options.type) params.set('type', options.type);
      if (options.priority) params.set('priority', options.priority);
      if (options.company_id) params.set('company_id', options.company_id);
      if (options.job_id) params.set('job_id', options.job_id);
      if (options.contact_id) params.set('contact_id', options.contact_id);
      if (options.include_completed) params.set('include_completed', 'true');
      if (options.sort_by) params.set('sort_by', options.sort_by);

      const queryString = params.toString();
      const url = `/api/tasks${queryString ? `?${queryString}` : ''}`;

      const response = await authenticatedFetch<ApiResponse>(url);

      if (response.status === 'success' && response.data) {
        setTasks(response.data.tasks);
        setSummary(response.data.summary);
      } else {
        setError(response.message ?? 'Failed to fetch tasks');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch tasks';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, options.status, options.type, options.priority, options.company_id, options.job_id, options.contact_id, options.include_completed, options.sort_by]);

  useEffect(() => {
    fetchTasks();

    const interval = setInterval(fetchTasks, 300000);
    return () => clearInterval(interval);
  }, [fetchTasks]);

  const completeTask = useCallback(async (taskId: string): Promise<boolean> => {
    // Optimistic update
    setTasks(prev => prev.map(t => t.id === taskId ? { ...t, status: 'completed' as const } : t));
    try {
      await authenticatedFetch(`/api/tasks/${taskId}`, {
        method: 'PATCH',
        body: { status: 'completed' },
      });
      await fetchTasks();
      return true;
    } catch {
      await fetchTasks(); // revert on failure
      return false;
    }
  }, [authenticatedFetch, fetchTasks]);

  const reopenTask = useCallback(async (taskId: string): Promise<boolean> => {
    // Optimistic update
    setTasks(prev => prev.map(t => t.id === taskId ? { ...t, status: 'pending' as const } : t));
    try {
      await authenticatedFetch(`/api/tasks/${taskId}`, {
        method: 'PATCH',
        body: { status: 'pending' },
      });
      await fetchTasks();
      return true;
    } catch {
      await fetchTasks(); // revert on failure
      return false;
    }
  }, [authenticatedFetch, fetchTasks]);

  const updateTask = useCallback(async (taskId: string, updates: Partial<Pick<Task, 'title' | 'description' | 'priority' | 'due_date'>>): Promise<boolean> => {
    setTasks(prev => prev.map(t => t.id === taskId ? { ...t, ...updates } : t));
    try {
      await authenticatedFetch(`/api/tasks/${taskId}`, {
        method: 'PATCH',
        body: updates,
      });
      await fetchTasks();
      return true;
    } catch {
      await fetchTasks();
      return false;
    }
  }, [authenticatedFetch, fetchTasks]);

  const deleteTask = useCallback(async (taskId: string): Promise<boolean> => {
    // Optimistic update
    setTasks(prev => prev.filter(t => t.id !== taskId));
    try {
      await authenticatedFetch(`/api/tasks/${taskId}`, {
        method: 'DELETE',
      });
      await fetchTasks();
      return true;
    } catch {
      await fetchTasks(); // revert on failure
      return false;
    }
  }, [authenticatedFetch, fetchTasks]);

  return {
    tasks,
    summary,
    isLoading,
    error,
    refetch: fetchTasks,
    completeTask,
    reopenTask,
    deleteTask,
    updateTask,
  };
}
