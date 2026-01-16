/**
 * useSequenceManagement Hook
 *
 * CRUD operations for sequences: create, update, delete.
 */

import { useState, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Sequence, SequenceStep } from './useSequences';

interface CreateSequenceData {
  name: string;
  steps: SequenceStep[];
  status?: 'draft' | 'active';
}

interface UpdateSequenceData {
  name?: string;
  steps?: SequenceStep[];
  status?: 'draft' | 'active' | 'paused';
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface UseSequenceManagementResult {
  createSequence: (data: CreateSequenceData) => Promise<Sequence | null>;
  updateSequence: (sequenceId: string, data: UpdateSequenceData) => Promise<Sequence | null>;
  deleteSequence: (sequenceId: string) => Promise<boolean>;
  isCreating: boolean;
  isUpdating: boolean;
  isDeleting: boolean;
  error: string | null;
}

export function useSequenceManagement(
  companyId: string,
  onSuccess?: () => void
): UseSequenceManagementResult {
  const [isCreating, setIsCreating] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const createSequence = useCallback(
    async (data: CreateSequenceData): Promise<Sequence | null> => {
      setIsCreating(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<Sequence>>(
          API_ENDPOINTS.SEQUENCES.CREATE_FOR_COMPANY(companyId),
          {
            method: 'POST',
            body: { ...data, status: data.status || 'active' },
          }
        );

        if (response.status === 'success' && response.data) {
          onSuccess?.();
          return response.data;
        } else {
          setError(response.message || 'Failed to create sequence');
          return null;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to create sequence');
        return null;
      } finally {
        setIsCreating(false);
      }
    },
    [companyId, authenticatedFetch, onSuccess]
  );

  const updateSequence = useCallback(
    async (sequenceId: string, data: UpdateSequenceData): Promise<Sequence | null> => {
      setIsUpdating(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<Sequence>>(
          API_ENDPOINTS.SEQUENCES.UPDATE(sequenceId),
          {
            method: 'PATCH',
            body: data,
          }
        );

        if (response.status === 'success' && response.data) {
          onSuccess?.();
          return response.data;
        } else {
          setError(response.message || 'Failed to update sequence');
          return null;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to update sequence');
        return null;
      } finally {
        setIsUpdating(false);
      }
    },
    [authenticatedFetch, onSuccess]
  );

  const deleteSequence = useCallback(
    async (sequenceId: string): Promise<boolean> => {
      setIsDeleting(true);
      setError(null);

      try {
        const response = await authenticatedFetch<ApiResponse<null>>(
          API_ENDPOINTS.SEQUENCES.DELETE(sequenceId),
          { method: 'DELETE' }
        );

        if (response.status === 'success') {
          onSuccess?.();
          return true;
        } else {
          setError(response.message || 'Failed to delete sequence');
          return false;
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to delete sequence');
        return false;
      } finally {
        setIsDeleting(false);
      }
    },
    [authenticatedFetch, onSuccess]
  );

  return {
    createSequence,
    updateSequence,
    deleteSequence,
    isCreating,
    isUpdating,
    isDeleting,
    error,
  };
}
