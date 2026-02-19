/**
 * Query hook for fetching today's checklist items.
 *
 * Aggregates actionable items from the backend:
 * - respond: Contacts who replied but need response
 * - interview: Jobs with upcoming interviews
 * - review: Applications ready to review
 * - email: Pending outreach drafts
 * - apply: Saved jobs to apply to
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';

// =============================================================================
// Types
// =============================================================================

export type ChecklistItemType = 'respond' | 'interview' | 'review' | 'email' | 'apply';

export interface ChecklistItem {
  id: string;
  type: ChecklistItemType;
  action: string;
  company: string;
  company_id: string;
  detail?: string;
  tag: string;
  created_at: string;
  metadata: Record<string, unknown>;
}

export interface ChecklistSummary {
  total: number;
  by_type: Record<ChecklistItemType, number>;
}

interface ChecklistResponse {
  items: ChecklistItem[];
  summary: ChecklistSummary;
}

interface ApiResponse {
  status: 'success' | 'failed';
  data?: ChecklistResponse;
  message?: string;
}

interface UseChecklistResult {
  items: ChecklistItem[];
  summary: ChecklistSummary | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

// =============================================================================
// Hook
// =============================================================================

export function useChecklist(): UseChecklistResult {
  const [items, setItems] = useState<ChecklistItem[]>([]);
  const [summary, setSummary] = useState<ChecklistSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const authenticatedFetch = useAuthenticatedFetch();

  const fetchChecklist = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse>('/api/tracking/checklist');

      if (response.status === 'success' && response.data) {
        setItems(response.data.items);
        setSummary(response.data.summary);
      } else {
        setError(response.message ?? 'Failed to fetch checklist');
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch checklist';
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchChecklist();

    // Refresh every 5 minutes
    const interval = setInterval(fetchChecklist, 300000);
    return () => clearInterval(interval);
  }, [fetchChecklist]);

  return {
    items,
    summary,
    isLoading,
    error,
    refetch: fetchChecklist,
  };
}
