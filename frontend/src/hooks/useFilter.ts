import { useState, useMemo, useCallback } from 'react';
import { matchesSearch, getUniqueValues as getUniqueValuesUtil } from '@/lib/filterUtils';

interface UseFilterOptions<T> {
  items: T[];
  searchFields: (keyof T)[];
  filterableFields: (keyof T)[];
}

interface UseFilterReturn<T> {
  filteredItems: T[];
  searchValue: string;
  setSearchValue: (value: string) => void;
  filters: Record<string, string | null>;
  setFilter: (field: string, value: string | null) => void;
  clearFilters: () => void;
  hasActiveFilters: boolean;
  getUniqueValues: (field: keyof T) => string[];
}

export function useFilter<T>({
  items,
  searchFields,
  filterableFields,
}: UseFilterOptions<T>): UseFilterReturn<T> {
  const [searchValue, setSearchValue] = useState('');
  const [filters, setFilters] = useState<Record<string, string | null>>(() => {
    const initial: Record<string, string | null> = {};
    for (const field of filterableFields) {
      initial[field as string] = null;
    }
    return initial;
  });

  const setFilter = useCallback((field: string, value: string | null) => {
    setFilters((prev) => ({ ...prev, [field]: value }));
  }, []);

  const clearFilters = useCallback(() => {
    setSearchValue('');
    setFilters((prev) => {
      const cleared: Record<string, string | null> = {};
      for (const key of Object.keys(prev)) {
        cleared[key] = null;
      }
      return cleared;
    });
  }, []);

  const hasActiveFilters = useMemo(() => {
    if (searchValue.trim()) return true;
    return Object.values(filters).some((v) => v !== null);
  }, [searchValue, filters]);

  const filteredItems = useMemo(() => {
    return items.filter((item) => {
      // Check search fields
      if (searchValue.trim()) {
        const searchMatch = searchFields.some((field) => {
          const value = item[field];
          return typeof value === 'string' && matchesSearch(value, searchValue);
        });
        if (!searchMatch) return false;
      }

      // Check dropdown filters
      for (const [field, filterValue] of Object.entries(filters)) {
        if (filterValue !== null) {
          const itemValue = item[field as keyof T];
          if (typeof itemValue !== 'string') return false;
          if (itemValue.toLowerCase() !== filterValue.toLowerCase()) return false;
        }
      }

      return true;
    });
  }, [items, searchValue, filters, searchFields]);

  const getUniqueValues = useCallback(
    (field: keyof T): string[] => {
      return getUniqueValuesUtil(items, field);
    },
    [items]
  );

  return {
    filteredItems,
    searchValue,
    setSearchValue,
    filters,
    setFilter,
    clearFilters,
    hasActiveFilters,
    getUniqueValues,
  };
}
