import { useState } from 'react';
import { Mail, Send, X, Loader2 } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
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
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [isBatchSending, setIsBatchSending] = useState(false);
  const { toast } = useToast();

  const { drafts, sentMessages, isLoading, updateMessage, deleteMessage, sendMessage, batchSendMessages } = useMessages(companyId);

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

  const handleSend = async (messageId: string) => {
    try {
      await sendMessage(messageId);
      toast({ title: 'Message sent', variant: 'default' });
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to send message';
      toast({ title: 'Error', description: message, variant: 'error' });
    }
  };

  const toggleSelection = (messageId: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(messageId)) {
        next.delete(messageId);
      } else {
        next.add(messageId);
      }
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (selectedIds.size === drafts.length) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(drafts.map((d) => d.id)));
    }
  };

  const clearSelection = () => {
    setSelectedIds(new Set());
  };

  const handleBatchSend = async () => {
    if (selectedIds.size === 0) return;

    setIsBatchSending(true);
    try {
      const result = await batchSendMessages(Array.from(selectedIds));
      if (result.failed === 0) {
        toast({ title: `${result.sent} message${result.sent > 1 ? 's' : ''} sent`, variant: 'default' });
      } else if (result.sent === 0) {
        toast({ title: 'Failed to send messages', variant: 'error' });
      } else {
        toast({
          title: `${result.sent} sent, ${result.failed} failed`,
          description: 'Some messages could not be sent',
          variant: 'error',
        });
      }
      setSelectedIds(new Set());
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to send messages';
      toast({ title: 'Error', description: message, variant: 'error' });
    } finally {
      setIsBatchSending(false);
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
          onClick={() => {
            setActiveTab('drafts');
            clearSelection();
          }}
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
          onClick={() => {
            setActiveTab('sent');
            clearSelection();
          }}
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

      {/* Batch action bar - only show on drafts tab when there are drafts */}
      {activeTab === 'drafts' && drafts.length > 0 && (
        <div className="flex items-center justify-between py-2 px-1">
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={selectedIds.size === drafts.length && drafts.length > 0}
                onChange={toggleSelectAll}
                className="h-4 w-4 rounded border-border text-accent focus:ring-accent"
              />
              <span className="text-sm text-secondary">
                {selectedIds.size > 0
                  ? `${selectedIds.size} selected`
                  : 'Select all'}
              </span>
            </label>
          </div>
          {selectedIds.size > 0 && (
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={clearSelection}
                disabled={isBatchSending}
              >
                <X className="h-4 w-4 mr-1" />
                Clear
              </Button>
              <Button
                variant="default"
                size="sm"
                onClick={handleBatchSend}
                disabled={isBatchSending}
              >
                {isBatchSending ? (
                  <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                ) : (
                  <Send className="h-4 w-4 mr-1" />
                )}
                Send {selectedIds.size > 1 ? `(${selectedIds.size})` : ''}
              </Button>
            </div>
          )}
        </div>
      )}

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
            <div key={message.id} className="flex items-start gap-2">
              {activeTab === 'drafts' && (
                <div className="pt-5">
                  <input
                    type="checkbox"
                    checked={selectedIds.has(message.id)}
                    onChange={() => toggleSelection(message.id)}
                    className="h-4 w-4 rounded border-border text-accent focus:ring-accent cursor-pointer"
                    onClick={(e) => e.stopPropagation()}
                  />
                </div>
              )}
              <div className="flex-1">
                <MessageCard
                  message={message}
                  onEdit={handleEdit}
                  onDelete={handleDelete}
                  onSend={handleSend}
                />
              </div>
            </div>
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
