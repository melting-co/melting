import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  EmailTemplate,
  TemplatesListResponse,
  PlaceholderDefinition,
  TemplateCategory,
  CreateTemplateRequest,
  UpdateTemplateRequest,
  PreviewResponse,
  TemplateListParams,
} from '@/types/templates';

export function useTemplates(initialParams?: TemplateListParams) {
  const authenticatedFetch = useAuthenticatedFetch();

  // State
  const [userTemplates, setUserTemplates] = useState<EmailTemplate[]>([]);
  const [systemTemplates, setSystemTemplates] = useState<EmailTemplate[]>([]);
  const [placeholders, setPlaceholders] = useState<PlaceholderDefinition[]>([]);
  const [categories, setCategories] = useState<TemplateCategory[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Query params state
  const [params, setParams] = useState<TemplateListParams>(initialParams || {});

  // Build query string from params
  const buildQueryString = useCallback((p: TemplateListParams): string => {
    const searchParams = new URLSearchParams();
    if (p.category) searchParams.set('category', p.category);
    if (p.favorites_only) searchParams.set('favorites_only', 'true');
    if (p.search) searchParams.set('search', p.search);
    if (p.limit) searchParams.set('limit', p.limit.toString());
    if (p.offset) searchParams.set('offset', p.offset.toString());
    const qs = searchParams.toString();
    return qs ? `?${qs}` : '';
  }, []);

  // Load templates
  const loadTemplates = useCallback(async (queryParams?: TemplateListParams) => {
    setIsLoading(true);
    setError(null);
    try {
      const p = queryParams || params;
      const url = `${API_ENDPOINTS.TEMPLATES.LIST}${buildQueryString(p)}`;
      const response = await authenticatedFetch(url);
      const data = await response.json();
      if (data.status === 'success') {
        const result = data.data as TemplatesListResponse;
        setUserTemplates(result.user_templates);
        setSystemTemplates(result.system_templates);
      } else {
        setError(data.message || 'Failed to load templates');
      }
    } catch (err) {
      setError('Failed to load templates');
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, params, buildQueryString]);

  // Load placeholders
  const loadPlaceholders = useCallback(async () => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.PLACEHOLDERS);
      const data = await response.json();
      if (data.status === 'success') {
        setPlaceholders(data.data.placeholders);
      }
    } catch (err) {
      console.error('Failed to load placeholders:', err);
    }
  }, [authenticatedFetch]);

  // Load categories
  const loadCategories = useCallback(async () => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.CATEGORIES);
      const data = await response.json();
      if (data.status === 'success') {
        setCategories(data.data.categories);
      }
    } catch (err) {
      console.error('Failed to load categories:', err);
    }
  }, [authenticatedFetch]);

  // Load all data on mount
  useEffect(() => {
    Promise.all([loadTemplates(), loadPlaceholders(), loadCategories()]);
  }, [loadTemplates, loadPlaceholders, loadCategories]);

  // Update search params and reload
  const updateParams = useCallback(async (newParams: Partial<TemplateListParams>) => {
    const updatedParams = { ...params, ...newParams };
    setParams(updatedParams);
    await loadTemplates(updatedParams);
  }, [params, loadTemplates]);

  // Create template
  const createTemplate = useCallback(async (request: CreateTemplateRequest): Promise<EmailTemplate | null> => {
    setIsSaving(true);
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.CREATE, {
        method: 'POST',
        body: JSON.stringify(request),
      });
      const data = await response.json();
      if (data.status === 'success') {
        // Add new template to the list
        setUserTemplates((prev) => [data.data, ...prev]);
        return data.data;
      }
      const errorMessage = data.message || 'Failed to create template';
      setError(errorMessage);
      // Throw error so the modal can catch and display it
      throw new Error(errorMessage);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to create template';
      setError(errorMessage);
      throw err;
    } finally {
      setIsSaving(false);
    }
  }, [authenticatedFetch]);

  // Update template
  const updateTemplate = useCallback(async (
    templateId: string,
    request: UpdateTemplateRequest
  ): Promise<EmailTemplate | null> => {
    setIsSaving(true);
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.UPDATE(templateId), {
        method: 'PUT',
        body: JSON.stringify(request),
      });
      const data = await response.json();
      if (data.status === 'success') {
        // Update in the list
        setUserTemplates((prev) =>
          prev.map((t) => (t.id === templateId ? data.data : t))
        );
        setSystemTemplates((prev) =>
          prev.map((t) => (t.id === templateId ? data.data : t))
        );
        return data.data;
      }
      const errorMessage = data.message || 'Failed to update template';
      setError(errorMessage);
      // Throw error so the modal can catch and display it
      throw new Error(errorMessage);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Failed to update template';
      setError(errorMessage);
      throw err;
    } finally {
      setIsSaving(false);
    }
  }, [authenticatedFetch]);

  // Delete template (or hide system template)
  const deleteTemplate = useCallback(async (templateId: string): Promise<boolean> => {
    setIsSaving(true);
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.DELETE(templateId), {
        method: 'DELETE',
      });
      // 204 No Content means successful deletion
      if (response.status === 204) {
        setUserTemplates((prev) => prev.filter((t) => t.id !== templateId));
        return true;
      }
      const data = await response.json();
      if (data.status === 'success') {
        // System template was hidden
        setSystemTemplates((prev) => prev.filter((t) => t.id !== templateId));
        return true;
      }
      setError(data.message || 'Failed to delete template');
      return false;
    } catch (err) {
      setError('Failed to delete template');
      return false;
    } finally {
      setIsSaving(false);
    }
  }, [authenticatedFetch]);

  // Duplicate template
  const duplicateTemplate = useCallback(async (
    templateId: string,
    newName?: string
  ): Promise<EmailTemplate | null> => {
    setIsSaving(true);
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.DUPLICATE(templateId), {
        method: 'POST',
        body: JSON.stringify({ new_name: newName }),
      });
      const data = await response.json();
      if (data.status === 'success') {
        // Add duplicated template to user templates
        setUserTemplates((prev) => [data.data, ...prev]);
        return data.data;
      }
      setError(data.message || 'Failed to duplicate template');
      return null;
    } catch (err) {
      setError('Failed to duplicate template');
      return null;
    } finally {
      setIsSaving(false);
    }
  }, [authenticatedFetch]);

  // Toggle favorite
  const toggleFavorite = useCallback(async (templateId: string): Promise<boolean> => {
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.FAVORITE(templateId), {
        method: 'PATCH',
      });
      const data = await response.json();
      if (data.status === 'success') {
        const isFavorite = data.data.is_favorite;
        // Update in both lists
        setUserTemplates((prev) =>
          prev.map((t) => (t.id === templateId ? { ...t, is_favorite: isFavorite } : t))
        );
        setSystemTemplates((prev) =>
          prev.map((t) => (t.id === templateId ? { ...t, is_favorite: isFavorite } : t))
        );
        return true;
      }
      setError(data.message || 'Failed to toggle favorite');
      return false;
    } catch (err) {
      setError('Failed to toggle favorite');
      return false;
    }
  }, [authenticatedFetch]);

  // Preview existing template
  const previewTemplate = useCallback(async (
    templateId: string,
    options?: {
      contact_id?: string;
      company_id?: string;
      job_id?: string;
      use_sample_data?: boolean;
    }
  ): Promise<PreviewResponse | null> => {
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.PREVIEW(templateId), {
        method: 'POST',
        body: JSON.stringify(options || { use_sample_data: true }),
      });
      const data = await response.json();
      if (data.status === 'success') {
        return data.data;
      }
      setError(data.message || 'Failed to preview template');
      return null;
    } catch (err) {
      setError('Failed to preview template');
      return null;
    }
  }, [authenticatedFetch]);

  // Preview template content (before saving)
  const previewContent = useCallback(async (
    subjectTemplate: string,
    bodyTemplate: string,
    options?: {
      contact_id?: string;
      company_id?: string;
      job_id?: string;
      use_sample_data?: boolean;
    }
  ): Promise<PreviewResponse | null> => {
    setError(null);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.PREVIEW_CONTENT, {
        method: 'POST',
        body: JSON.stringify({
          subject_template: subjectTemplate,
          body_template: bodyTemplate,
          ...options,
          use_sample_data: options?.use_sample_data ?? true,
        }),
      });
      const data = await response.json();
      if (data.status === 'success') {
        return data.data;
      }
      setError(data.message || 'Failed to preview content');
      return null;
    } catch (err) {
      setError('Failed to preview content');
      return null;
    }
  }, [authenticatedFetch]);

  // Validate template placeholders
  const validateTemplate = useCallback(async (
    subjectTemplate: string,
    bodyTemplate: string
  ): Promise<{ is_valid: boolean; invalid_placeholders?: string[] } | null> => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.VALIDATE, {
        method: 'POST',
        body: JSON.stringify({
          subject_template: subjectTemplate,
          body_template: bodyTemplate,
        }),
      });
      const data = await response.json();
      if (data.status === 'success') {
        return data.data;
      }
      return null;
    } catch (err) {
      return null;
    }
  }, [authenticatedFetch]);

  // Get template by ID
  const getTemplate = useCallback(async (templateId: string): Promise<EmailTemplate | null> => {
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.TEMPLATES.GET(templateId));
      const data = await response.json();
      if (data.status === 'success') {
        return data.data;
      }
      return null;
    } catch (err) {
      return null;
    }
  }, [authenticatedFetch]);

  return {
    // Data
    userTemplates,
    systemTemplates,
    placeholders,
    categories,

    // State
    isLoading,
    isSaving,
    error,

    // Query
    params,
    updateParams,

    // CRUD operations
    createTemplate,
    updateTemplate,
    deleteTemplate,
    duplicateTemplate,
    toggleFavorite,
    getTemplate,

    // Preview
    previewTemplate,
    previewContent,
    validateTemplate,

    // Refresh
    refetch: loadTemplates,
  };
}
