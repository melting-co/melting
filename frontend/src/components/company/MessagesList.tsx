import { useState } from 'react';
import { Mail } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { EmptyState } from '@/components/shared/EmptyState';
import { MessageCard } from './MessageCard';
import { EditMessageModal } from './EditMessageModal';
import { useMessages } from '@/hooks/useMessages';
import { useToast } from '@/contexts/ToastContext';
import type { Message } from '@/types/message';
import { cn } from '@/lib/utils';

interface MessagesListProps {
  companyId: string;
  isLoading: boolean;
}

type ViewTab = 'drafts' | 'sent';

export function MessagesList({ companyId, isLoading: externalLoading }: MessagesListProps) {
  const [activeTab, setActiveTab] = useState<ViewTab>('drafts');
  const [editingMessage, setEditingMessage] = useState<Message | null>(null);
  const { toast } = useToast();

  const { drafts, sentMessages, isLoading, updateMessage, deleteMessage } = useMessages(companyId);

  const displayMessages = activeTab === 'drafts' ? drafts : sentMessages;
  const loading = externalLoading || isLoading;

  const handleEdit = (message: Message) => {
    setEditingMessage(message);
  };

  const handleSave = async (messageId: string, data: { subject: string; body_text: string }) => {
    try {
      await updateMessage(messageId, data);
      toast({ title: 'Draft updated', variant: 'default' });
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to update draft';
      toast({ title: 'Error', description: message, variant: 'error' });
      throw err;
    }
  };

  const handleDelete = async (messageId: string) => {
    try {
      await deleteMessage(messageId);
      toast({ title: 'Draft deleted', variant: 'default' });
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to delete draft';
      toast({ title: 'Error', description: message, variant: 'error' });
    }
  };

  if (loading) {
    return (
      <div className="space-y-3">
        {[1, 2, 3].map((i) => (
          <Card key={i} className="animate-pulse">
            <CardContent className="p-4">
              <div className="flex items-center gap-3">
                <div className="h-10 w-10 bg-elevated rounded-full" />
                <div className="flex-1">
                  <div className="h-5 bg-elevated rounded w-1/3 mb-2" />
                  <div className="h-4 bg-elevated rounded w-1/2" />
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Sub-tabs */}
      <div className="flex gap-1 border-b border-border">
        <button
          onClick={() => setActiveTab('drafts')}
          className={cn(
            'px-3 py-2 text-sm font-medium transition-colors relative',
            activeTab === 'drafts' ? 'text-accent' : 'text-secondary hover:text-primary'
          )}
        >
          Drafts {drafts.length > 0 && `(${drafts.length})`}
          {activeTab === 'drafts' && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
          )}
        </button>
        <button
          onClick={() => setActiveTab('sent')}
          className={cn(
            'px-3 py-2 text-sm font-medium transition-colors relative',
            activeTab === 'sent' ? 'text-accent' : 'text-secondary hover:text-primary'
          )}
        >
          Sent {sentMessages.length > 0 && `(${sentMessages.length})`}
          {activeTab === 'sent' && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
          )}
        </button>
      </div>

      {/* Messages list */}
      {displayMessages.length === 0 ? (
        activeTab === 'drafts' ? (
          <EmptyState
            icon={Mail}
            title="No drafts yet"
            description="Ask the Company Expert to draft an email to a contact."
          />
        ) : (
          <EmptyState
            icon={Mail}
            title="No sent messages"
            description="Sent emails will appear here after you send a draft."
          />
        )
      ) : (
        <div className="space-y-3">
          {displayMessages.map((message) => (
            <MessageCard
              key={message.id}
              message={message}
              onEdit={handleEdit}
              onDelete={handleDelete}
            />
          ))}
        </div>
      )}

      {/* Edit Modal */}
      {editingMessage && (
        <EditMessageModal
          message={editingMessage}
          isOpen={!!editingMessage}
          onClose={() => setEditingMessage(null)}
          onSave={handleSave}
        />
      )}
    </div>
  );
}
