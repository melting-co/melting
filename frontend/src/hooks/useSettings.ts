import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type { UserInfo, Preferences, ResumeInfo, GmailStatus } from '@/types/settings';
import { useToast } from '@/contexts/ToastContext';

export function useSettings() {
  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();
  const [userInfo, setUserInfo] = useState<UserInfo | null>(null);
  const [preferences, setPreferences] = useState<Preferences | null>(null);
  const [resumeInfo, setResumeInfo] = useState<ResumeInfo | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSettings = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch(API_ENDPOINTS.USERS.SETTINGS);
      const data = await response.json();

      if (data.status === 'success') {
        const { user_info, preferences, resume_info, gmail_status, errors } = data.data;

        // Update state atomically
        if (user_info) setUserInfo(user_info);
        if (preferences) setPreferences(preferences);
        if (resume_info) setResumeInfo(resume_info);
        if (gmail_status) setGmailStatus(gmail_status);

        // Handle partial failures
        if (errors?.user_info || errors?.preferences || errors?.resume || errors?.gmail) {
          console.warn('Some settings failed to load:', errors);

          // Set user-friendly error message for critical failures
          if (errors.user_info) {
            setError('Failed to load account details');
          }
        }
      } else {
        setError(data.message || 'Failed to load settings');
      }
    } catch (err) {
      setError('Failed to load settings');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  // Load all settings on mount
  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const updateUserInfo = useCallback(
    async (updatedInfo: Partial<UserInfo>) => {
      setIsSaving(true);
      setError(null);
      try {
        const response = await authenticatedFetch(API_ENDPOINTS.USERS.INFO, {
          method: 'PUT',
          body: JSON.stringify(updatedInfo),
        });
        const data = await response.json();
        if (data.status === 'success') {
          setUserInfo((prev) => (prev ? { ...prev, ...updatedInfo } : updatedInfo));
          return true;
        }
        setError(data.message || 'Failed to update user info');
        return false;
      } catch (err) {
        setError('Failed to update user info');
        return false;
      } finally {
        setIsSaving(false);
      }
    },
    [authenticatedFetch]
  );

  const updatePreferences = useCallback(
    async (updatedPreferences: Partial<Preferences>) => {
      setIsSaving(true);
      setError(null);
      try {
        const response = await authenticatedFetch(API_ENDPOINTS.USERS.PREFERENCES, {
          method: 'PUT',
          body: JSON.stringify(updatedPreferences),
        });
        const data = await response.json();
        if (data.status === 'success') {
          setPreferences((prev) => (prev ? { ...prev, ...updatedPreferences } : updatedPreferences));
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
          // Update resume info from upload response
          if (data.data) {
            setResumeInfo({
              fileName: data.data.filename,
              uploadedAt: data.data.uploaded_at,
              sizeBytes: data.data.file_size_bytes,
            });
          }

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
    [authenticatedFetch, toast]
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
    userInfo,
    preferences,
    resumeInfo,
    gmailStatus,
    isLoading,
    isSaving,
    error,
    updateUserInfo,
    updatePreferences,
    uploadResume,
    downloadResume,
    deleteResume,
    connectGmail,
    disconnectGmail,
    refetch: loadSettings,
  };
}
