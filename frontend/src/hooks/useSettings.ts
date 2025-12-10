import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Details, ResumeInfo, GmailStatus } from '@/types/settings';
import { useToast } from '@/contexts/ToastContext';

export function useSettings() {
  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();
  const [details, setDetails] = useState<Details | null>(null);
  const [resumeInfo, setResumeInfo] = useState<ResumeInfo | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDetails = useCallback(async () => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.DETAILS);
      const data = await response.json();
      if (data.status === 'success') {
        setDetails(data.data);
      }
    } catch (err) {
      setError('Failed to load details');
    }
  }, [authenticatedFetch]);

  const loadResumeInfo = useCallback(async () => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.RESUME);
      const data = await response.json();
      if (data.status === 'success' && data.data) {
        setResumeInfo(data.data);
      } else {
        setResumeInfo(null);
      }
    } catch (err) {
      // No resume is not an error
      setResumeInfo(null);
    }
  }, [authenticatedFetch]);

  const loadGmailStatus = useCallback(async () => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.GMAIL.STATUS);
      const data = await response.json();
      if (data.status === 'success') {
        setGmailStatus(data.data);
      }
    } catch (err) {
      setGmailStatus({ connected: false });
    }
  }, [authenticatedFetch]);

  const loadSettings = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    await Promise.all([loadDetails(), loadResumeInfo(), loadGmailStatus()]);
    setIsLoading(false);
  }, [loadDetails, loadResumeInfo, loadGmailStatus]);

  // Load all settings on mount
  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const updateDetails = useCallback(
    async (updatedDetails: Partial<Details>) => {
      setIsSaving(true);
      setError(null);
      try {
        const response = await authenticatedFetch(API_ENDPOINTS.USERS.DETAILS, {
          method: 'PUT',
          body: JSON.stringify(updatedDetails),
        });
        const data = await response.json();
        if (data.status === 'success') {
          setDetails((prev) => (prev ? { ...prev, ...updatedDetails } : null));
          return true;
        }
        setError(data.message || 'Failed to update details');
        return false;
      } catch (err) {
        setError('Failed to update details');
        return false;
      } finally {
        setIsSaving(false);
      }
    },
    [authenticatedFetch]
  );

  const uploadResume = useCallback(
    async (file: File) => {
      setIsSaving(true);
      setError(null);
      try {
        const formData = new FormData();
        formData.append('file', file);

        const response = await authenticatedFetch(API_ENDPOINTS.USERS.RESUME, {
          method: 'POST',
          body: formData,
        });
        const data = await response.json();
        if (data.status === 'success') {
          await loadResumeInfo();

          // Check for warning (e.g., text extraction failed)
          if (data.data?.warning) {
            toast({
              title: 'Resume uploaded with warning',
              description: data.data.warning,
              variant: 'default',
            });
          }

          return true;
        }
        setError(data.message || 'Failed to upload resume');
        return false;
      } catch (err) {
        setError('Failed to upload resume');
        return false;
      } finally {
        setIsSaving(false);
      }
    },
    [authenticatedFetch, loadResumeInfo, toast]
  );

  const deleteResume = useCallback(async () => {
    setIsSaving(true);
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.RESUME, {
        method: 'DELETE',
      });
      const data = await response.json();
      if (data.status === 'success') {
        setResumeInfo(null);
        return true;
      }
      setError(data.message || 'Failed to delete resume');
      return false;
    } catch (err) {
      setError('Failed to delete resume');
      return false;
    } finally {
      setIsSaving(false);
    }
  }, [authenticatedFetch]);

  const downloadResume = useCallback(async () => {
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.RESUME_DOWNLOAD);
      const data = await response.json();
      if (data.status === 'success' && data.data?.download_url) {
        window.open(data.data.download_url, '_blank');
        return true;
      }
      setError(data.message || 'Failed to get download URL');
      return false;
    } catch (err) {
      setError('Failed to download resume');
      return false;
    }
  }, [authenticatedFetch]);

  const connectGmail = useCallback(async () => {
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.GMAIL.AUTHORIZE);
      const data = await response.json();
      if (data.status === 'success' && data.data?.authorization_url) {
        window.location.href = data.data.authorization_url;
        return true;
      }
      setError(data.message || 'Failed to start Gmail authorization');
      return false;
    } catch (err) {
      setError('Failed to start Gmail authorization');
      return false;
    }
  }, [authenticatedFetch]);

  const disconnectGmail = useCallback(async () => {
    setIsSaving(true);
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.GMAIL.DISCONNECT, {
        method: 'DELETE',
      });
      const data = await response.json();
      if (data.status === 'success') {
        setGmailStatus({ connected: false });
        return true;
      }
      setError(data.message || 'Failed to disconnect Gmail');
      return false;
    } catch (err) {
      setError('Failed to disconnect Gmail');
      return false;
    } finally {
      setIsSaving(false);
    }
  }, [authenticatedFetch]);

  return {
    details,
    resumeInfo,
    gmailStatus,
    isLoading,
    isSaving,
    error,
    updateDetails,
    uploadResume,
    downloadResume,
    deleteResume,
    connectGmail,
    disconnectGmail,
    refetch: loadSettings,
  };
}
