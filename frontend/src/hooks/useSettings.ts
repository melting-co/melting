import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { Preferences, ResumeInfo, GmailStatus } from '@/types/settings';

export function useSettings() {
  const authenticatedFetch = useAuthenticatedFetch();
  const [preferences, setPreferences] = useState<Preferences | null>(null);
  const [resumeInfo, setResumeInfo] = useState<ResumeInfo | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPreferences = useCallback(async () => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.PREFERENCES);
      const data = await response.json();
      if (data.status === 'success') {
        setPreferences(data.data);
      }
    } catch (err) {
      setError('Failed to load preferences');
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
    await Promise.all([loadPreferences(), loadResumeInfo(), loadGmailStatus()]);
    setIsLoading(false);
  }, [loadPreferences, loadResumeInfo, loadGmailStatus]);

  // Load all settings on mount
  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const updatePreferences = useCallback(
    async (updatedPrefs: Partial<Preferences>) => {
      setIsSaving(true);
      setError(null);
      try {
        const response = await authenticatedFetch(API_ENDPOINTS.USERS.PREFERENCES, {
          method: 'PUT',
          body: JSON.stringify(updatedPrefs),
        });
        const data = await response.json();
        if (data.status === 'success') {
          setPreferences((prev) => (prev ? { ...prev, ...updatedPrefs } : null));
          return true;
        }
        setError(data.message || 'Failed to update preferences');
        return false;
      } catch (err) {
        setError('Failed to update preferences');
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
    [authenticatedFetch, loadResumeInfo]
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
    preferences,
    resumeInfo,
    gmailStatus,
    isLoading,
    isSaving,
    error,
    updatePreferences,
    uploadResume,
    downloadResume,
    deleteResume,
    connectGmail,
    disconnectGmail,
    refetch: loadSettings,
  };
}
