import { useState } from 'react';
import { Plus, X, ChevronDown, ChevronUp } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface ListItemEditorProps<T> {
  items: T[];
  onUpdate: (items: T[]) => void;
  renderItem: (item: T, index: number, onItemUpdate: (updates: Partial<T>) => void) => React.ReactNode;
  renderAddForm: (onAdd: (item: T) => void, onCancel: () => void) => React.ReactNode;
  getItemTitle: (item: T) => string;
  addButtonLabel: string;
  emptyMessage?: string;
}

export function ListItemEditor<T>({
  items,
  onUpdate,
  renderItem,
  renderAddForm,
  getItemTitle,
  addButtonLabel,
  emptyMessage = 'No items yet',
}: ListItemEditorProps<T>) {
  const [isAdding, setIsAdding] = useState(false);
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);

  const handleAdd = (item: T) => {
    onUpdate([...items, item]);
    setIsAdding(false);
  };

  const handleRemove = (index: number) => {
    const newItems = items.filter((_, i) => i !== index);
    onUpdate(newItems);
    if (expandedIndex === index) {
      setExpandedIndex(null);
    }
  };

  const handleItemUpdate = (index: number, updates: Partial<T>) => {
    const newItems = items.map((item, i) =>
      i === index ? { ...item, ...updates } : item
    );
    onUpdate(newItems);
  };

  const toggleExpand = (index: number) => {
    setExpandedIndex(expandedIndex === index ? null : index);
  };

  return (
    <div className="space-y-2">
      {items.length === 0 && !isAdding && (
        <p className="text-sm text-muted py-2">{emptyMessage}</p>
      )}

      {items.map((item, index) => (
        <div
          key={index}
          className="border border-border rounded-lg bg-elevated overflow-hidden"
        >
          <div
            className="flex items-center justify-between px-3 py-2 cursor-pointer hover:bg-surface/50"
            onClick={() => toggleExpand(index)}
          >
            <span className="text-sm font-medium truncate flex-1">
              {getItemTitle(item)}
            </span>
            <div className="flex items-center gap-1 ml-2">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-7 w-7 p-0"
                onClick={(e) => {
                  e.stopPropagation();
                  handleRemove(index);
                }}
              >
                <X className="h-4 w-4 text-muted hover:text-error" />
              </Button>
              {expandedIndex === index ? (
                <ChevronUp className="h-4 w-4 text-muted" />
              ) : (
                <ChevronDown className="h-4 w-4 text-muted" />
              )}
            </div>
          </div>

          {expandedIndex === index && (
            <div className="px-3 pb-3 pt-1 border-t border-border space-y-3">
              {renderItem(item, index, (updates) => handleItemUpdate(index, updates))}
            </div>
          )}
        </div>
      ))}

      {isAdding ? (
        <div className="border border-accent/50 rounded-lg p-3 bg-surface space-y-3">
          {renderAddForm(handleAdd, () => setIsAdding(false))}
        </div>
      ) : (
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => setIsAdding(true)}
          className="w-full"
        >
          <Plus className="h-4 w-4 mr-1" />
          {addButtonLabel}
        </Button>
      )}
    </div>
  );
}
