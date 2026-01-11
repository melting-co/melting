import { useState, useMemo } from 'react';
import { Search, Star, ChevronRight } from 'lucide-react';
import { Dialog, DialogHeader, DialogTitle, DialogContent, Input, Button } from '@/components/ui';
import { cn } from '@/lib/utils';

export interface Template {
  id: string;
  name: string;
  description: string;
  category: 'outreach' | 'followup' | 'thank_you' | 'general';
  subjectTemplate: string;
  bodyTemplate: string;
  isSystem: boolean;
  isFavorite: boolean;
}

interface TemplateSelectorProps {
  open: boolean;
  onClose: () => void;
  onSelect: (template: Template) => void;
  templates?: Template[];
}

// Mock templates for demo
const mockTemplates: Template[] = [
  {
    id: 'cold_outreach',
    name: 'Cold Outreach',
    description: 'Professional intro for first contact with someone at a target company',
    category: 'outreach',
    subjectTemplate: 'Interested in {{job.title}} at {{company.name}}',
    bodyTemplate: `Hi {{contact.first_name}},

I came across {{company.name}} while researching companies in the {{company.industry}} space, and I was impressed by your work on [specific project/initiative].

With my background in [your expertise], I'd love to learn more about opportunities on your team.

Would you have 15 minutes for a quick chat?

Best,
{{user.name}}`,
    isSystem: true,
    isFavorite: true,
  },
  {
    id: 'followup_1',
    name: 'First Follow-up',
    description: 'Gentle nudge after no response to initial outreach',
    category: 'followup',
    subjectTemplate: 'Re: {{original_subject}}',
    bodyTemplate: `Hi {{contact.first_name}},

I wanted to follow up on my previous note. I understand you're busy, but I'd still love the opportunity to connect briefly about {{company.name}}.

Would next week work for a quick 10-minute call?

Best,
{{user.name}}`,
    isSystem: true,
    isFavorite: false,
  },
  {
    id: 'followup_final',
    name: 'Final Follow-up',
    description: 'Last attempt before closing the loop',
    category: 'followup',
    subjectTemplate: 'Re: {{original_subject}}',
    bodyTemplate: `Hi {{contact.first_name}},

I know how hectic things can get, so I wanted to send one final note. If the timing isn't right, no worries at all.

If things change in the future, I'd love to reconnect. Feel free to reach out anytime.

Best,
{{user.name}}`,
    isSystem: true,
    isFavorite: false,
  },
  {
    id: 'thank_you',
    name: 'Thank You - Interview',
    description: 'Post-interview gratitude and reinforcement',
    category: 'thank_you',
    subjectTemplate: 'Thank you for your time',
    bodyTemplate: `Hi {{contact.first_name}},

Thank you so much for taking the time to meet with me today. I really enjoyed learning more about {{company.name}} and the exciting work your team is doing.

Our conversation about [specific topic discussed] particularly resonated with me, and I'm even more excited about the opportunity to contribute to your team.

Please don't hesitate to reach out if you need any additional information from me.

Best,
{{user.name}}`,
    isSystem: true,
    isFavorite: false,
  },
];

const CATEGORY_LABELS: Record<string, string> = {
  outreach: 'Outreach',
  followup: 'Follow-up',
  thank_you: 'Thank You',
  general: 'General',
};

