import { useState } from 'react';
import { HelpCircle, Copy, Check, User, Users, Building2, Briefcase } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { PlaceholderDefinition } from '@/types/templates';
import { cn } from '@/lib/utils';

interface PlaceholderHelpProps {
  placeholders: PlaceholderDefinition[];
  onInsert?: (placeholder: string) => void;
}

const CATEGORY_ICONS = {
  user: User,
  contact: Users,
  company: Building2,
  job: Briefcase,
} as const;

const CATEGORY_LABELS = {
  user: 'User',
  contact: 'Contact',
  company: 'Company',
  job: 'Job',
} as const;

export function PlaceholderHelp({ placeholders, onInsert }: PlaceholderHelpProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  // Group placeholders by category
  const groupedPlaceholders = placeholders.reduce<Record<string, PlaceholderDefinition[]>>((acc, p) => {
    const category = p.category;
    if (!acc[category]) {
      acc[category] = [];
    }
    acc[category]!.push(p);
    return acc;
  }, {});

  const handleCopy = async (key: string) => {
    const placeholder = `{{${key}}}`;
    await navigator.clipboard.writeText(placeholder);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleInsert = (key: string) => {
    const placeholder = `{{${key}}}`;
    onInsert?.(placeholder);
  };

  return (
    <div className="relative">
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="h-8 px-2 text-secondary hover:text-primary"
        onClick={() => setIsOpen(!isOpen)}
      >
        <HelpCircle className="h-4 w-4 mr-1" />
        Placeholders
      </Button>

      {isOpen && (
        <>
          {/* Backdrop */}
          <div
            className="fixed inset-0 z-40"
            onClick={() => setIsOpen(false)}
          />

          {/* Popover */}
          <div className="absolute right-0 top-full mt-2 z-50 w-80 max-h-96 overflow-auto rounded-lg border border-border bg-surface shadow-lg">
            <div className="p-3 border-b border-border">
              <h4 className="font-medium text-primary">Available Placeholders</h4>
              <p className="text-xs text-secondary mt-1">
                Click to {onInsert ? 'insert' : 'copy'} a placeholder
              </p>
            </div>

            <div className="p-2">
              {Object.entries(groupedPlaceholders).map(([category, items]) => {
                const Icon = CATEGORY_ICONS[category as keyof typeof CATEGORY_ICONS] || HelpCircle;
                const label = CATEGORY_LABELS[category as keyof typeof CATEGORY_LABELS] || category;

                return (
                  <div key={category} className="mb-3 last:mb-0">
                    <div className="flex items-center gap-2 px-2 py-1.5 text-xs font-medium text-secondary uppercase tracking-wider">
                      <Icon className="h-3.5 w-3.5" />
                      {label}
                    </div>
                    <div className="space-y-1">
                      {items.map((p) => (
                        <button
                          key={p.key}
                          type="button"
                          className={cn(
                            'w-full text-left px-2 py-1.5 rounded-md text-sm',
                            'hover:bg-elevated transition-colors',
                            'flex items-center justify-between gap-2'
                          )}
                          onClick={() => (onInsert ? handleInsert(p.key) : handleCopy(p.key))}
                        >
                          <div className="flex-1 min-w-0">
                            <code className="text-accent text-xs">{`{{${p.key}}}`}</code>
                            <p className="text-xs text-secondary truncate">{p.description}</p>
                            <p className="text-xs text-muted truncate">e.g., {p.sample_value}</p>
                          </div>
                          <div className="flex-shrink-0">
                            {copiedKey === p.key ? (
                              <Check className="h-4 w-4 text-success" />
                            ) : (
                              <Copy className="h-4 w-4 text-muted hover:text-secondary" />
                            )}
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </>
      )}
    </div>
  );
}

// Inline placeholder chips that can be shown below textarea
interface PlaceholderChipsProps {
  placeholders: PlaceholderDefinition[];
  onInsert: (placeholder: string) => void;
  maxVisible?: number;
}

export function PlaceholderChips({ placeholders, onInsert, maxVisible = 8 }: PlaceholderChipsProps) {
  const visiblePlaceholders = placeholders.slice(0, maxVisible);
  const hasMore = placeholders.length > maxVisible;

  return (
    <div className="flex flex-wrap gap-1.5 mt-2">
      {visiblePlaceholders.map((p) => (
        <button
          key={p.key}
          type="button"
          className={cn(
            'px-2 py-0.5 rounded text-xs',
            'bg-elevated hover:bg-accent/20 text-secondary hover:text-accent',
            'transition-colors cursor-pointer'
          )}
          onClick={() => onInsert(`{{${p.key}}}`)}
          title={`${p.description} (e.g., ${p.sample_value})`}
        >
          {`{{${p.key}}}`}
        </button>
      ))}
      {hasMore && (
        <span className="px-2 py-0.5 text-xs text-muted">
          +{placeholders.length - maxVisible} more
        </span>
      )}
    </div>
  );
}
