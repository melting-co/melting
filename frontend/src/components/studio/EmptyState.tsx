import { MessageSquare } from 'lucide-react';

export function EmptyState() {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-muted-foreground">
      <MessageSquare className="h-8 w-8 opacity-40" />
      <p className="text-sm">Start a conversation below</p>
    </div>
  );
}
