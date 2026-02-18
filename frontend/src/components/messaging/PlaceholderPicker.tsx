import { useState, useRef, useEffect } from 'react';
import { Braces, ChevronDown } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';

// Placeholder definitions matching backend template_renderer.py
const PLACEHOLDERS = {
  contact: [
    { key: 'contact.first_name', label: 'First Name' },
    { key: 'contact.last_name', label: 'Last Name' },
    { key: 'contact.name', label: 'Full Name' },
    { key: 'contact.email', label: 'Email' },
    { key: 'contact.title', label: 'Job Title' },
    { key: 'contact.linkedin', label: 'LinkedIn URL' },
  ],
  company: [
    { key: 'company.name', label: 'Company Name' },
    { key: 'company.website', label: 'Website' },
    { key: 'company.industry', label: 'Industry' },
    { key: 'company.location', label: 'Location' },
  ],
  user: [
    { key: 'user.first_name', label: 'Your First Name' },
    { key: 'user.last_name', label: 'Your Last Name' },
    { key: 'user.name', label: 'Your Full Name' },
    { key: 'user.email', label: 'Your Email' },
    { key: 'user.linkedin_url', label: 'Your LinkedIn URL' },
  ],
};

interface PlaceholderPickerProps {
  onSelect: (placeholder: string) => void;
  disabled?: boolean;
}

export function PlaceholderPicker({ onSelect, disabled }: PlaceholderPickerProps) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  // Close on click outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [isOpen]);

  // Close on escape
  useEffect(() => {
    function handleEscape(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    }

    if (isOpen) {
      document.addEventListener('keydown', handleEscape);
      return () => document.removeEventListener('keydown', handleEscape);
    }
  }, [isOpen]);

  const handleSelect = (key: string) => {
    onSelect(`{{${key}}}`);
    setIsOpen(false);
  };

  return (
    <div ref={containerRef} className="relative">
      <Button
        type="button"
        size="sm"
        variant="ghost"
        onClick={() => setIsOpen(!isOpen)}
        disabled={disabled}
        className="text-muted-foreground hover:text-foreground"
      >
        <Braces className="h-3.5 w-3.5 mr-1.5" />
        Insert
        <ChevronDown className={cn(
          "h-3 w-3 ml-1 transition-transform",
          isOpen && "rotate-180"
        )} />
      </Button>

      {isOpen && (
        <div className="absolute right-0 top-full mt-1 w-56 bg-elevated border border-border rounded-lg shadow-lg z-50 py-1 max-h-72 overflow-y-auto">
          {/* Contact placeholders */}
          <div className="px-2 py-1">
            <span className="text-[10px] font-medium text-muted-foreground uppercase tracking-wider">
              Contact
            </span>
          </div>
          {PLACEHOLDERS.contact.map((p) => (
            <button
              key={p.key}
              onClick={() => handleSelect(p.key)}
              className="w-full px-3 py-1.5 text-left text-sm hover:bg-surface transition-colors flex items-center justify-between group"
            >
              <span className="text-foreground">{p.label}</span>
              <code className="text-[10px] text-muted-foreground group-hover:text-muted-foreground font-mono">
                {`{{${p.key}}}`}
              </code>
            </button>
          ))}

          <div className="border-t border-border my-1" />

          {/* Company placeholders */}
          <div className="px-2 py-1">
            <span className="text-[10px] font-medium text-muted-foreground uppercase tracking-wider">
              Company
            </span>
          </div>
          {PLACEHOLDERS.company.map((p) => (
            <button
              key={p.key}
              onClick={() => handleSelect(p.key)}
              className="w-full px-3 py-1.5 text-left text-sm hover:bg-surface transition-colors flex items-center justify-between group"
            >
              <span className="text-foreground">{p.label}</span>
              <code className="text-[10px] text-muted-foreground group-hover:text-muted-foreground font-mono">
                {`{{${p.key}}}`}
              </code>
            </button>
          ))}

          <div className="border-t border-border my-1" />

          {/* User placeholders */}
          <div className="px-2 py-1">
            <span className="text-[10px] font-medium text-muted-foreground uppercase tracking-wider">
              You
            </span>
          </div>
          {PLACEHOLDERS.user.map((p) => (
            <button
              key={p.key}
              onClick={() => handleSelect(p.key)}
              className="w-full px-3 py-1.5 text-left text-sm hover:bg-surface transition-colors flex items-center justify-between group"
            >
              <span className="text-foreground">{p.label}</span>
              <code className="text-[10px] text-muted-foreground group-hover:text-muted-foreground font-mono">
                {`{{${p.key}}}`}
              </code>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