export function TemplateSelector({
  open,
  onClose,
  onSelect,
  templates = mockTemplates,
}: TemplateSelectorProps) {
  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [showFavoritesOnly, setShowFavoritesOnly] = useState(false);
  const [previewTemplate, setPreviewTemplate] = useState<Template | null>(null);

  const filteredTemplates = useMemo(() => {
    return templates.filter((t) => {
      const matchesSearch =
        !search ||
        t.name.toLowerCase().includes(search.toLowerCase()) ||
        t.description.toLowerCase().includes(search.toLowerCase());
      const matchesCategory =
        !selectedCategory || t.category === selectedCategory;
      const matchesFavorites = !showFavoritesOnly || t.isFavorite;
      return matchesSearch && matchesCategory && matchesFavorites;
    });
  }, [templates, search, selectedCategory, showFavoritesOnly]);

  const systemTemplates = filteredTemplates.filter((t) => t.isSystem);
  const userTemplates = filteredTemplates.filter((t) => !t.isSystem);

  const handleSelect = (template: Template) => {
    onSelect(template);
    onClose();
  };

  if (previewTemplate) {
    return (
      <Dialog open={open} onClose={onClose} position="right">
        <DialogHeader onClose={() => setPreviewTemplate(null)}>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setPreviewTemplate(null)}
              className="text-muted hover:text-secondary"
            >
              <ChevronRight className="h-4 w-4 rotate-180" />
            </button>
            <DialogTitle>{previewTemplate.name}</DialogTitle>
          </div>
          <p className="text-sm text-secondary mt-1">
            {previewTemplate.description}
          </p>
        </DialogHeader>

        <DialogContent>
          <div className="space-y-4">
            <div>
              <label className="text-xs font-medium text-muted uppercase tracking-wide">
                Subject
              </label>
              <div className="mt-1 p-3 rounded-lg bg-surface border border-border">
                <p className="text-sm text-primary font-mono">
                  {previewTemplate.subjectTemplate}
                </p>
              </div>
            </div>

            <div>
              <label className="text-xs font-medium text-muted uppercase tracking-wide">
                Body
              </label>
              <div className="mt-1 p-3 rounded-lg bg-surface border border-border">
                <pre className="text-sm text-primary whitespace-pre-wrap font-sans">
                  {previewTemplate.bodyTemplate}
                </pre>
              </div>
            </div>

            <div>
              <label className="text-xs font-medium text-muted uppercase tracking-wide">
                Available Variables
              </label>
              <div className="mt-1 flex flex-wrap gap-2">
                {[
                  '{{contact.first_name}}',
                  '{{contact.last_name}}',
                  '{{company.name}}',
                  '{{company.industry}}',
                  '{{job.title}}',
                  '{{user.name}}',
                ].map((variable) => (
                  <code
                    key={variable}
                    className="px-2 py-1 text-xs bg-elevated rounded text-secondary"
                  >
                    {variable}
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
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search templates..."
              className="pl-9"
            />
          </div>

          {/* Filters */}
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowFavoritesOnly(!showFavoritesOnly)}
              className={cn(
                'flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm transition-colors',
                showFavoritesOnly
                  ? 'bg-accent text-white'
                  : 'bg-surface border border-border text-secondary hover:bg-elevated'
              )}
            >
              <Star
                className={cn(
                  'h-3.5 w-3.5',
                  showFavoritesOnly && 'fill-current'
                )}
              />
              Favorites
            </button>
            {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
              <button
                key={key}
                onClick={() =>
                  setSelectedCategory(selectedCategory === key ? null : key)
                }
                className={cn(
                  'px-3 py-1.5 rounded-full text-sm transition-colors',
                  selectedCategory === key
                    ? 'bg-accent text-white'
                    : 'bg-surface border border-border text-secondary hover:bg-elevated'
                )}
              >
                {label}
              </button>
            ))}
          </div>

          {/* System Templates */}
          {systemTemplates.length > 0 && (
            <div>
              <h3 className="text-xs font-medium text-muted uppercase tracking-wide mb-2">
                System Templates
              </h3>
              <div className="space-y-2">
                {systemTemplates.map((template) => (
                  <TemplateCard
                    key={template.id}
                    template={template}
                    onSelect={() => handleSelect(template)}
                    onPreview={() => setPreviewTemplate(template)}
                  />
                ))}
              </div>
            </div>
          )}

          {/* User Templates */}
          {userTemplates.length > 0 && (
            <div>
              <h3 className="text-xs font-medium text-muted uppercase tracking-wide mb-2">
                Your Templates
              </h3>
              <div className="space-y-2">
                {userTemplates.map((template) => (
                  <TemplateCard
                    key={template.id}
                    template={template}
                    onSelect={() => handleSelect(template)}
                    onPreview={() => setPreviewTemplate(template)}
                    showActions
                  />
                ))}
              </div>
            </div>
          )}

          {filteredTemplates.length === 0 && (
            <div className="text-center py-8">
              <p className="text-secondary">No templates found</p>
              <p className="text-sm text-muted mt-1">
                Try adjusting your search or filters
              </p>
            </div>
          )}
        </div>
      </DialogContent>

      <div className="p-6 border-t border-border">
        <Button variant="secondary" className="w-full">
          + Create New Template
        </Button>
      </div>
    </Dialog>
  );
}

interface TemplateCardProps {
  template: Template;
  onSelect: () => void;
  onPreview: () => void;
  showActions?: boolean;
}

function TemplateCard({
  template,
  onSelect,
  onPreview,
  showActions,
}: TemplateCardProps) {
  return (
    <div
      onClick={onSelect}
      className="p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors cursor-pointer group"
    >
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-2">
          {template.isFavorite && (
            <Star className="h-4 w-4 text-accent fill-current" />
          )}
          <h4 className="text-sm font-medium text-primary">{template.name}</h4>
        </div>
        <button
          onClick={(e) => {
            e.stopPropagation();
            onPreview();
          }}
          className="text-xs text-accent hover:text-accent-hover opacity-0 group-hover:opacity-100 transition-opacity"
        >
          Preview
        </button>
      </div>
      <p className="text-xs text-secondary mt-1">{template.description}</p>
      {showActions && (
        <div className="flex items-center gap-2 mt-2 opacity-0 group-hover:opacity-100 transition-opacity">
          <button
            onClick={(e) => {
              e.stopPropagation();
              // TODO: Edit template
            }}
            className="text-xs text-muted hover:text-secondary"
          >
            Edit
          </button>
          <button
            onClick={(e) => {
              e.stopPropagation();
              // TODO: Delete template
            }}
            className="text-xs text-error hover:text-error/80"
          >
            Delete
          </button>
        </div>
      )}
    </div>
  );
}
