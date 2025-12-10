// Template categories
export type TemplateCategory = 'outreach' | 'followup' | 'thank_you' | 'general';

// Email template interface
export interface EmailTemplate {
  id: string;
  user_id: string | null; // null = system template
  name: string;
  description: string | null;
  subject_template: string;
  body_template: string;
  category: TemplateCategory;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  is_favorite: boolean;
  is_system: boolean;
}

// Response from GET /api/templates
export interface TemplatesListResponse {
  user_templates: EmailTemplate[];
  system_templates: EmailTemplate[];
  total_user: number;
  total_system: number;
  placeholders: PlaceholderDefinition[];
  categories: TemplateCategory[];
}

// Placeholder definition
export interface PlaceholderDefinition {
  key: string;
  description: string;
  sample_value: string;
  category: 'user' | 'contact' | 'company' | 'job';
}

// Response from GET /api/templates/placeholders
export interface PlaceholdersResponse {
  placeholders: PlaceholderDefinition[];
}

// Response from GET /api/templates/categories
export interface CategoriesResponse {
  categories: TemplateCategory[];
}

// Request to create a template
export interface CreateTemplateRequest {
  name: string;
  subject_template: string;
  body_template: string;
  description?: string;
  category?: TemplateCategory;
  is_system?: boolean; // If true, create as platform template (admin only)
}

// Request to update a template
export interface UpdateTemplateRequest {
  name?: string;
  description?: string;
  subject_template?: string;
  body_template?: string;
  category?: TemplateCategory;
}

// Request to duplicate a template
export interface DuplicateTemplateRequest {
  new_name?: string;
}

// Request to preview a template
export interface PreviewTemplateRequest {
  subject_template: string;
  body_template: string;
  contact_id?: string;
  company_id?: string;
  job_id?: string;
  use_sample_data?: boolean;
}

// Request to preview an existing template
export interface PreviewExistingTemplateRequest {
  contact_id?: string;
  company_id?: string;
  job_id?: string;
  use_sample_data?: boolean;
}

// Response from preview endpoints
export interface PreviewResponse {
  subject: string;
  body: string;
  template_id?: string;
  template_name?: string;
}

// Response from toggle favorite
export interface ToggleFavoriteResponse {
  is_favorite: boolean;
}

// Response from validation endpoint
export interface ValidationResponse {
  is_valid: boolean;
  invalid_placeholders?: string[];
}

// Template list query params
export interface TemplateListParams {
  category?: TemplateCategory;
  favorites_only?: boolean;
  search?: string;
  limit?: number;
  offset?: number;
}
