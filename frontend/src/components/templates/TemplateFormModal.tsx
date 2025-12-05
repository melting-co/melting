import { useState, useEffect, useRef } from 'react';
import { X, Eye, Pencil } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { PlaceholderHelp, PlaceholderChips } from './PlaceholderHelp';
import type {
  EmailTemplate,
  TemplateCategory,
  PlaceholderDefinition,
  CreateTemplateRequest,
  UpdateTemplateRequest,
  PreviewResponse,
} from '@/types/templates';
import { cn } from '@/lib/utils';

interface TemplateFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSave: (data: CreateTemplateRequest | UpdateTemplateRequest) => Promise<EmailTemplate | null>;
  onPreview?: (subject: string, body: string) => Promise<PreviewResponse | null>;
  template?: EmailTemplate | null;
  categories: TemplateCategory[];
  placeholders: PlaceholderDefinition[];
  isAdmin?: boolean;
}

const CATEGORY_LABELS: Record<TemplateCategory, string> = {
  outreach: 'Outreach',
  followup: 'Follow-up',
  thank_you: 'Thank You',
  general: 'General',
};

const MAX_SUBJECT_LENGTH = 200;
const MAX_BODY_LENGTH = 10000;
const MAX_NAME_LENGTH = 255;
const MAX_DESCRIPTION_LENGTH = 500;

