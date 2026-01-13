/**
 * useResume Hook
 *
 * Manages user resume: fetch info, upload, delete.
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

// =============================================================================
// Types
// =============================================================================

export interface ResumeInfo {
  file_name: string;
  size_bytes: number;
  uploaded_at?: string;
  download_url: string;
}

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface UseResumeResult {
  resume: ResumeInfo | null;
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
  uploadResume: (file: File) => Promise<boolean>;
  deleteResume: () => Promise<boolean>;
  isUploading: boolean;
  isDeleting: boolean;
}

// =============================================================================
// Hook
// =============================================================================

export function useResume(): UseResumeResult {
  const [resume, setResume] = useState<ResumeInfo | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  // ---------------------------------------------------------------------------
  // Fetch Resume Info
  // ---------------------------------------------------------------------------
  const fetchResume = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<ResumeInfo | null>>(
        API_ENDPOINTS.USERS.RESUME
      );

      if (response.status === 'success') {
        setResume(response.data ?? null);
      } else {
        setError(response.message ?? 'Failed to fetch resume');
      }
    } catch (err) {
      // 404 or no resume is OK
      setResume(null);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchResume();
  }, [fetchResume]);

  // ---------------------------------------------------------------------------
  // Upload Resume
  // ---------------------------------------------------------------------------
  const uploadResume = useCallback(
    async (file: File): Promise<boolean> => {
      // Validate file type
      const validTypes = [
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      ];
      if (!validTypes.includes(file.type)) {
        setError('Please upload a PDF or DOCX file');
        return false;
      }

      // Validate file size (10MB max)
      const maxSize = 10 * 1024 * 1024;
      if (file.size > maxSize) {
        setError('File size must be less than 10MB');
        return false;
      }

      setIsUploading(true);
      setError(null);

      try {
        const formData = new FormData();
        formData.append('file', file);

        // Use authenticatedFetch which handles FormData and cookie auth
        const response = await authenticatedFetch<ApiResponse<unknown>>(
          API_ENDPOINTS.USERS.RESUME,
          {
            method: 'POST',
            body: formData,
          }
        );

        if (response.status === 'success') {
          await fetchResume();
          return true;
        }
        setError(response.message ?? 'Failed to upload resume');
        return false;
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to upload resume';
        setError(message);
        return false;
      } finally {
        setIsUploading(false);
      }
    },
    [authenticatedFetch, fetchResume]
  );

  // ---------------------------------------------------------------------------
  // Delete Resume
  // ---------------------------------------------------------------------------
  const deleteResume = useCallback(async (): Promise<boolean> => {
    setIsDeleting(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<unknown>>(
        API_ENDPOINTS.USERS.RESUME,
        { method: 'DELETE' }
      );

      if (response.status === 'success') {
        setResume(null);
        return true;
      }
      setError(response.message ?? 'Failed to delete resume');
      return false;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to delete resume';
      setError(message);
      return false;
    } finally {
      setIsDeleting(false);
    }
  }, [authenticatedFetch]);

  return {
    resume,
    isLoading,
    error,
    refetch: fetchResume,
    uploadResume,
    deleteResume,
    isUploading,
    isDeleting,
  };
}
