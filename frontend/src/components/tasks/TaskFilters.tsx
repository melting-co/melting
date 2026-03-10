/**
 * Left sidebar filters for the tasks page.
 *
 * Three sections — By Type, By Company, By Priority — each showing
 * counts computed from the unfiltered pending tasks. Clicking a row
 * sets a filter; clicking it again clears it. Only one filter active
 * at a time (clicking a different category clears the previous).
 *
 * All data is computed client-side from the existing tasks array.
 * Zero API calls.
 */

import { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import {
  MessageSquare,
  Calendar,
  Eye,
  Send,
  ListTodo,
  Search,
  ChevronDown,
  ChevronUp,
  LucideIcon,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import type { Task, TaskType, TaskPriority } from '@/types/task';

// ─── Filter State ────────────────────────────────────────────────

export interface TaskFilter {
  type?: TaskType;
  company?: string;
  priority?: TaskPriority;
}

export function isFilterEmpty(filter: TaskFilter): boolean {
  return !filter.type && !filter.company && !filter.priority;
}

export function filterLabel(filter: TaskFilter): string {
  if (filter.type) return typeLabels[filter.type];
  if (filter.company) return filter.company;
  if (filter.priority) return filter.priority.charAt(0).toUpperCase() + filter.priority.slice(1) + ' priority';
  return '';
}

// ─── Config ──────────────────────────────────────────────────────

const typeLabels: Record<TaskType, string> = {
  respond: 'Respond',
  interview: 'Interview',
  application: 'Apply',
  email: 'Email',
  misc: 'Task',
};

const typeIcons: Record<TaskType, LucideIcon> = {
  respond: MessageSquare,
  interview: Calendar,
  application: Eye,
  email: Send,
  misc: ListTodo,
};

const typeColors: Record<TaskType, string> = {
  respond: 'text-amber-600',
  interview: 'text-violet-600',
  application: 'text-emerald-600',
  email: 'text-accent',
  misc: 'text-slate-500',
};

const priorityConfig: { value: TaskPriority; label: string; dot: string }[] = [
  { value: 'high', label: 'High', dot: 'bg-red-400' },
  { value: 'medium', label: 'Medium', dot: 'bg-yellow-400' },
  { value: 'low', label: 'Low', dot: 'bg-gray-400' },
];

const MAX_COMPANIES = 5;

// ─── Component ───────────────────────────────────────────────────

interface TaskFiltersProps {
  tasks: Task[];
  activeFilter: TaskFilter;
  onFilterChange: (filter: TaskFilter) => void;
}

export function TaskFilters({ tasks, activeFilter, onFilterChange }: TaskFiltersProps) {
  const pending = useMemo(() => tasks.filter(t => t.status !== 'completed' && t.status !== 'skipped'), [tasks]);

  // By type
  const typeCounts = useMemo(() => {
    const counts: Partial<Record<TaskType, number>> = {};
    for (const t of pending) {
      counts[t.type] = (counts[t.type] ?? 0) + 1;
    }
    return counts;
  }, [pending]);

  // By company
  const companyCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const t of pending) {
      const name = t.company_name ?? 'No Company';
      counts.set(name, (counts.get(name) ?? 0) + 1);
    }
    return Array.from(counts.entries())
      .sort((a, b) => b[1] - a[1]);
  }, [pending]);

  // By priority
  const priorityCounts = useMemo(() => {
    const counts: Partial<Record<TaskPriority, number>> = {};
    for (const t of pending) {
      counts[t.priority] = (counts[t.priority] ?? 0) + 1;
    }
    return counts;
  }, [pending]);

  const [companySearch, setCompanySearch] = useState('');
  const [showAllCompanies, setShowAllCompanies] = useState(false);

  // Filter companies by search, then paginate
  const filteredCompanies = useMemo(() => {
    if (!companySearch.trim()) return companyCounts;
    const query = companySearch.toLowerCase();
    return companyCounts.filter(([name]) => name.toLowerCase().includes(query));
  }, [companyCounts, companySearch]);

  const visibleCompanies = showAllCompanies || companySearch.trim()
    ? filteredCompanies
    : filteredCompanies.slice(0, MAX_COMPANIES);
  const hiddenCompanyCount = filteredCompanies.length - MAX_COMPANIES;

  const handleTypeClick = (type: TaskType) => {
    if (activeFilter.type === type) {
      onFilterChange({});
    } else {
      onFilterChange({ type });
    }
  };

  const handleCompanyClick = (company: string) => {
    if (activeFilter.company === company) {
      onFilterChange({});
    } else {
      onFilterChange({ company });
    }
  };

  const handlePriorityClick = (priority: TaskPriority) => {
    if (activeFilter.priority === priority) {
      onFilterChange({});
    } else {
      onFilterChange({ priority });
    }
  };

  return (
    <motion.aside
      initial={{ opacity: 0, x: -12 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: 0.1 }}
      className="space-y-4"
    >
      {/* By Type */}
      <div className="glass-card p-3">
        <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">
          By Type
        </h3>
        <div className="space-y-0.5">
          {(['application', 'email', 'respond', 'interview', 'misc'] as TaskType[]).map(type => {
            const count = typeCounts[type] ?? 0;
            if (count === 0) return null;
            const Icon = typeIcons[type];
            const isActive = activeFilter.type === type;
            return (
              <button
                key={type}
                onClick={() => handleTypeClick(type)}
                className={cn(
                  'w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-xs transition-colors cursor-pointer',
                  isActive ? 'bg-elevated text-foreground' : 'text-muted-foreground hover:text-foreground hover:bg-elevated/50'
                )}
              >
                <Icon className={cn('w-3.5 h-3.5', typeColors[type])} />
                <span className="flex-1 text-left">{typeLabels[type]}</span>
                <span className="tabular-nums">{count}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* By Company */}
      {companyCounts.length > 0 && (
        <div className="glass-card p-3">
          <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">
            By Company
          </h3>

          {/* Search */}
          <div className="relative mb-2">
            <Search className="absolute left-2 top-1/2 -translate-y-1/2 w-3 h-3 text-muted-foreground" />
            <input
              type="text"
              value={companySearch}
              onChange={(e) => setCompanySearch(e.target.value)}
              placeholder="Search..."
              className="w-full bg-elevated/50 text-xs text-foreground placeholder:text-muted-foreground border border-border/30 rounded-md pl-6 pr-2 py-1.5 outline-none focus:border-accent/40"
            />
          </div>

          <div className="space-y-0.5">
            {visibleCompanies.map(([company, count]) => {
              const isActive = activeFilter.company === company;
              return (
                <button
                  key={company}
                  onClick={() => handleCompanyClick(company)}
                  className={cn(
                    'w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-xs transition-colors cursor-pointer',
                    isActive ? 'bg-elevated text-foreground' : 'text-muted-foreground hover:text-foreground hover:bg-elevated/50'
                  )}
                >
                  <span className="flex-1 text-left truncate">{company}</span>
                  <span className="tabular-nums">{count}</span>
                </button>
              );
            })}

            {/* Show more / Show less toggle (hidden when searching) */}
            {!companySearch.trim() && hiddenCompanyCount > 0 && (
              <button
                onClick={() => setShowAllCompanies(prev => !prev)}
                className="w-full flex items-center gap-1 px-2 pt-1 text-[10px] text-muted-foreground hover:text-foreground transition-colors cursor-pointer"
              >
                {showAllCompanies ? (
                  <>
                    <ChevronUp className="w-3 h-3" />
                    Show less
                  </>
                ) : (
                  <>
                    <ChevronDown className="w-3 h-3" />
                    + {hiddenCompanyCount} more
                  </>
                )}
              </button>
            )}

            {/* No search results */}
            {companySearch.trim() && filteredCompanies.length === 0 && (
              <p className="text-[10px] text-muted-foreground px-2 pt-1">No matches</p>
            )}
          </div>
        </div>
      )}

      {/* By Priority */}
      <div className="glass-card p-3">
        <h3 className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">
          By Priority
        </h3>
        <div className="space-y-0.5">
          {priorityConfig.map(({ value, label, dot }) => {
            const count = priorityCounts[value] ?? 0;
            if (count === 0) return null;
            const isActive = activeFilter.priority === value;
            return (
              <button
                key={value}
                onClick={() => handlePriorityClick(value)}
                className={cn(
                  'w-full flex items-center gap-2 px-2 py-1.5 rounded-md text-xs transition-colors cursor-pointer',
                  isActive ? 'bg-elevated text-foreground' : 'text-muted-foreground hover:text-foreground hover:bg-elevated/50'
                )}
              >
                <div className={cn('w-2 h-2 rounded-full', dot)} />
                <span className="flex-1 text-left">{label}</span>
                <span className="tabular-nums">{count}</span>
              </button>
            );
          })}
        </div>
      </div>
    </motion.aside>
  );
}