export function TemplateFormModal({
  isOpen,
  onClose,
  onSave,
  onPreview,
  template,
  categories,
  placeholders,
  isAdmin = false,
}: TemplateFormModalProps) {
  const isEditMode = !!template;

  // Form state
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [subjectTemplate, setSubjectTemplate] = useState('');
  const [bodyTemplate, setBodyTemplate] = useState('');
  const [category, setCategory] = useState<TemplateCategory>('general');
  const [createAsSystem, setCreateAsSystem] = useState(false);

  // UI state
  const [isSaving, setIsSaving] = useState(false);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [showPreview, setShowPreview] = useState(false);
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Refs for inserting placeholders
  const subjectRef = useRef<HTMLInputElement>(null);
  const bodyRef = useRef<HTMLTextAreaElement>(null);
  const [activeField, setActiveField] = useState<'subject' | 'body'>('body');

  // Initialize form when template changes or modal opens
  useEffect(() => {
    if (isOpen) {
      if (template) {
        setName(template.name);
        setDescription(template.description || '');
        setSubjectTemplate(template.subject_template);
        setBodyTemplate(template.body_template);
        setCategory(template.category);
      } else {
        setName('');
        setDescription('');
        setSubjectTemplate('');
        setBodyTemplate('');
        setCategory('general');
      }
      setError(null);
      setPreview(null);
      setShowPreview(false);
      setCreateAsSystem(false);
    }
  }, [isOpen, template]);

  // Handle escape key and prevent scrolling
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }
    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleSave = async () => {
    // Validation
    if (!name.trim()) {
      setError('Template name is required');
      return;
    }
    if (!subjectTemplate.trim()) {
      setError('Subject is required');
      return;
    }
    if (!bodyTemplate.trim()) {
      setError('Body is required');
      return;
    }

    setIsSaving(true);
    setError(null);

    try {
      const data = isEditMode
        ? {
            name: name.trim(),
            description: description.trim() || undefined,
            subject_template: subjectTemplate,
            body_template: bodyTemplate,
            category,
          }
        : {
            name: name.trim(),
            description: description.trim() || undefined,
            subject_template: subjectTemplate,
            body_template: bodyTemplate,
            category,
            is_system: createAsSystem,
          };

      const result = await onSave(data);
      if (result) {
        onClose();
      }
    } catch (err) {
      // Display the actual error message from the API
      const errorMessage = err instanceof Error ? err.message : 'Failed to save template';
      setError(errorMessage);
    } finally {
      setIsSaving(false);
    }
  };

  const handlePreview = async () => {
    // If already in preview mode, toggle back to edit mode
    if (showPreview) {
      setShowPreview(false);
      return;
    }

    if (!onPreview) return;

    setIsLoadingPreview(true);
    try {
      const result = await onPreview(subjectTemplate, bodyTemplate);
      if (result) {
        setPreview(result);
        setShowPreview(true);
      }
    } finally {
      setIsLoadingPreview(false);
    }
  };

  const handleInsertPlaceholder = (placeholder: string) => {
    if (activeField === 'subject' && subjectRef.current) {
      const input = subjectRef.current;
      const start = input.selectionStart || 0;
      const end = input.selectionEnd || 0;
      const newValue = subjectTemplate.slice(0, start) + placeholder + subjectTemplate.slice(end);
      setSubjectTemplate(newValue);
      // Restore focus and cursor position
      setTimeout(() => {
        input.focus();
        input.setSelectionRange(start + placeholder.length, start + placeholder.length);
      }, 0);
    } else if (bodyRef.current) {
      const textarea = bodyRef.current;
      const start = textarea.selectionStart || 0;
      const end = textarea.selectionEnd || 0;
      const newValue = bodyTemplate.slice(0, start) + placeholder + bodyTemplate.slice(end);
      setBodyTemplate(newValue);
      // Restore focus and cursor position
      setTimeout(() => {
        textarea.focus();
        textarea.setSelectionRange(start + placeholder.length, start + placeholder.length);
      }, 0);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />

      {/* Modal */}
      <div className="relative bg-surface border border-border rounded-lg shadow-xl w-full max-w-3xl max-h-[90vh] overflow-hidden flex flex-col m-4">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <h2 className="text-lg font-semibold text-primary">
            {isEditMode ? 'Edit Template' : 'Create New Template'}
          </h2>
          <div className="flex items-center gap-2">
            <PlaceholderHelp
              placeholders={placeholders}
              onInsert={handleInsertPlaceholder}
            />
            <button
              onClick={onClose}
              className="text-secondary hover:text-primary transition-colors"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {/* Error message */}
          {error && (
            <div className="rounded-md bg-error/10 border border-error/20 p-3 text-sm text-error">
              {error}
            </div>
          )}

          {/* Name */}
          <div>
            <Input
              ref={subjectRef}
              label="Template Name"
              value={name}
              onChange={(e) => setName(e.target.value.slice(0, MAX_NAME_LENGTH))}
              placeholder="e.g., Cold Outreach - Tech Companies"
              maxLength={MAX_NAME_LENGTH}
            />
            <p className="mt-1 text-xs text-muted text-right">
              {name.length}/{MAX_NAME_LENGTH}
            </p>
          </div>

          {/* Category */}
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Category
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value as TemplateCategory)}
              className={cn(
                'flex h-10 w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-primary',
                'focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 focus:ring-offset-background'
              )}
            >
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {CATEGORY_LABELS[cat]}
                </option>
              ))}
            </select>
          </div>

          {/* Create as Platform Template toggle (admin only, new templates only) */}
          {isAdmin && !isEditMode && (
            <div className="flex items-center gap-3 p-3 rounded-md bg-elevated/50 border border-border">
              <input
                type="checkbox"
                id="createAsSystem"
                checked={createAsSystem}
                onChange={(e) => setCreateAsSystem(e.target.checked)}
                className="h-4 w-4 rounded border-border text-accent focus:ring-accent"
              />
              <label htmlFor="createAsSystem" className="flex-1">
                <span className="text-sm font-medium text-primary">Create as Platform Template</span>
                <p className="text-xs text-secondary mt-0.5">
                  Platform templates are available to all users
                </p>
              </label>
            </div>
          )}

          {/* Description */}
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Description (optional)
            </label>
            <Textarea
              value={description}
              onChange={(e) => setDescription(e.target.value.slice(0, MAX_DESCRIPTION_LENGTH))}
              placeholder="Brief description of when to use this template"
              className="min-h-[60px]"
              maxLength={MAX_DESCRIPTION_LENGTH}
            />
            <p className="mt-1 text-xs text-muted text-right">
              {description.length}/{MAX_DESCRIPTION_LENGTH}
            </p>
          </div>

          {/* Subject */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="block text-sm font-medium text-primary">
                Subject {showPreview && <span className="text-accent font-normal">(Preview)</span>}
              </label>
            </div>
            {showPreview && preview ? (
              <div
                className={cn(
                  'flex h-10 w-full rounded-md border-2 border-accent bg-accent/5 px-3 py-2 text-sm text-primary',
                  'ring-2 ring-accent/20'
                )}
              >
                {preview.subject}
              </div>
            ) : (
              <input
                ref={subjectRef}
                type="text"
                value={subjectTemplate}
                onChange={(e) => setSubjectTemplate(e.target.value.slice(0, MAX_SUBJECT_LENGTH))}
                onFocus={() => setActiveField('subject')}
                placeholder="e.g., Interested in {{company.name}}"
                maxLength={MAX_SUBJECT_LENGTH}
                className={cn(
                  'flex h-10 w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-primary placeholder:text-muted',
                  'focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 focus:ring-offset-background'
                )}
              />
            )}
            {!showPreview && (
              <p className="mt-1 text-xs text-muted text-right">
                {subjectTemplate.length}/{MAX_SUBJECT_LENGTH}
              </p>
            )}
          </div>

          {/* Body */}
          <div>
            <label className="block text-sm font-medium text-primary mb-1.5">
              Body {showPreview && <span className="text-accent font-normal">(Preview)</span>}
            </label>
            {showPreview && preview ? (
              <pre
                className={cn(
                  'w-full rounded-md border-2 border-accent bg-accent/5 px-3 py-2 text-sm text-primary',
                  'ring-2 ring-accent/20 whitespace-pre-wrap font-sans min-h-[200px]'
                )}
              >
                {preview.body}
              </pre>
            ) : (
              <>
                <Textarea
                  ref={bodyRef}
                  value={bodyTemplate}
                  onChange={(e) => setBodyTemplate(e.target.value.slice(0, MAX_BODY_LENGTH))}
                  onFocus={() => setActiveField('body')}
                  placeholder="Hi {{contact.first_name}},&#10;&#10;I came across {{company.name}} and..."
                  className="min-h-[200px]"
                  maxLength={MAX_BODY_LENGTH}
                />
                <div className="flex items-center justify-between mt-1">
                  <PlaceholderChips
                    placeholders={placeholders.slice(0, 6)}
                    onInsert={handleInsertPlaceholder}
                  />
                  <p className="text-xs text-muted">
                    {bodyTemplate.length}/{MAX_BODY_LENGTH}
                  </p>
                </div>
              </>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between px-6 py-4 border-t border-border bg-elevated/30">
          <div>
            {onPreview && (
              <Button
                variant={showPreview ? "default" : "secondary"}
                onClick={handlePreview}
                disabled={isSaving || isLoadingPreview || (!showPreview && (!subjectTemplate || !bodyTemplate))}
              >
                {showPreview ? (
                  <>
                    <Pencil className="h-4 w-4 mr-2" />
                    Edit
                  </>
                ) : (
                  <>
                    <Eye className="h-4 w-4 mr-2" />
                    {isLoadingPreview ? 'Loading...' : 'Preview'}
                  </>
                )}
              </Button>
            )}
          </div>
          <div className="flex items-center gap-3">
            <Button variant="ghost" onClick={onClose} disabled={isSaving}>
              Cancel
            </Button>
            <Button onClick={handleSave} disabled={isSaving}>
              {isSaving ? 'Saving...' : isEditMode ? 'Save Changes' : 'Create Template'}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
