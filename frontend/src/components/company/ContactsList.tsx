import { useState, useEffect, useRef, forwardRef } from 'react';
import { Users, Mail, LinkedinIcon, MapPin, Phone, Sparkles, ChevronDown, ChevronUp, Check, Loader2, Search, Send, Clock } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/shared/EmptyState';
import { StatusBadge, type ContactStatus } from '@/components/shared/StatusBadge';
import { TrackButton } from '@/components/shared/TrackButton';
import { FilterBar } from '@/components/shared/FilterBar';
import { FilterDropdown } from '@/components/shared/FilterDropdown';
import { SendTemplateModal } from './SendTemplateModal';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useContactTracking } from '@/hooks/useContactTracking';
import { useFilter } from '@/hooks/useFilter';
import { API_ENDPOINTS } from '@/lib/constants';
import { cn } from '@/lib/utils';

export interface Contact {
  id: string;
  name: string;
  first_name?: string;
  last_name?: string;
  title?: string;
  email?: string;
  phone?: string;
  linkedin_url?: string;
  location?: string;
  enriched_at?: string;
  is_tracked?: boolean;
  tracking_status?: string;
  last_activity_date?: string;
  followup_count?: number;
}

interface StudioContext {
  contact?: {
    first_name: string;
    last_name: string;
    email: string;
    title?: string;
  };
  company?: {
    name: string;
    domain?: string;
  };
}

interface ContactsListProps {
  contacts: Contact[];
  companyId: string;
  companyName?: string;
  companyDomain?: string;
  isLoading: boolean;
  onFindContacts: () => void;
  onContactEnriched?: (contact: Contact) => void;
  onRefetch?: () => void;
  highlightContactId?: string | null;
  lastContactsSearchAt?: string;
  onOpenStudio?: (params: {
    contactId: string;
    companyId: string;
    jobId?: string;
    context?: StudioContext;
  }) => void;
}

type ViewTab = 'all' | 'my';

