import { useState, useRef, useEffect } from 'react';
import { ChevronDown, Check } from 'lucide-react';
import { cn } from '@/lib/utils';

interface FilterDropdownProps {
  label: string;
  options: string[];
  selectedValue: string | null;
  onSelect: (value: string | null) => void;
  placeholder?: string;
}

export function FilterDropdown({
  label,
  options,
  selectedValue,
  onSelect,
  placeholder = 'All',
}: FilterDropdownProps) {
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }

    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    }

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEscape);
    };
  }, []);

  const displayLabel = selectedValue || placeholder;
  const hasSelection = selectedValue !== null;

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className={cn(
          'flex items-center gap-1.5 px-3 py-1.5 text-sm rounded-md border transition-colors cursor-pointer',
          hasSelection
            ? 'border-accent bg-accent/10 text-accent'
            : 'border-border bg-surface text-secondary hover:text-primary hover:border-muted'
        )}
      >
        <span className="text-xs text-muted">{label}:</span>
        <span className="max-w-[120px] truncate">{displayLabel}</span>
        <ChevronDown className={cn('h-3.5 w-3.5 transition-transform', isOpen && 'rotate-180')} />
      </button>

      {isOpen && (
        <div className="absolute left-0 top-full mt-1 z-50 min-w-[160px] max-h-[240px] overflow-y-auto rounded-md border border-border bg-surface shadow-lg">
          <div className="py-1">
            {/* "All" option to clear filter */}
            <button
              onClick={() => {
                onSelect(null);
                setIsOpen(false);
              }}
              className={cn(
                'w-full px-3 py-1.5 text-left text-sm hover:bg-elevated transition-colors flex items-center justify-between cursor-pointer',
                !selectedValue && 'text-accent'
              )}
            >
              {placeholder}
              {!selectedValue && <Check className="h-3.5 w-3.5" />}
            </button>

            {options.length > 0 && <div className="border-t border-border my-1" />}

            {/* Filter options */}
            {options.map((option) => (
              <button
                key={option}
                onClick={() => {
                  onSelect(option);
                  setIsOpen(false);
                }}
                className={cn(
                  'w-full px-3 py-1.5 text-left text-sm hover:bg-elevated transition-colors flex items-center justify-between cursor-pointer',
                  selectedValue === option && 'text-accent'
                )}
              >
                <span className="truncate">{option}</span>
                {selectedValue === option && <Check className="h-3.5 w-3.5 flex-shrink-0 ml-2" />}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
