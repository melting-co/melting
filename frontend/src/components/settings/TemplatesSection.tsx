import { useState } from 'react';
import { Plus } from 'lucide-react';
import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { TemplatesList } from '@/components/templates/TemplatesList';
import { TemplateFormModal } from '@/components/templates/TemplateFormModal';
import { useTemplates } from '@/hooks/useTemplates';
import type { EmailTemplate, TemplateCategory, CreateTemplateRequest, UpdateTemplateRequest } from '@/types/templates';

interface TemplatesSectionProps {
  isAdmin?: boolean;
}

export function TemplatesSection({ isAdmin = false }: TemplatesSectionProps) {
  const {
    userTemplates,
    systemTemplates,
    placeholders,
    categories,
    isLoading,
    error,
    updateParams,
    createTemplate,
    updateTemplate,
    deleteTemplate,
    duplicateTemplate,
    toggleFavorite,
    previewContent,
  } = useTemplates();

  // Modal state
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingTemplate, setEditingTemplate] = useState<EmailTemplate | null>(null);
  const [deleteConfirmId, setDeleteConfirmId] = useState<string | null>(null);

  // Filter state
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<TemplateCategory | undefined>();
  const [favoritesOnly, setFavoritesOnly] = useState(false);

  const handleCreateNew = () => {
    setEditingTemplate(null);
    setIsModalOpen(true);
  };

  const handleEdit = (template: EmailTemplate) => {
    setEditingTemplate(template);
    setIsModalOpen(true);
  };

  const handleSave = async (data: CreateTemplateRequest | UpdateTemplateRequest) => {
    if (editingTemplate) {
      return updateTemplate(editingTemplate.id, data as UpdateTemplateRequest);
    }
    return createTemplate(data as CreateTemplateRequest);
  };

  const handleDelete = async (templateId: string) => {
    if (deleteConfirmId === templateId) {
      await deleteTemplate(templateId);
      setDeleteConfirmId(null);
    } else {
      setDeleteConfirmId(templateId);
      // Reset confirmation after 3 seconds
      setTimeout(() => setDeleteConfirmId(null), 3000);
    }
  };

  const handleDuplicate = async (templateId: string) => {
    await duplicateTemplate(templateId);
  };

  const handleToggleFavorite = async (templateId: string) => {
    await toggleFavorite(templateId);
  };

  const handlePreview = () => {
    // Card expansion handles preview. A future enhancement could open a preview modal.
  };

  const handlePreviewContent = async (subject: string, body: string) => {
    return previewContent(subject, body, { use_sample_data: true });
  };

  const handleSearch = (query: string) => {
    setSearchQuery(query);
    updateParams({ search: query || undefined });
  };

  const handleCategoryFilter = (category: TemplateCategory | undefined) => {
    setSelectedCategory(category);
    updateParams({ category });
  };

  const handleFavoritesFilter = (only: boolean) => {
    setFavoritesOnly(only);
    updateParams({ favorites_only: only });
  };

  if (isLoading && !userTemplates.length && !systemTemplates.length) {
    return (
      <CollapsibleCard title="Email Templates">
        <div className="flex items-center justify-center py-12">
          <Spinner size="md" />
        </div>
      </CollapsibleCard>
    );
  }

  return (
    <>
      <CollapsibleCard
        title="Email Templates"
        headerActions={
          <Button onClick={handleCreateNew} size="sm">
            <Plus className="h-4 w-4 mr-1.5" />
            New Template
          </Button>
        }
      >
        {error && (
          <div className="rounded-md bg-error/10 border border-error/20 p-3 text-sm text-error mb-4">
            {error}
          </div>
        )}

        <TemplatesList
          userTemplates={userTemplates}
          systemTemplates={systemTemplates}
          categories={categories}
          isLoading={isLoading}
          isAdmin={isAdmin}
          onEdit={handleEdit}
          onDelete={handleDelete}
          onDuplicate={handleDuplicate}
          onToggleFavorite={handleToggleFavorite}
          onPreview={handlePreview}
          onSearch={handleSearch}
          onCategoryFilter={handleCategoryFilter}
          onFavoritesFilter={handleFavoritesFilter}
          selectedCategory={selectedCategory}
          favoritesOnly={favoritesOnly}
          searchQuery={searchQuery}
        />
      </CollapsibleCard>

      <TemplateFormModal
        isOpen={isModalOpen}
        onClose={() => {
          setIsModalOpen(false);
          setEditingTemplate(null);
        }}
        onSave={handleSave}
        onPreview={handlePreviewContent}
        template={editingTemplate}
        categories={categories}
        placeholders={placeholders}
        isAdmin={isAdmin}
      />
    </>
  );
}