export function ContactsList({ contacts, companyId, companyName, companyDomain, isLoading, onFindContacts, onContactEnriched, onRefetch, highlightContactId, lastContactsSearchAt, onOpenStudio }: ContactsListProps) {
  const [activeTab, setActiveTab] = useState<ViewTab>('all');
  const [sendEmailContact, setSendEmailContact] = useState<Contact | null>(null);
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const contactRefs = useRef<Map<string, HTMLDivElement>>(new Map());
  const {
    trackContact,
    untrackContact,
    updateContactStatus,
  } = useContactTracking(companyId);

  // Scroll to and highlight the specified contact
  useEffect(() => {
    if (highlightContactId && contacts.length > 0) {
      // Find the contact in the list
      const targetContact = contacts.find(c => c.id === highlightContactId);
      if (targetContact) {
        // If contact is tracked, switch to "my" tab if not already there
        if (targetContact.is_tracked && activeTab !== 'my') {
          // Could stay on 'all' tab since both show it
        }

        // Small delay to ensure DOM is rendered
        setTimeout(() => {
          const element = contactRefs.current.get(highlightContactId);
          if (element) {
            element.scrollIntoView({ behavior: 'smooth', block: 'center' });
            setHighlightedId(highlightContactId);

            // Remove highlight after animation
            setTimeout(() => {
              setHighlightedId(null);
            }, 2500);
          }
        }, 100);
      }
    }
  }, [highlightContactId, contacts, activeTab]);

  // Wrap tracking operations to trigger refetch
  const handleTrack = async (contactId: string, status: ContactStatus) => {
    await trackContact(contactId, status);
    onRefetch?.();
  };

  const handleUntrack = async (contactId: string) => {
    await untrackContact(contactId);
    onRefetch?.();
  };

  const handleUpdateStatus = async (contactId: string, status: ContactStatus) => {
    await updateContactStatus(contactId, status);
    onRefetch?.();
  };

  const myContacts = contacts.filter((contact) => contact.is_tracked);
  const baseContacts = activeTab === 'all' ? contacts : myContacts;

  // Filtering
  const {
    filteredItems: filteredContacts,
    searchValue,
    setSearchValue,
    filters,
    setFilter,
    clearFilters,
    hasActiveFilters,
    getUniqueValues,
  } = useFilter({
    items: baseContacts,
    searchFields: ['name'],
    filterableFields: ['location', 'title'],
  });

  // Clear filters when tab changes
  useEffect(() => {
    clearFilters();
  }, [activeTab, clearFilters]);

  const locations = getUniqueValues('location');
  const positions = getUniqueValues('title');

  const displayContacts = filteredContacts;

  if (isLoading) {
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
          onClick={() => setActiveTab('all')}
          className={cn(
            'px-3 py-2 text-sm font-medium transition-colors relative',
            activeTab === 'all'
              ? 'text-accent'
              : 'text-secondary hover:text-primary'
          )}
        >
          All Contacts {contacts.length > 0 && `(${contacts.length})`}
          {activeTab === 'all' && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
          )}
        </button>
        <button
          onClick={() => setActiveTab('my')}
          className={cn(
            'px-3 py-2 text-sm font-medium transition-colors relative',
            activeTab === 'my'
              ? 'text-accent'
              : 'text-secondary hover:text-primary'
          )}
        >
          My Contacts {myContacts.length > 0 && `(${myContacts.length})`}
          {activeTab === 'my' && (
            <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-accent" />
          )}
        </button>
      </div>

      {/* Last searched info */}
      {lastContactsSearchAt && (
        <div className="flex items-center justify-between text-xs text-muted">
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            Last searched: {formatRelativeDate(lastContactsSearchAt)}
          </span>
          <button
            onClick={onFindContacts}
            className="text-accent hover:text-accent-hover transition-colors"
          >
            Refresh
          </button>
        </div>
      )}

      {/* Filter bar */}
      {baseContacts.length > 0 && (
        <FilterBar
          searchPlaceholder="Search contacts..."
          searchValue={searchValue}
          onSearchChange={setSearchValue}
          onClear={clearFilters}
          hasActiveFilters={hasActiveFilters}
        >
          <FilterDropdown
            label="Location"
            options={locations}
            selectedValue={filters.location ?? null}
            onSelect={(value) => setFilter('location', value)}
            placeholder="All locations"
          />
          <FilterDropdown
            label="Position"
            options={positions}
            selectedValue={filters.title ?? null}
            onSelect={(value) => setFilter('title', value)}
            placeholder="All positions"
          />
        </FilterBar>
      )}

      {/* Contacts list */}
      {displayContacts.length === 0 ? (
        hasActiveFilters ? (
          <EmptyState
            icon={Search}
            title="No contacts match your filters"
            description="Try adjusting your search or filter criteria."
            action={{
              label: 'Clear filters',
              onClick: clearFilters,
            }}
          />
        ) : activeTab === 'all' ? (
          <EmptyState
            icon={Users}
            title="No contacts found"
            description="Ask the Company Expert to find relevant contacts at this company."
            action={{
              label: 'Find Contacts',
              onClick: onFindContacts,
            }}
          />
        ) : (
          <EmptyState
            icon={Users}
            title="No tracked contacts"
            description="Track contacts you're interested in to see them here."
          />
        )
      ) : (
        <div className="space-y-3">
          {displayContacts.map((contact) => (
            <ContactCard
              key={contact.id}
              ref={(el) => {
                if (el) {
                  contactRefs.current.set(contact.id, el);
                } else {
                  contactRefs.current.delete(contact.id);
                }
              }}
              contact={contact}
              trackingStatus={(contact.tracking_status as ContactStatus) || null}
              onTrack={(status) => handleTrack(contact.id, status as ContactStatus)}
              onUpdateStatus={(status) => handleUpdateStatus(contact.id, status as ContactStatus)}
              onUntrack={() => handleUntrack(contact.id)}
              onEnriched={onContactEnriched}
              onSendEmail={(c) => setSendEmailContact(c)}
              onCompose={onOpenStudio ? (c) => {
                const nameParts = c.name.split(' ');
                onOpenStudio({
                  contactId: c.id,
                  companyId: companyId,
                  context: {
                    contact: {
                      first_name: c.first_name ?? nameParts[0] ?? '',
                      last_name: c.last_name ?? nameParts.slice(1).join(' '),
                      email: c.email ?? '',
                      title: c.title,
                    },
                    company: companyName ? {
                      name: companyName,
                      domain: companyDomain,
                    } : undefined,
                  },
                });
              } : undefined}
              isHighlighted={highlightedId === contact.id}
            />
          ))}
        </div>
      )}

      {/* Send Template Modal */}
      {sendEmailContact && (
        <SendTemplateModal
          isOpen={!!sendEmailContact}
          onClose={() => setSendEmailContact(null)}
          contact={sendEmailContact}
          companyId={companyId}
          companyName={companyName}
          onSent={() => setSendEmailContact(null)}
        />
      )}
    </div>
  );
}

