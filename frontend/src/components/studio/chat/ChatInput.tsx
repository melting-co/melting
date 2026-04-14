import { useRef, type KeyboardEvent } from 'react';
import { SendHorizontal } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

interface ChatInputProps {
  onSend: (content: string) => void;
  disabled?: boolean;
  placeholder?: string;
  className?: string;
}

export function ChatInput({ onSend, disabled = false, placeholder = 'Message the agent...', className }: ChatInputProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleSend = () => {
    const content = textareaRef.current?.value.trim();
    if (!content || disabled) return;

    onSend(content);

    if (textareaRef.current) {
      textareaRef.current.value = '';
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleInput = () => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  };

  return (
    <div className={cn('flex items-end gap-2', className)}>
      <textarea
        ref={textareaRef}
        rows={1}
        disabled={disabled}
        placeholder={placeholder}
        onKeyDown={handleKeyDown}
        onInput={handleInput}
        className={cn(
          'flex-1 resize-none rounded-md border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground',
          'focus:border-accent focus:ring-1 focus:ring-accent focus:outline-none',
          'disabled:cursor-not-allowed disabled:opacity-50',
          'min-h-[36px] max-h-[160px] overflow-y-auto leading-5'
        )}
        style={{ outline: 'none' }}
      />
      <Button
        type="button"
        size="icon"
        variant="default"
        disabled={disabled}
        onClick={handleSend}
        className="h-9 w-9 shrink-0"
        aria-label="Send message"
      >
        <SendHorizontal className="h-4 w-4" />
      </Button>
    </div>
  );
}
