/**
 * Filter utility functions for client-side filtering
 */

/**
 * Case-insensitive string matching
 */
export function matchesSearch(value: string | null | undefined, searchTerm: string): boolean {
  if (!value || !searchTerm) return true;
  return value.toLowerCase().includes(searchTerm.toLowerCase());
}

/**
 * Check if a value matches a filter (exact match, case-insensitive)
 */
export function matchesFilter(value: string | null | undefined, filterValue: string | null): boolean {
  if (!filterValue) return true; // No filter applied
  if (!value) return false; // Has filter but no value
  return value.toLowerCase() === filterValue.toLowerCase();
}

/**
 * Get unique non-null values from an array of objects
 */
export function getUniqueValues<T>(items: T[], field: keyof T): string[] {
  const values = new Set<string>();
  for (const item of items) {
    const value = item[field];
    if (typeof value === 'string' && value.trim()) {
      values.add(value);
    }
  }
  return Array.from(values).sort((a, b) => a.localeCompare(b));
}

/**
 * Date range presets for filtering
 */
export type DateRangePreset = 'today' | 'last7days' | 'last30days' | 'all';

export const DATE_RANGE_OPTIONS: { value: DateRangePreset; label: string }[] = [
  { value: 'all', label: 'All time' },
  { value: 'today', label: 'Today' },
  { value: 'last7days', label: 'Last 7 days' },
  { value: 'last30days', label: 'Last 30 days' },
];

/**
 * Check if a date string falls within a date range preset
 */
export function matchesDateRange(
  dateString: string | null | undefined,
  preset: DateRangePreset
): boolean {
  if (preset === 'all' || !dateString) return true;

  const date = new Date(dateString);
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());

  switch (preset) {
    case 'today':
      return date >= startOfToday;
    case 'last7days': {
      const sevenDaysAgo = new Date(startOfToday);
      sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);
      return date >= sevenDaysAgo;
    }
    case 'last30days': {
      const thirtyDaysAgo = new Date(startOfToday);
      thirtyDaysAgo.setDate(thirtyDaysAgo.getDate() - 30);
      return date >= thirtyDaysAgo;
    }
    default:
      return true;
  }
}
