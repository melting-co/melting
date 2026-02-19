import { Search } from 'lucide-react';
import { Input } from '@/components/ui/input';

export type PriorityFilter = 'all' | 'hot' | 'warm' | 'cold';

interface PipelineFiltersProps {
  searchQuery: string;
  onSearchChange: (query: string) => void;
  priorityFilter: PriorityFilter;
  onPriorityChange: (priority: PriorityFilter) => void;
}

export function PipelineFilters({
  searchQuery,
  onSearchChange,
  priorityFilter,
  onPriorityChange,
}: PipelineFiltersProps) {
  return (
    <div className="flex items-center gap-3 mb-5">
      <div className="relative flex-1 max-w-xs">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
        <Input
          placeholder="Filter by job, company, or tag..."
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          className="pl-9 bg-elevated border-border"
        />
      </div>
      <select
        value={priorityFilter}
        onChange={(e) => onPriorityChange(e.target.value as PriorityFilter)}
        className="h-9 w-36 px-3 rounded-md border border-border bg-elevated text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent focus:border-transparent cursor-pointer"
      >
        <option value="all">All Priorities</option>
        <option value="hot">🔥 Hot</option>
        <option value="warm">🌡️ Warm</option>
        <option value="cold">❄️ Cold</option>
      </select>
    </div>
  );
}
