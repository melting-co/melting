/**
 * Inline form for creating misc tasks.
 *
 * Fields: title (required), priority radio, due date, company dropdown.
 */

import { useState, FormEvent } from 'react';
import { Plus, X, Loader2 } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useAuthenticatedFetch, useTrackedCompanies } from '@/hooks';
import type { TaskPriority } from '@/types/task';

interface AddTaskFormProps {
  onTaskCreated: () => void;
  onCancel?: () => void;
}

const priorities: { value: TaskPriority; label: string; dot: string }[] = [
  { value: 'high', label: 'High', dot: 'bg-red-400' },
  { value: 'medium', label: 'Med', dot: 'bg-yellow-400' },
  { value: 'low', label: 'Low', dot: 'bg-gray-400' },
];

export function AddTaskForm({ onTaskCreated, onCancel }: AddTaskFormProps) {
  const [title, setTitle] = useState('');
  const [priority, setPriority] = useState<TaskPriority>('medium');
  const [dueDate, setDueDate] = useState('');
  const [companyId, setCompanyId] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const authenticatedFetch = useAuthenticatedFetch();
  const { companies } = useTrackedCompanies();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim() || isSubmitting) return;

    setIsSubmitting(true);
    try {
      await authenticatedFetch('/api/tasks', {
        method: 'POST',
        body: {
          title: title.trim(),
          priority,
          due_date: dueDate || undefined,
          company_id: companyId || undefined,
        },
      });
      setTitle('');
      setPriority('medium');
      setDueDate('');
      setCompanyId('');
      onTaskCreated();
    } catch {
      // authenticatedFetch handles error toasts
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="glass-card p-3 space-y-3">
      {/* Title input */}
      <div className="flex items-center gap-2">
        <Plus className="w-4 h-4 text-muted-foreground shrink-0" />
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Add a task..."
          className="flex-1 bg-transparent text-sm text-foreground placeholder:text-muted-foreground outline-none"
          autoFocus
        />
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="p-1 text-muted-foreground hover:text-foreground transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* Options row */}
      <div className="flex items-center gap-3 flex-wrap">
        {/* Priority radio */}
        <div className="flex items-center gap-1">
          {priorities.map((p) => (
            <button
              key={p.value}
              type="button"
              onClick={() => setPriority(p.value)}
              className={cn(
                'flex items-center gap-1 px-2 py-1 rounded-md text-xs transition-colors',
                priority === p.value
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
          value={dueDate}
          onChange={(e) => setDueDate(e.target.value)}
          className="bg-transparent text-xs text-muted-foreground border border-border rounded-md px-2 py-1 outline-none focus:border-accent/40"
        />

        {/* Company dropdown */}
        {companies.length > 0 && (
          <select
            value={companyId}
            onChange={(e) => setCompanyId(e.target.value)}
            className="bg-transparent text-xs text-muted-foreground border border-border rounded-md px-2 py-1 outline-none focus:border-accent/40"
          >
            <option value="">No company</option>
            {companies.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        )}

        {/* Submit */}
        <button
          type="submit"
          disabled={!title.trim() || isSubmitting}
          className={cn(
            'ml-auto px-3 py-1 rounded-md text-xs font-medium transition-colors',
            title.trim()
              ? 'bg-accent text-white hover:bg-accent/90'
              : 'bg-elevated text-muted-foreground cursor-not-allowed'
          )}
        >
          {isSubmitting ? (
            <Loader2 className="w-3 h-3 animate-spin" />
          ) : (
            'Add'
          )}
        </button>
      </div>
    </form>
  );
}
