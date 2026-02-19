import { useState } from 'react';
import { Search, ChevronRight, Loader2, Plus, Copy, Trash2, Pencil } from 'lucide-react';
import { Dialog, DialogHeader, DialogTitle, DialogContent, Input, Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import { useTemplates, useTemplateMutations, useTemplatePlaceholders } from '@/hooks';
import type { Template, TemplateCategory, CreateTemplateRequest, UpdateTemplateRequest } from '@/types';

// Map backend category to display label
const CATEGORY_LABELS: Record<TemplateCategory, string> = {
  initial: 'Initial',
  follow_up: 'Follow-up',
  final: 'Final',
  custom: 'Custom',
};

interface TemplateSelectorProps {
  open: boolean;
  onClose: () => void;
  onSelect: (template: Template) => void;
  /** Optional: pre-filter by channel */
  channel?: 'email' | 'linkedin' | 'sms';
}

export function TemplateSelector({
  open,
  onClose,
  onSelect,
  channel,
}: TemplateSelectorProps) {
  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<TemplateCategory | null>(null);
  const [previewTemplate, setPreviewTemplate] = useState<Template | null>(null);
  const [showEditor, setShowEditor] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState<Template | null>(null);

  // Fetch templates from API
  const { templates, isLoading, error, refetch } = useTemplates({
    channel,
    category: selectedCategory ?? undefined,
    search: search || undefined,
  });

  // Template mutations
  const {
    createTemplate,
    updateTemplate,
    deleteTemplate,
    duplicateTemplate,
    isLoading: isMutating,
  } = useTemplateMutations();

  // Placeholders for editor
  const { placeholders } = useTemplatePlaceholders();

  const handleSelect = (template: Template) => {
    onSelect(template);
    onClose();
  };

  const handleCreateNew = () => {
    setEditingTemplate(null);
    setShowEditor(true);
  };

  const handleEdit = (template: Template) => {
    setEditingTemplate(template);
    setShowEditor(true);
  };

  const handleDelete = async (template: Template) => {
    if (!confirm(`Delete template "${template.name}"?`)) return;
    const success = await deleteTemplate(template.id);
    if (success) {
      refetch();
    }
  };

  const handleDuplicate = async (template: Template) => {
    const duplicated = await duplicateTemplate(template.id);
    if (duplicated) {
      refetch();
    }
  };

  const handleSaveTemplate = async (data: CreateTemplateRequest | UpdateTemplateRequest) => {
    if (editingTemplate) {
      const updated = await updateTemplate(editingTemplate.id, data);
      if (updated) {
        setShowEditor(false);
        setEditingTemplate(null);
        refetch();
      }
    } else {
      const created = await createTemplate(data as CreateTemplateRequest);
      if (created) {
        setShowEditor(false);
        refetch();
      }
    }
  };

  // Template Editor Modal
  if (showEditor) {
    return (
      <TemplateEditorModal
        open={open}
        onClose={() => {
          setShowEditor(false);
          setEditingTemplate(null);
        }}
        onSave={handleSaveTemplate}
        template={editingTemplate}
        placeholders={placeholders}
        isSaving={isMutating}
        defaultChannel={channel}
      />
    );
  }

  // Template Preview
  if (previewTemplate) {
    return (
      <Dialog open={open} onClose={onClose} position="right">
        <DialogHeader onClose={() => setPreviewTemplate(null)}>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setPreviewTemplate(null)}
              className="text-muted-foreground hover:text-muted-foreground"
            >
              <ChevronRight className="h-4 w-4 rotate-180" />
            </button>
            <DialogTitle>{previewTemplate.name}</DialogTitle>
          </div>
          {previewTemplate.category && (
            <span className="inline-block mt-1 px-2 py-0.5 text-xs bg-surface rounded text-muted-foreground">
              {CATEGORY_LABELS[previewTemplate.category]}
            </span>
          )}
        </DialogHeader>

        <DialogContent>
          <div className="space-y-4">
            {previewTemplate.subject && (
              <div>
                <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                  Subject
                </label>
                <div className="mt-1 p-3 rounded-lg bg-surface border border-border">
                  <p className="text-sm text-foreground font-mono">
                    {previewTemplate.subject}
                  </p>
                </div>
              </div>
            )}

            <div>
              <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                Body
              </label>
              <div className="mt-1 p-3 rounded-lg bg-surface border border-border">
                <pre className="text-sm text-foreground whitespace-pre-wrap font-sans">
                  {previewTemplate.body}
                </pre>
              </div>
            </div>

            <div>
              <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                Available Variables
              </label>
              <div className="mt-1 flex flex-wrap gap-2">
                {placeholders.map((p) => (
                  <code
                    key={p.key}
                    className="px-2 py-1 text-xs bg-elevated rounded text-muted-foreground"
                    title={p.description}
                  >
                    {`{{${p.key}}}`}
                  </code>
                ))}
              </div>
            </div>
          </div>
        </DialogContent>

        <div className="flex items-center justify-end gap-2 p-6 border-t border-border">
          <Button variant="ghost" onClick={() => setPreviewTemplate(null)}>
            Back
          </Button>
          <Button onClick={() => handleSelect(previewTemplate)}>
            Use Template
          </Button>
        </div>
      </Dialog>
    );
  }

  return (
    <Dialog open={open} onClose={onClose} position="right">
      <DialogHeader onClose={onClose}>
        <DialogTitle>Select Template</DialogTitle>
      </DialogHeader>

      <DialogContent>
        <div className="space-y-4">
          {/* Search */}
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search templates..."
              className="pl-9"
            />
          </div>

          {/* Category Filters */}
          <div className="flex items-center gap-2 flex-wrap">
            {(Object.entries(CATEGORY_LABELS) as [TemplateCategory, string][]).map(([key, label]) => (
              <button
                key={key}
                onClick={() =>
                  setSelectedCategory(selectedCategory === key ? null : key)
                }
                className={cn(
                  'px-3 py-1.5 rounded-full text-sm transition-colors',
                  selectedCategory === key
                    ? 'bg-accent text-white'
                    : 'bg-surface border border-border text-muted-foreground hover:bg-elevated'
                )}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Loading State */}
          {isLoading && (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          )}

          {/* Error State */}
          {error && (
            <div className="text-center py-8">
              <p className="text-error">{error}</p>
              <Button variant="ghost" onClick={() => refetch()} className="mt-2">
                Try Again
              </Button>
            </div>
          )}

          {/* Templates List */}
          {!isLoading && !error && templates.length > 0 && (
            <div className="space-y-2">
              {templates.map((template) => (
                <TemplateCard
                  key={template.id}
                  template={template}
                  onSelect={() => handleSelect(template)}
                  onPreview={() => setPreviewTemplate(template)}
                  onEdit={() => handleEdit(template)}
                  onDelete={() => handleDelete(template)}
                  onDuplicate={() => handleDuplicate(template)}
                />
              ))}
            </div>
          )}

          {/* Empty State */}
          {!isLoading && !error && templates.length === 0 && (
            <div className="text-center py-8">
              <p className="text-muted-foreground">No templates found</p>
              <p className="text-sm text-muted-foreground mt-1">
                {search || selectedCategory
                  ? 'Try adjusting your search or filters'
                  : 'Create your first template to get started'}
              </p>
            </div>
          )}
        </div>
      </DialogContent>

      <div className="p-6 border-t border-border">
        <Button
          variant="secondary"
          className="w-full"
          onClick={handleCreateNew}
          disabled={isMutating}
        >
          <Plus className="h-4 w-4 mr-2" />
          Create New Template
        </Button>
      </div>
    </Dialog>
  );
}

interface TemplateCardProps {
  template: Template;
  onSelect: () => void;
  onPreview: () => void;
  onEdit: () => void;
  onDelete: () => void;
  onDuplicate: () => void;
}

function TemplateCard({
  template,
  onSelect,
  onPreview,
  onEdit,
  onDelete,
  onDuplicate,
}: TemplateCardProps) {
  return (
    <div
      onClick={onSelect}
      className="p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors cursor-pointer group"
    >
      <div className="flex items-start justify-between">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <h4 className="text-sm font-medium text-foreground truncate">{template.name}</h4>
            {template.category && (
              <span className="px-1.5 py-0.5 text-xs bg-elevated rounded text-muted-foreground shrink-0">
                {CATEGORY_LABELS[template.category]}
              </span>
            )}
          </div>
          {template.subject && (
            <p className="text-xs text-muted-foreground mt-1 truncate">{template.subject}</p>
          )}
        </div>
        <button
          onClick={(e) => {
            e.stopPropagation();
            onPreview();
          }}
          className="text-xs text-accent hover:text-accent-hover opacity-0 group-hover:opacity-100 transition-opacity shrink-0 ml-2"
        >
          Preview
        </button>
      </div>

      {/* Action buttons */}
      <div className="flex items-center gap-3 mt-2 opacity-0 group-hover:opacity-100 transition-opacity">
        <button
          onClick={(e) => {
            e.stopPropagation();
            onEdit();
          }}
          className="flex items-center gap-1 text-xs text-muted-foreground hover:text-muted-foreground"
        >
          <Pencil className="h-3 w-3" />
          Edit
        </button>
        <button
          onClick={(e) => {
            e.stopPropagation();
            onDuplicate();
          }}
          className="flex items-center gap-1 text-xs text-muted-foreground hover:text-muted-foreground"
        >
          <Copy className="h-3 w-3" />
          Duplicate
        </button>
        <button
          onClick={(e) => {
            e.stopPropagation();
            onDelete();
          }}
          className="flex items-center gap-1 text-xs text-error hover:text-error/80"
        >
          <Trash2 className="h-3 w-3" />
          Delete
        </button>
      </div>
    </div>
  );
}

// =============================================================================
// Template Editor Modal
// =============================================================================

interface TemplateEditorModalProps {
  open: boolean;
  onClose: () => void;
  onSave: (data: CreateTemplateRequest | UpdateTemplateRequest) => Promise<void>;
  template: Template | null;
  placeholders: { key: string; description: string; sample_value: string; category: string }[];
  isSaving: boolean;
  defaultChannel?: 'email' | 'linkedin' | 'sms';
}

function TemplateEditorModal({
  open,
  onClose,
  onSave,
  template,
  placeholders,
  isSaving,
  defaultChannel = 'email',
}: TemplateEditorModalProps) {
  const [name, setName] = useState(template?.name ?? '');
  const [subject, setSubject] = useState(template?.subject ?? '');
  const [body, setBody] = useState(template?.body ?? '');
  const [channel, setChannel] = useState<'email' | 'linkedin' | 'sms'>(
    template?.channel ?? defaultChannel
  );
  const [category, setCategory] = useState<TemplateCategory | ''>(
    template?.category ?? ''
  );

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !body.trim()) return;

    await onSave({
      name: name.trim(),
      body: body.trim(),
      subject: subject.trim() || undefined,
      channel,
      category: category || undefined,
    });
  };

  const insertPlaceholder = (placeholder: string) => {
    setBody((prev) => prev + `{{${placeholder}}}`);
  };

  return (
    <Dialog open={open} onClose={onClose} position="right">
      <DialogHeader onClose={onClose}>
        <DialogTitle>{template ? 'Edit Template' : 'Create Template'}</DialogTitle>
      </DialogHeader>

      <DialogContent>
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Name */}
          <div>
            <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
              Name *
            </label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Cold Outreach"
              className="mt-1"
              required
            />
          </div>

          {/* Channel */}
          <div>
            <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
              Channel
            </label>
            <div className="flex gap-2 mt-1">
              {(['email', 'linkedin', 'sms'] as const).map((ch) => (
                <button
                  key={ch}
                  type="button"
                  onClick={() => setChannel(ch)}
                  className={cn(
                    'px-3 py-1.5 rounded text-sm transition-colors capitalize',
                    channel === ch
                      ? 'bg-accent text-white'
                      : 'bg-surface border border-border text-muted-foreground hover:bg-elevated'
                  )}
                >
                  {ch}
                </button>
              ))}
            </div>
          </div>

          {/* Category */}
          <div>
            <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
              Category
            </label>
            <div className="flex gap-2 mt-1 flex-wrap">
              {(Object.entries(CATEGORY_LABELS) as [TemplateCategory, string][]).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setCategory(category === key ? '' : key)}
                  className={cn(
                    'px-3 py-1.5 rounded text-sm transition-colors',
                    category === key
                      ? 'bg-accent text-white'
                      : 'bg-surface border border-border text-muted-foreground hover:bg-elevated'
                  )}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {/* Subject (for email) */}
          {channel === 'email' && (
            <div>
              <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                Subject
              </label>
              <Input
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g., Interested in {{job.title}} at {{company.name}}"
                className="mt-1 font-mono text-sm"
              />
            </div>
          )}

          {/* Body */}
          <div>
            <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
              Body *
            </label>
            <textarea
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write your message here..."
              className="mt-1 w-full p-3 rounded-lg bg-surface border border-border text-foreground text-sm font-mono resize-none focus:outline-none focus:ring-2 focus:ring-accent"
              rows={8}
              required
            />
          </div>

          {/* Placeholders */}
          <div>
            <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
              Insert Placeholder
            </label>
            <div className="mt-1 flex flex-wrap gap-1">
              {placeholders.slice(0, 10).map((p) => (
                <button
                  key={p.key}
                  type="button"
                  onClick={() => insertPlaceholder(p.key)}
                  className="px-2 py-1 text-xs bg-elevated rounded text-muted-foreground hover:bg-surface transition-colors"
                  title={p.description}
                >
                  {`{{${p.key}}}`}
                </button>
              ))}
            </div>
          </div>
        </form>
      </DialogContent>

      <div className="flex items-center justify-end gap-2 p-6 border-t border-border">
        <Button variant="ghost" onClick={onClose} disabled={isSaving}>
          Cancel
        </Button>
        <Button
          onClick={handleSubmit}
          disabled={isSaving || !name.trim() || !body.trim()}
        >
          {isSaving ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Saving...
            </>
          ) : template ? (
            'Save Changes'
          ) : (
            'Create Template'
          )}
        </Button>
      </div>
    </Dialog>
  );
}
