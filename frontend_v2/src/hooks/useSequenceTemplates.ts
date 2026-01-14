/**
 * Hook for sequence template preferences.
 *
 * - useSequenceTemplates: Fetch default templates for sequence steps
 * - useSequenceTemplateMutations: Update template preferences
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Template } from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

/**
 * A sequence step template preference.
 * Either has a custom template or shows default content.
 */
export interface SequenceStepTemplate {
  step: number;
  name: string;
  category: 'initial' | 'follow_up';
  is_default: boolean;
  // If customized, has template object
  template?: Template;
  // If default, has these fields
  default_subject?: string | null;
  default_body?: string;
  attach_resume?: boolean;
}

// =============================================================================
// useSequenceTemplates Hook - Fetch sequence step templates
// =============================================================================

interface UseSequenceTemplatesResult {
  stepTemplates: SequenceStepTemplate[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useSequenceTemplates(): UseSequenceTemplatesResult {
  const [stepTemplates, setStepTemplates] = useState<SequenceStepTemplate[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTemplates = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<SequenceStepTemplate[]>>(
        API_ENDPOINTS.OUTREACH.SEQUENCE_TEMPLATES
      );

      if (response.status === 'success' && response.data) {
        setStepTemplates(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch sequence templates');
        setStepTemplates([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch sequence templates';
      setError(message);
      setStepTemplates([]);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchTemplates();
  }, [fetchTemplates]);

  return {
    stepTemplates,
    isLoading,
    error,
    refetch: fetchTemplates,
  };
}

// =============================================================================
// useSequenceTemplateMutations Hook - Set/reset template preferences
// =============================================================================

interface MutationState {
  isLoading: boolean;
  error: string | null;
}

interface UseSequenceTemplateMutationsResult {
  setStepTemplate: (stepNumber: number, templateId: string) => Promise<boolean>;
  isLoading: boolean;
  error: string | null;
}

export function useSequenceTemplateMutations(): UseSequenceTemplateMutationsResult {
  const [state, setState] = useState<MutationState>({
    isLoading: false,
    error: null,
  });

  const authenticatedFetch = useAuthenticatedFetch();

  /**
   * Set a template preference for a sequence step
   */
  const setStepTemplate = useCallback(
    async (stepNumber: number, templateId: string): Promise<boolean> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.OUTREACH.SET_SEQUENCE_TEMPLATE(stepNumber),
          {
            method: 'PUT',
            body: { template_id: templateId },
          }
        );

        if (response.status === 'success') {
          setState({ isLoading: false, error: null });
          return true;
        } else {
          const errorMessage = response.message ?? 'Failed to set template preference';
          setState({ isLoading: false, error: errorMessage });
          return false;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to set template preference';
        setState({ isLoading: false, error: message });
        return false;
      }
    },
    [authenticatedFetch]
  );

  return {
    setStepTemplate,
    isLoading: state.isLoading,
    error: state.error,
  };
}
