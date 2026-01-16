/**
 * Hooks for email template operations.
 *
 * - useTemplates: Fetch templates list with optional filters
 * - useTemplateMutations: Create, update, delete, duplicate templates
 * - useTemplatePlaceholders: Get available placeholder variables
 * - usePreviewContent: Preview template content without saving
 * - useValidatePlaceholders: Validate placeholders in template
 */

import { useState, useEffect, useCallback } from 'react';
import { useAuthenticatedFetch } from './useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';
import type {
  Template,
  RenderedTemplate,
  TemplatePlaceholder,
  CreateTemplateRequest,
  UpdateTemplateRequest,
  PreviewTemplateRequest,
  PlaceholderValidationResult,
  TemplateChannel,
  TemplateCategory,
} from '@/types';

// =============================================================================
// Types
// =============================================================================

interface ApiResponse<T> {
  status: 'success' | 'failed';
  data?: T;
  message?: string;
}

interface TemplateFilters {
  channel?: TemplateChannel;
  category?: TemplateCategory;
  search?: string;
  limit?: number;
  offset?: number;
}

// =============================================================================
// useTemplates Hook - Fetch templates with optional filters
// =============================================================================

interface UseTemplatesResult {
  templates: Template[];
  isLoading: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export function useTemplates(filters?: TemplateFilters): UseTemplatesResult {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchTemplates = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      // Build query string from filters
      const params = new URLSearchParams();
      if (filters?.channel) params.append('channel', filters.channel);
      if (filters?.category) params.append('category', filters.category);
      if (filters?.search) params.append('search', filters.search);
      if (filters?.limit) params.append('limit', filters.limit.toString());
      if (filters?.offset) params.append('offset', filters.offset.toString());

      const queryString = params.toString();
      const url = queryString
        ? `${API_ENDPOINTS.OUTREACH.TEMPLATES}?${queryString}`
        : API_ENDPOINTS.OUTREACH.TEMPLATES;

      const response = await authenticatedFetch<ApiResponse<Template[]>>(url);

      if (response.status === 'success' && response.data) {
        setTemplates(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch templates');
        setTemplates([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch templates';
      setError(message);
      setTemplates([]);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch, filters?.channel, filters?.category, filters?.search, filters?.limit, filters?.offset]);

  useEffect(() => {
    fetchTemplates();
  }, [fetchTemplates]);

  return {
    templates,
    isLoading,
    error,
    refetch: fetchTemplates,
  };
}

// =============================================================================
// useTemplateMutations Hook - Create, update, delete, duplicate, preview
// =============================================================================

interface MutationState {
  isLoading: boolean;
  error: string | null;
}

interface UseTemplateMutationsResult {
  createTemplate: (data: CreateTemplateRequest) => Promise<Template | null>;
  updateTemplate: (templateId: string, data: UpdateTemplateRequest) => Promise<Template | null>;
  deleteTemplate: (templateId: string) => Promise<boolean>;
  duplicateTemplate: (templateId: string) => Promise<Template | null>;
  previewTemplate: (templateId: string, data: PreviewTemplateRequest) => Promise<RenderedTemplate | null>;
  isLoading: boolean;
  error: string | null;
}

export function useTemplateMutations(): UseTemplateMutationsResult {
  const [state, setState] = useState<MutationState>({
    isLoading: false,
    error: null,
  });

  const authenticatedFetch = useAuthenticatedFetch();

  /**
   * Create a new template
   */
  const createTemplate = useCallback(
    async (data: CreateTemplateRequest): Promise<Template | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<Template>>(
          API_ENDPOINTS.OUTREACH.TEMPLATES,
          {
            method: 'POST',
            body: data,
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to create template';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to create template';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Update an existing template
   */
  const updateTemplate = useCallback(
    async (templateId: string, data: UpdateTemplateRequest): Promise<Template | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<Template>>(
          API_ENDPOINTS.OUTREACH.UPDATE_TEMPLATE(templateId),
          {
            method: 'PATCH',
            body: data,
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to update template';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to update template';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Delete a template
   */
  const deleteTemplate = useCallback(
    async (templateId: string): Promise<boolean> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<void>>(
          API_ENDPOINTS.OUTREACH.DELETE_TEMPLATE(templateId),
          { method: 'DELETE' }
        );

        if (response.status === 'success') {
          setState({ isLoading: false, error: null });
          return true;
        } else {
          const errorMessage = response.message ?? 'Failed to delete template';
          setState({ isLoading: false, error: errorMessage });
          return false;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to delete template';
        setState({ isLoading: false, error: message });
        return false;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Duplicate a template
   */
  const duplicateTemplate = useCallback(
    async (templateId: string): Promise<Template | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<Template>>(
          API_ENDPOINTS.OUTREACH.DUPLICATE_TEMPLATE(templateId),
          { method: 'POST' }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          const errorMessage = response.message ?? 'Failed to duplicate template';
          setState({ isLoading: false, error: errorMessage });
          return null;
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Failed to duplicate template';
        setState({ isLoading: false, error: message });
        return null;
      }
    },
    [authenticatedFetch]
  );

  /**
   * Preview a template with real data
   */
  const previewTemplate = useCallback(
    async (templateId: string, data: PreviewTemplateRequest): Promise<RenderedTemplate | null> => {
      setState({ isLoading: true, error: null });

      try {
        const response = await authenticatedFetch<ApiResponse<RenderedTemplate>>(
          API_ENDPOINTS.OUTREACH.PREVIEW_TEMPLATE(templateId),
          {
            method: 'POST',
            body: data,
          }
        );

        if (response.status === 'success' && response.data) {
          setState({ isLoading: false, error: null });
          return response.data;
        } else {
          setState({ isLoading: false, error: null });
          return null;
        }
      } catch {
        setState({ isLoading: false, error: null });
        return null;
      }
    },
    [authenticatedFetch]
  );

  return {
    createTemplate,
    updateTemplate,
    deleteTemplate,
    duplicateTemplate,
    previewTemplate,
    isLoading: state.isLoading,
    error: state.error,
  };
}

// =============================================================================
// useTemplatePlaceholders Hook
// =============================================================================

interface UseTemplatePlaceholdersResult {
  placeholders: TemplatePlaceholder[];
  isLoading: boolean;
  error: string | null;
}

export function useTemplatePlaceholders(): UseTemplatePlaceholdersResult {
  const [placeholders, setPlaceholders] = useState<TemplatePlaceholder[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchPlaceholders = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await authenticatedFetch<ApiResponse<TemplatePlaceholder[]>>(
        API_ENDPOINTS.OUTREACH.PLACEHOLDERS
      );

      if (response.status === 'success' && response.data) {
        setPlaceholders(response.data);
      } else {
        setError(response.message ?? 'Failed to fetch placeholders');
        setPlaceholders([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch placeholders';
      setError(message);
      setPlaceholders([]);
    } finally {
      setIsLoading(false);
    }
  }, [authenticatedFetch]);

  useEffect(() => {
    fetchPlaceholders();
  }, [fetchPlaceholders]);

  return {
    placeholders,
    isLoading,
    error,
  };
}

// =============================================================================
// usePreviewContent Hook - Preview template content without saving
// =============================================================================

interface PreviewContentParams {
  subject_template: string;
  body_template: string;
  contact_id?: string;
  company_id?: string;
  job_id?: string;
  use_sample_data?: boolean;
}

interface UsePreviewContentResult {
  previewContent: (params: PreviewContentParams) => Promise<RenderedTemplate | null>;
  isPreviewing: boolean;
}

export function usePreviewContent(): UsePreviewContentResult {
  const [isPreviewing, setIsPreviewing] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const previewContent = useCallback(
    async (params: PreviewContentParams): Promise<RenderedTemplate | null> => {
      setIsPreviewing(true);

      try {
        const response = await authenticatedFetch<ApiResponse<RenderedTemplate>>(
          API_ENDPOINTS.OUTREACH.PREVIEW_CONTENT,
          {
            method: 'POST',
            body: params,
          }
        );

        if (response.status === 'success' && response.data) {
          return response.data;
        }
        return null;
      } catch {
        return null;
      } finally {
        setIsPreviewing(false);
      }
    },
    [authenticatedFetch]
  );

  return {
    previewContent,
    isPreviewing,
  };
}

// =============================================================================
// useValidatePlaceholders Hook - Validate placeholders in template content
// =============================================================================

interface ValidateParams {
  subject_template?: string;
  body_template: string;
}

interface UseValidatePlaceholdersResult {
  validatePlaceholders: (params: ValidateParams) => Promise<PlaceholderValidationResult | null>;
  isValidating: boolean;
}

export function useValidatePlaceholders(): UseValidatePlaceholdersResult {
  const [isValidating, setIsValidating] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const validatePlaceholders = useCallback(
    async (params: ValidateParams): Promise<PlaceholderValidationResult | null> => {
      setIsValidating(true);

      try {
        const response = await authenticatedFetch<ApiResponse<PlaceholderValidationResult>>(
          API_ENDPOINTS.OUTREACH.VALIDATE_TEMPLATE,
          {
            method: 'POST',
            body: params,
          }
        );

        if (response.status === 'success' && response.data) {
          return response.data;
        }
        return null;
      } catch {
        return null;
      } finally {
        setIsValidating(false);
      }
    },
    [authenticatedFetch]
  );

  return {
    validatePlaceholders,
    isValidating,
  };
}
