/**
 * Task types matching the backend API response.
 */

export type TaskType = 'interview' | 'application' | 'email' | 'respond' | 'misc';
export type TaskStatus = 'pending' | 'in_progress' | 'completed' | 'skipped';
export type TaskPriority = 'high' | 'medium' | 'low';

export interface Task {
  id: string;
  user_id: string;
  title: string;
  description: string | null;
  type: TaskType;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  company_id: string | null;
  job_id: string | null;
  contact_id: string | null;
  source_id: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  company_name?: string;
  contact_name?: string;
}

export interface TaskSummary {
  total: number;
  completed: number;
  by_type: Record<string, number>;
}

export interface TasksResponse {
  tasks: Task[];
  summary: TaskSummary;
}
