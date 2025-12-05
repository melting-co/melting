import { useState } from 'react';
import { Search, Star, FileText } from 'lucide-react';
import { TemplateCard } from './TemplateCard';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import type { EmailTemplate, TemplateCategory } from '@/types/templates';
import { cn } from '@/lib/utils';

interface TemplatesListProps {
  userTemplates: EmailTemplate[];
  systemTemplates: EmailTemplate[];
  categories: TemplateCategory[];
  isLoading: boolean;
  isAdmin?: boolean;
  onEdit: (template: EmailTemplate) => void;
  onDelete: (templateId: string) => void;
  onDuplicate: (templateId: string) => void;
  onToggleFavorite: (templateId: string) => void;
  onPreview: () => void;
  onSearch: (search: string) => void;
  onCategoryFilter: (category: TemplateCategory | undefined) => void;
  onFavoritesFilter: (favoritesOnly: boolean) => void;
  selectedCategory?: TemplateCategory;
  favoritesOnly: boolean;
  searchQuery: string;
}

type TabType = 'my' | 'platform';

const CATEGORY_LABELS: Record<TemplateCategory, string> = {
  outreach: 'Outreach',
  followup: 'Follow-up',
  thank_you: 'Thank You',
  general: 'General',
};

export function TemplatesList({
  userTemplates,
  systemTemplates,
  categories,
  isLoading,
  isAdmin = false,
  onEdit,
  onDelete,
  onDuplicate,
  onToggleFavorite,
  onPreview,
  onSearch,
  onCategoryFilter,
  onFavoritesFilter,
  selectedCategory,
  favoritesOnly,
  searchQuery,
}: TemplatesListProps) {
  const [activeTab, setActiveTab] = useState<TabType>('my');

  const templates = activeTab === 'my' ? userTemplates : systemTemplates;
  const isEmpty = templates.length === 0;

  return (
    <div className="space-y-4">
      {/* Tabs */}
      <div className="flex items-center gap-1 border-b border-border">
        <button
          className={cn(
            'px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors',
            activeTab === 'my'
              ? 'border-accent text-accent'
              : 'border-transparent text-secondary hover:text-primary'
          )}
          onClick={() => setActiveTab('my')}
        >
          My Templates
          {userTemplates.length > 0 && (
            <span className="ml-2 text-xs bg-elevated px-1.5 py-0.5 rounded">
              {userTemplates.length}
            </span>
          )}
        </button>
        <button
          className={cn(
            'px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors',
            activeTab === 'platform'
              ? 'border-accent text-accent'
              : 'border-transparent text-secondary hover:text-primary'
          )}
          onClick={() => setActiveTab('platform')}
        >
          Platform Templates
          {systemTemplates.length > 0 && (
            <span className="ml-2 text-xs bg-elevated px-1.5 py-0.5 rounded">
              {systemTemplates.length}
            </span>
          )}
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        {/* Search */}
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearch(e.target.value)}
            placeholder="Search templates..."
            className={cn(
              'w-full h-9 pl-9 pr-3 rounded-md border border-border bg-surface text-sm text-primary placeholder:text-muted',
              'focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 focus:ring-offset-background'
            )}
          />
        </div>

        {/* Category filter */}
        <select
          value={selectedCategory || ''}
          onChange={(e) => onCategoryFilter(e.target.value as TemplateCategory || undefined)}
          className={cn(
            'h-9 px-3 rounded-md border border-border bg-surface text-sm text-primary',
            'focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 focus:ring-offset-background'
          )}
        >
          <option value="">All Categories</option>
          {categories.map((cat) => (
            <option key={cat} value={cat}>
              {CATEGORY_LABELS[cat]}
            </option>
          ))}
        </select>

        {/* Favorites filter */}
        <Button
          variant={favoritesOnly ? 'default' : 'outline'}
          size="sm"
          onClick={() => onFavoritesFilter(!favoritesOnly)}
          className="h-9"
        >
          <Star className={cn('h-4 w-4 mr-1.5', favoritesOnly && 'fill-current')} />
          Favorites
        </Button>
      </div>

      {/* Loading state */}
      {isLoading && (
        <div className="flex items-center justify-center py-12">
          <Spinner className="h-8 w-8" />
        </div>
      )}

      {/* Empty state */}
      {!isLoading && isEmpty && (
        <div className="flex flex-col items-center justify-center py-12 text-center">
          <div className="h-12 w-12 rounded-full bg-elevated flex items-center justify-center mb-4">
            <FileText className="h-6 w-6 text-muted" />
          </div>
          <h3 className="text-lg font-medium text-primary mb-1">
            {activeTab === 'my' ? 'No templates yet' : 'No platform templates'}
          </h3>
          <p className="text-sm text-secondary max-w-sm">
            {activeTab === 'my'
              ? 'Create your first template to save time when composing messages.'
              : searchQuery || selectedCategory || favoritesOnly
              ? 'No templates match your filters. Try adjusting your search.'
              : 'Platform templates will appear here.'}
          </p>
        </div>
      )}

      {/* Template list */}
      {!isLoading && !isEmpty && (
        <div className="space-y-3">
          {templates.map((template) => (
            <TemplateCard
              key={template.id}
              template={template}
              isAdmin={isAdmin}
              onEdit={onEdit}
              onDelete={onDelete}
              onDuplicate={onDuplicate}
              onToggleFavorite={onToggleFavorite}
              onPreview={onPreview}
            />
          ))}
        </div>
      )}
    </div>
  );
}
