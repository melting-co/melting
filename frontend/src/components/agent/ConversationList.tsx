import { useEffect, useState, useRef } from 'react';
import { MessageSquare, Trash2, Loader2, Pencil } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { Conversation } from '@/hooks/useConversations';

interface ConversationListProps {
  conversations: Conversation[];
  currentConversationId: string | null;
  isLoading: boolean;
  onSelect: (conversationId: string) => void;
  onUpdateTitle: (conversationId: string, title: string) => Promise<boolean>;
  onDelete: (conversationId: string) => void;
  onFetch: () => void;
}

export function ConversationList({
  conversations,
  currentConversationId,
  isLoading,
  onSelect,
  onUpdateTitle,
  onDelete,
  onFetch,
}: ConversationListProps) {
  // Fetch conversations on mount
  useEffect(() => {
    onFetch();
  }, [onFetch]);

  if (isLoading && conversations.length === 0) {
    return (
      <div className="p-4 flex items-center justify-center">
        <Loader2 className="h-4 w-4 animate-spin text-secondary" />
      </div>
    );
  }

  if (conversations.length === 0) {
    return (
      <div className="p-4 text-center text-sm text-secondary">
        No previous conversations
      </div>
    );
  }

  return (
    <div className="divide-y divide-border">
      {conversations.map((conversation) => (
        <ConversationItem
          key={conversation.id}
          conversation={conversation}
          isActive={conversation.id === currentConversationId}
          onSelect={() => onSelect(conversation.id)}
          onUpdateTitle={(title) => onUpdateTitle(conversation.id, title)}
          onDelete={() => onDelete(conversation.id)}
        />
      ))}
    </div>
  );
}

interface ConversationItemProps {
  conversation: Conversation;
  isActive: boolean;
  onSelect: () => void;
  onUpdateTitle: (title: string) => Promise<boolean>;
  onDelete: () => void;
}

function ConversationItem({
  conversation,
  isActive,
  onSelect,
  onUpdateTitle,
  onDelete,
}: ConversationItemProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [editValue, setEditValue] = useState(conversation.title || '');
  const inputRef = useRef<HTMLInputElement>(null);

  const handleDelete = (e: React.MouseEvent) => {
    e.stopPropagation();
    onDelete();
  };

  const handleEdit = (e: React.MouseEvent) => {
    e.stopPropagation();
    setEditValue(conversation.title || '');
    setIsEditing(true);
  };

  const handleSave = async () => {
    const trimmed = editValue.trim();
    if (trimmed && trimmed !== conversation.title) {
      await onUpdateTitle(trimmed);
    }
    setIsEditing(false);
  };

  const handleCancel = () => {
    setEditValue(conversation.title || '');
    setIsEditing(false);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSave();
    } else if (e.key === 'Escape') {
      handleCancel();
    }
  };

  // Focus input when editing starts
  useEffect(() => {
    if (isEditing && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [isEditing]);

  return (
    <div
      className={`
        group flex items-center justify-between p-3 cursor-pointer
        hover:bg-elevated/50 transition-colors
        ${isActive ? 'bg-accent/10 border-l-2 border-accent' : ''}
      `}
      onClick={isEditing ? undefined : onSelect}
    >
      <div className="flex items-center gap-2 min-w-0 flex-1">
        <MessageSquare className="h-4 w-4 text-secondary flex-shrink-0" />
        <div className="min-w-0 flex-1">
          {isEditing ? (
            <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
              <input
                ref={inputRef}
                type="text"
                value={editValue}
                onChange={(e) => setEditValue(e.target.value)}
                onKeyDown={handleKeyDown}
                onBlur={handleSave}
                className="text-sm font-medium bg-background border border-border rounded px-2 py-0.5 w-full focus:outline-none focus:ring-1 focus:ring-accent"
                placeholder="Enter title..."
              />
            </div>
          ) : (
            <>
              <p className="text-sm font-medium text-primary truncate">
                {conversation.title || 'Conversation'}
              </p>
              <p className="text-xs text-muted">
                {formatRelativeDate(conversation.updated_at)}
                {conversation.message_count > 0 && (
                  <span className="ml-2">
                    {conversation.message_count} message{conversation.message_count !== 1 ? 's' : ''}
                  </span>
                )}
              </p>
            </>
          )}
        </div>
      </div>
      {!isEditing && (
        <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100">
          <Button
            variant="ghost"
            size="sm"
            className="h-7 w-7 p-0 hover:text-accent"
            onClick={handleEdit}
            title="Edit title"
          >
            <Pencil className="h-3.5 w-3.5" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="h-7 w-7 p-0 hover:text-error"
            onClick={handleDelete}
            title="Delete conversation"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      )}
    </div>
  );
}

function formatRelativeDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays === 0) {
    const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
    if (diffHours === 0) {
      const diffMins = Math.floor(diffMs / (1000 * 60));
      if (diffMins < 1) return 'Just now';
      return `${diffMins}m ago`;
    }
    return `${diffHours}h ago`;
  }
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays}d ago`;

  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}