interface ContactCardProps {
  contact: Contact;
  trackingStatus: ContactStatus | null;
  onTrack: (status: string) => Promise<void>;
  onUpdateStatus: (status: string) => Promise<void>;
  onUntrack: () => Promise<void>;
  onEnriched?: (contact: Contact) => void;
  onSendEmail?: (contact: Contact) => void;
  onCompose?: (contact: Contact) => void;
  isHighlighted?: boolean;
}

const ContactCard = forwardRef<HTMLDivElement, ContactCardProps>(function ContactCard(
  { contact, trackingStatus, onTrack, onUpdateStatus, onUntrack, onEnriched, onSendEmail, onCompose, isHighlighted },
  ref
) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isEnriching, setIsEnriching] = useState(false);
  const [localContact, setLocalContact] = useState(contact);
  const authenticatedFetch = useAuthenticatedFetch();

  const isEnriched = !!localContact.enriched_at;
  const isDeadLead = trackingStatus === 'dead_lead';
  const daysSinceActivity = calculateDaysSinceActivity(contact.last_activity_date);
  const needsFollowUp = daysSinceActivity !== null && daysSinceActivity >= 3 && !isDeadLead &&
    (trackingStatus === 'waiting_for_response' || trackingStatus === 'needs_reply');

  const handleEnrich = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (isEnriching || isEnriched) return;

    setIsEnriching(true);
    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.CONTACTS.ENRICH(contact.id),
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            reveal_personal_emails: true,
            reveal_phone_number: false, // Apollo requires webhook_url for phone reveals
          }),
        }
      );

      if (!response.ok) {
        throw new Error('Failed to enrich contact');
      }

      const data = await response.json();
      if (data.status === 'success' && data.data) {
        const enrichedContact: Contact = {
          ...localContact,
          email: data.data.email || localContact.email,
          phone: data.data.phone || localContact.phone,
          enriched_at: data.data.enriched_at || new Date().toISOString(),
        };
        setLocalContact(enrichedContact);
        onEnriched?.(enrichedContact);
      }
    } catch (error) {
      console.error('Failed to enrich contact:', error);
    } finally {
      setIsEnriching(false);
    }
  };

  return (
    <div ref={ref}>
      <Card
        className={cn(
          'hover:bg-elevated/50 transition-all cursor-pointer',
          isDeadLead && 'opacity-60',
          isHighlighted && 'ring-2 ring-accent ring-offset-2 ring-offset-background animate-pulse'
        )}
        onClick={() => setIsExpanded(!isExpanded)}
      >
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          {/* Avatar */}
          <div className={cn(
            'h-10 w-10 rounded-full flex items-center justify-center flex-shrink-0',
            isDeadLead ? 'bg-muted/20' : 'bg-accent/20'
          )}>
            <span className={cn('font-medium', isDeadLead ? 'text-muted' : 'text-accent')}>
              {getInitials(localContact.name)}
            </span>
          </div>

          {/* Info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <h3 className={cn(
                'font-medium',
                isDeadLead ? 'text-muted line-through' : 'text-primary'
              )}>
                {localContact.name}
              </h3>
              {isEnriched && (
                <span className="text-xs bg-success/20 text-success px-1.5 py-0.5 rounded flex items-center gap-1">
                  <Check className="h-3 w-3" />
                  Enriched
                </span>
              )}
              {trackingStatus && (
                <StatusBadge status={trackingStatus} type="contact" />
              )}
              {needsFollowUp && (
                <span className="text-xs bg-warning/20 text-warning px-1.5 py-0.5 rounded flex items-center gap-1">
                  <Clock className="h-3 w-3" />
                  Follow-up: {daysSinceActivity}d
                </span>
              )}
              {contact.followup_count !== undefined && contact.followup_count > 0 && !isDeadLead && (
                <span className="text-xs text-muted">
                  {contact.followup_count}/3 follow-ups
                </span>
              )}
            </div>
            {localContact.title && (
              <p className={cn('text-sm mt-0.5', isDeadLead ? 'text-muted' : 'text-secondary')}>
                {localContact.title}
              </p>
            )}
            {localContact.location && (
              <p className="text-xs text-muted flex items-center gap-1 mt-1">
                <MapPin className="h-3 w-3" />
                {localContact.location}
              </p>
            )}
          </div>

          {/* Actions */}
          <div className="flex items-center gap-1">
            <TrackButton
              currentStatus={trackingStatus}
              type="contact"
              onTrack={onTrack}
              onUpdateStatus={onUpdateStatus}
              onUntrack={onUntrack}
            />
            {!isEnriched && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 px-2 text-xs hover:text-accent"
                onClick={handleEnrich}
                disabled={isEnriching}
                title="Get email from Apollo (1 credit)"
              >
                {isEnriching ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <>
                    <Sparkles className="h-3.5 w-3.5 mr-1" />
                    Enrich
                  </>
                )}
              </Button>
            )}
            {localContact.email && onCompose && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 px-2 text-xs hover:text-accent"
                onClick={(e) => {
                  e.stopPropagation();
                  onCompose(localContact);
                }}
                title="Compose personalized email with AI"
              >
                <Sparkles className="h-3.5 w-3.5 mr-1" />
                Compose
              </Button>
            )}
            {localContact.email && onSendEmail && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 px-2 text-xs hover:text-accent"
                onClick={(e) => {
                  e.stopPropagation();
                  onSendEmail(localContact);
                }}
                title="Send templated email"
              >
                <Send className="h-3.5 w-3.5 mr-1" />
                Send
              </Button>
            )}
            {localContact.email && (
              <a
                href={`mailto:${localContact.email}`}
                className="text-secondary hover:text-accent transition-colors p-1"
                title={`Open mail client: ${localContact.email}`}
                onClick={(e) => e.stopPropagation()}
              >
                <Mail className="h-4 w-4" />
              </a>
            )}
            {localContact.linkedin_url && (
              <a
                href={localContact.linkedin_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-secondary hover:text-accent transition-colors p-1"
                title="LinkedIn Profile"
                onClick={(e) => e.stopPropagation()}
              >
                <LinkedinIcon className="h-4 w-4" />
              </a>
            )}
            <button
              className="text-secondary hover:text-primary p-1"
              onClick={(e) => {
                e.stopPropagation();
                setIsExpanded(!isExpanded);
              }}
            >
              {isExpanded ? (
                <ChevronUp className="h-4 w-4" />
              ) : (
                <ChevronDown className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        {/* Expanded Details */}
        {isExpanded && (
          <div className="mt-4 pt-4 border-t border-border">
            <div className="grid grid-cols-2 gap-4 text-sm">
              {localContact.email && (
                <div>
                  <p className="text-muted text-xs mb-1">Email</p>
                  <a
                    href={`mailto:${localContact.email}`}
                    className="text-primary hover:text-accent flex items-center gap-1"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <Mail className="h-3.5 w-3.5" />
                    {localContact.email}
                  </a>
                </div>
              )}
              {localContact.phone && (
                <div>
                  <p className="text-muted text-xs mb-1">Phone</p>
                  <a
                    href={`tel:${localContact.phone}`}
                    className="text-primary hover:text-accent flex items-center gap-1"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <Phone className="h-3.5 w-3.5" />
                    {localContact.phone}
                  </a>
                </div>
              )}
              {localContact.linkedin_url && (
                <div>
                  <p className="text-muted text-xs mb-1">LinkedIn</p>
                  <a
                    href={localContact.linkedin_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary hover:text-accent flex items-center gap-1"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <LinkedinIcon className="h-3.5 w-3.5" />
                    View Profile
                  </a>
                </div>
              )}
              {localContact.location && (
                <div>
                  <p className="text-muted text-xs mb-1">Location</p>
                  <p className="text-primary flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5" />
                    {localContact.location}
                  </p>
                </div>
              )}
            </div>
            {!isEnriched && !localContact.email && (
              <div className="mt-4 p-3 bg-elevated/50 rounded-lg">
                <p className="text-sm text-secondary">
                  Click <span className="font-medium text-primary">Enrich</span> to get email from Apollo (uses 1 credit).
                </p>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
    </div>
  );
});

function getInitials(name: string): string {
  return name
    .split(' ')
    .map((n) => n[0])
    .join('')
    .toUpperCase()
    .slice(0, 2);
}

function calculateDaysSinceActivity(lastActivityDate: string | undefined): number | null {
  if (!lastActivityDate) return null;
  const lastDate = new Date(lastActivityDate);
  const now = new Date();
  const diffMs = now.getTime() - lastDate.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  return diffDays;
}

function formatRelativeDate(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;
  return date.toLocaleDateString();
}
