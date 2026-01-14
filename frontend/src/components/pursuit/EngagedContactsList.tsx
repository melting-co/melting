import { useState, useEffect, useCallback } from 'react';
import { MessageCircle, ChevronDown, ChevronRight, ExternalLink, Mail } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { cn } from '@/lib/utils';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';
import type { EngagedContact } from '@/types/pursuit';

interface EngagedContactsListProps {
  companyId: string;
  onViewConversation?: (contact: EngagedContact) => void;
}

export function EngagedContactsList({
  companyId,
  onViewConversation,
}: EngagedContactsListProps) {
  const [contacts, setContacts] = useState<EngagedContact[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isExpanded, setIsExpanded] = useState(true);

  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();

  const fetchEngagedContacts = useCallback(async () => {
    try {
      setIsLoading(true);
      const response = await authenticatedFetch(
        API_ENDPOINTS.COMPANIES.ENGAGED_CONTACTS(companyId)
      );

      if (!response.ok) {
        throw new Error('Failed to fetch engaged contacts');
      }

      const data = await response.json();
      setContacts(data.data?.contacts || []);
    } catch (err) {
      console.error('Failed to fetch engaged contacts:', err);
      toast({
        title: 'Failed to load engaged contacts',
        variant: 'error',
      });
    } finally {
      setIsLoading(false);
    }
  }, [companyId, authenticatedFetch, toast]);

  useEffect(() => {
    fetchEngagedContacts();
  }, [fetchEngagedContacts]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-4">
        <Spinner size="sm" />
      </div>
    );
  }

  if (contacts.length === 0) {
    return null; // Don't show section if no engaged contacts
  }

  return (
    <div className="mt-4 border-t border-border pt-4">
      {/* Section header */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className={cn(
          'flex items-center gap-2 w-full py-1.5 text-left cursor-pointer',
          'hover:bg-muted/50 rounded transition-colors -mx-1 px-1'
        )}
      >
        {isExpanded ? (
          <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5 text-muted-foreground" />
        )}
        <MessageCircle className="h-4 w-4 text-green-500" />
        <span className="text-sm font-medium">Engaged</span>
        <span className="text-xs text-muted-foreground bg-muted px-1.5 py-0.5 rounded">
          {contacts.length}
        </span>
      </button>

      {/* Contact list */}
      {isExpanded && (
        <div className="mt-2 space-y-2 ml-5">
          {contacts.map((contact) => (
            <EngagedContactCard
              key={contact.contact_id}
              contact={contact}
              onViewConversation={() => onViewConversation?.(contact)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

interface EngagedContactCardProps {
  contact: EngagedContact;
  onViewConversation?: () => void;
}

function EngagedContactCard({
  contact,
  onViewConversation,
}: EngagedContactCardProps) {
  const fullName = `${contact.first_name} ${contact.last_name}`.trim();
  const isAwaitingResponse = contact.last_message_direction === 'sent';

  return (
    <div
      className={cn(
        'bg-card border border-border rounded-md p-3 cursor-pointer',
        'hover:border-primary/50 transition-all',
        'border-l-2',
        isAwaitingResponse ? 'border-l-blue-500' : 'border-l-green-500'
      )}
      onClick={() => onViewConversation?.()}
    >
      {/* Contact name and title */}
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <h4 className="font-medium text-sm text-foreground truncate">
            {fullName}
          </h4>
          {contact.title && (
            <p className="text-xs text-muted-foreground truncate">{contact.title}</p>
          )}
        </div>
        <div className="flex items-center gap-1">
          {contact.linkedin_url && (
            <a
              href={contact.linkedin_url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="text-muted-foreground hover:text-primary"
            >
              <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
          <MessageCircle className={cn('h-3.5 w-3.5', isAwaitingResponse ? 'text-blue-500' : 'text-green-500')} />
        </div>
      </div>

      {/* Status info */}
      <div className="mt-2 flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs">
          {contact.last_message_direction === 'sent' ? (
            // User sent the last message - awaiting response from contact
            <span className="font-medium text-blue-600">Awaiting response</span>
          ) : (
            // Contact sent the last message (replied) or no messages
            <span className="font-medium text-green-600">Replied</span>
          )}
          {contact.engaged_at && (
            <span className="text-muted-foreground">
              {formatEngagedDate(contact.engaged_at)}
            </span>
          )}
        </div>

        {/* Action button */}
        {contact.email && onViewConversation && (
          <Button
            size="sm"
            variant="default"
            className="h-7 text-xs px-3"
            onClick={(e) => {
              e.stopPropagation();
              onViewConversation();
            }}
          >
            <Mail className="h-3 w-3 mr-1" />
            View Thread
          </Button>
        )}
      </div>
    </div>
  );
}

function formatEngagedDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'today';
  if (diffDays === 1) return 'yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;

  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}
