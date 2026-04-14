import type { ChatMessage } from '@/types';
import { cn } from '@/lib/utils';

interface UserMessageProps {
  message: ChatMessage;
  className?: string;
}

export function UserMessage({ message, className }: UserMessageProps) {
  return (
    <div className={cn('flex justify-end', className)}>
      <div className="max-w-[85%] rounded-2xl bg-accent/10 px-4 py-2.5 text-sm text-foreground">
        <p className="whitespace-pre-wrap break-words">{message.content}</p>
      </div>
    </div>
  );
}
