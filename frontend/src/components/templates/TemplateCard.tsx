import { useState } from 'react';
import { FileText, Star, Copy, Pencil, Trash2, ChevronDown, ChevronUp, Eye } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import type { EmailTemplate, TemplateCategory } from '@/types/templates';
import { cn } from '@/lib/utils';

interface TemplateCardProps {
  template: EmailTemplate;
  isAdmin?: boolean;
  onEdit?: (template: EmailTemplate) => void;
  onDelete?: (templateId: string) => void;
  onDuplicate?: (templateId: string) => void;
  onToggleFavorite?: (templateId: string) => void;
  onPreview?: () => void;
}

const CATEGORY_LABELS: Record<TemplateCategory, string> = {
  outreach: 'Outreach',
  followup: 'Follow-up',
  thank_you: 'Thank You',
  general: 'General',
};

function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return 'just now';
  if (diffMins < 60) return `${diffMins} min ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString();
}

export function TemplateCard({
  template,
  isAdmin = false,
  onEdit,
  onDelete,
  onDuplicate,
  onToggleFavorite,
  onPreview,
}: TemplateCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  const isUserTemplate = !template.is_system;
  // Admins can edit and delete system templates
  const canEdit = isUserTemplate || isAdmin;
  const canDelete = isUserTemplate || isAdmin;

  const handleEdit = (e: React.MouseEvent) => {
    e.stopPropagation();
    onEdit?.(template);
  };

  const handleDelete = (e: React.MouseEvent) => {
    e.stopPropagation();
    onDelete?.(template.id);
  };

  const handleDuplicate = (e: React.MouseEvent) => {
    e.stopPropagation();
    onDuplicate?.(template.id);
  };

  const handleToggleFavorite = (e: React.MouseEvent) => {
    e.stopPropagation();
    onToggleFavorite?.(template.id);
  };

  const handlePreview = (e: React.MouseEvent) => {
    e.stopPropagation();
    // Toggle expansion to show preview
    setIsExpanded(!isExpanded);
    onPreview?.();
  };

  return (
    <Card
      className="hover:bg-elevated/50 transition-colors cursor-pointer"
      onClick={() => setIsExpanded(!isExpanded)}
    >
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          {/* Icon */}
          <div className="h-10 w-10 rounded-full bg-accent/20 flex items-center justify-center flex-shrink-0">
            <FileText className="h-5 w-5 text-accent" />
          </div>

          {/* Content */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-medium text-primary truncate">{template.name}</span>
              {template.is_favorite && (
                <Star className="h-4 w-4 text-warning fill-warning flex-shrink-0" />
              )}
            </div>
            {template.description && (
              <p className="text-sm text-secondary mt-1 truncate">{template.description}</p>
            )}
            <p className="text-sm text-muted mt-1 truncate">
              Subject: {template.subject_template}
            </p>
            <div className="flex items-center gap-2 mt-2 flex-wrap">
              <Badge variant="secondary" className="text-xs">
                {CATEGORY_LABELS[template.category]}
              </Badge>
              {template.is_system ? (
                <Badge variant="outline" className="text-xs">
                  Platform
                </Badge>
              ) : (
                <Badge variant="default" className="text-xs">
                  My Template
                </Badge>
              )}
              <span className="text-xs text-muted">
                {formatRelativeTime(template.updated_at)}
              </span>
            </div>
          </div>

          {/* Actions */}
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="sm"
              className={cn(
                'h-8 w-8 p-0',
                template.is_favorite ? 'text-warning' : 'text-secondary hover:text-warning'
              )}
              onClick={handleToggleFavorite}
              title={template.is_favorite ? 'Remove from favorites' : 'Add to favorites'}
            >
              <Star className={cn('h-4 w-4', template.is_favorite && 'fill-warning')} />
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="h-8 w-8 p-0"
              onClick={handlePreview}
              title="Preview template"
            >
              <Eye className="h-4 w-4" />
            </Button>
            {canEdit && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 w-8 p-0"
                onClick={handleEdit}
                title="Edit template"
              >
                <Pencil className="h-4 w-4" />
              </Button>
            )}
            <Button
              variant="ghost"
              size="sm"
              className="h-8 w-8 p-0"
              onClick={handleDuplicate}
              title="Duplicate template"
            >
              <Copy className="h-4 w-4" />
            </Button>
            {canDelete && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 w-8 p-0 hover:text-error"
                onClick={handleDelete}
                title="Delete template"
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            )}
            <button
              className="text-secondary hover:text-primary p-1"
              onClick={(e) => {
                e.stopPropagation();
                setIsExpanded(!isExpanded);
              }}
            >
              {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Expanded Body */}
        {isExpanded && (
          <div className="mt-4 pt-4 border-t border-border">
            <div className="space-y-3">
              <div>
                <p className="text-xs font-medium text-secondary mb-1">Subject</p>
                <div className="bg-elevated/50 rounded-lg p-3">
                  <p className="text-sm text-primary">{template.subject_template}</p>
                </div>
              </div>
              <div>
                <p className="text-xs font-medium text-secondary mb-1">Body</p>
                <div className="bg-elevated/50 rounded-lg p-3">
                  <pre className="text-sm text-primary whitespace-pre-wrap font-sans">
                    {template.body_template}
                  </pre>
                </div>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
