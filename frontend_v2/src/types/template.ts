/**
 * Template types for outreach email templates
 *
 * Matches backend: src/melting_v2/core/template_manager.py
 */

/** Template channel */
export type TemplateChannel = 'email' | 'linkedin' | 'sms';

/** Template category */
export type TemplateCategory = 'initial' | 'follow_up' | 'final' | 'custom';

/** Email template */
export interface Template {
  id: string;
  user_id: string;
  name: string;
  subject: string | null;
  body: string;
  channel: TemplateChannel;
  category: TemplateCategory | null;
  attach_resume: boolean;
  created_at: string;
  updated_at: string;
}

/** Request to create a template */
export interface CreateTemplateRequest {
  name: string;
  body: string;
  subject?: string;
  channel?: TemplateChannel;
  category?: TemplateCategory;
  attach_resume?: boolean;
}

/** Request to update a template */
export interface UpdateTemplateRequest {
  name?: string;
  body?: string;
  subject?: string;
  channel?: TemplateChannel;
  category?: TemplateCategory;
  attach_resume?: boolean;
}

/** Request to preview a template with real data */
export interface PreviewTemplateRequest {
  contact_id?: string;
  company_id?: string;
  job_id?: string;
  use_sample_data?: boolean;
}

/** Request to preview template content without saving */
export interface PreviewContentRequest {
  subject_template: string;
  body_template: string;
  contact_id?: string;
  company_id?: string;
  job_id?: string;
  use_sample_data?: boolean;
}

/** Request to validate placeholders */
export interface ValidatePlaceholdersRequest {
  subject_template?: string;
  body_template: string;
}

/** Rendered template with variables substituted */
export interface RenderedTemplate {
  subject: string;
  body: string;
}

/** Validation result for placeholders */
export interface PlaceholderValidationResult {
  valid: boolean;
  invalid_placeholders: string[];
  available_placeholders: string[];
}

/** Available placeholder variables for templates */
export interface TemplatePlaceholder {
  key: string;
  description: string;
  sample_value: string;
  category: 'contact' | 'company' | 'user' | 'job';
}
