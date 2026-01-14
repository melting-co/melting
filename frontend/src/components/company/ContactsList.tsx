import { useState, useEffect, useRef, forwardRef } from 'react';
import { Users, Mail, LinkedinIcon, MapPin, Phone, Sparkles, ChevronDown, ChevronUp, Check, Loader2, Search, Send, Clock, UserPlus, FileText } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Dialog, DialogHeader, DialogTitle, DialogContent, DialogFooter } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import { EmptyState } from '@/components/shared/EmptyState';
import { FilterBar } from '@/components/shared/FilterBar';
import { FilterDropdown } from '@/components/shared/FilterDropdown';
import { SendTemplateModal } from './SendTemplateModal';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useFilter } from '@/hooks/useFilter';
import { API_ENDPOINTS } from '@/lib/constants';
import { cn } from '@/lib/utils';
import type { SequenceEnrollment } from '@/types/pursuit';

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
  last_response_at?: string;
  last_activity_date?: string;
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
  highlightContactId?: string | null;
  lastContactsSearchAt?: string;
  onOpenStudio?: (params: {
    contactId: string;
    companyId: string;
    jobId?: string;
    context?: StudioContext;
  }) => void;
  // Sequence enrollment
  enrollments?: SequenceEnrollment[];
  onEnrollContact?: (contactId: string) => Promise<void>;
  onNavigateToPipeline?: () => void;
}

export function ContactsList({ contacts, companyId, companyName, companyDomain, isLoading, onFindContacts, onContactEnriched, highlightContactId, lastContactsSearchAt, onOpenStudio, enrollments = [], onEnrollContact, onNavigateToPipeline }: ContactsListProps) {
  const [sendEmailContact, setSendEmailContact] = useState<Contact | null>(null);
  const [highlightedId, setHighlightedId] = useState<string | null>(null);
  const contactRefs = useRef<Map<string, HTMLDivElement>>(new Map());

  // Scroll to and highlight the specified contact
  useEffect(() => {
    if (highlightContactId && contacts.length > 0) {
      const targetContact = contacts.find(c => c.id === highlightContactId);
      if (targetContact) {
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
  }, [highlightContactId, contacts]);

  const baseContacts = contacts;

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
      {/* Header with count */}
      <div className="flex items-center justify-between">
        <span className="text-sm text-secondary">
          {contacts.length} contact{contacts.length !== 1 ? 's' : ''}
        </span>
      </div>

      {/* Last searched info */}
      {lastContactsSearchAt && (
        <div className="flex items-center text-xs text-muted">
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            Last searched: {formatRelativeDate(lastContactsSearchAt)}
          </span>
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
        ) : (
          <EmptyState
            icon={Users}
            title="No contacts found"
            description="Ask the Company Expert to find relevant contacts at this company."
            action={{
              label: 'Find Contacts',
              onClick: onFindContacts,
            }}
          />
        )
      ) : (
        <div className="space-y-3">
          {displayContacts.map((contact) => {
            const enrollment = enrollments.find(e => e.contact_id === contact.id);
            return (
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
                enrollment={enrollment}
                onEnroll={onEnrollContact}
                onNavigateToPipeline={onNavigateToPipeline}
              />
            );
          })}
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
  onEnriched?: (contact: Contact) => void;
  onSendEmail?: (contact: Contact) => void;
  onCompose?: (contact: Contact) => void;
  isHighlighted?: boolean;
  // Sequence enrollment
  enrollment?: SequenceEnrollment;
  onEnroll?: (contactId: string) => Promise<void>;
  onNavigateToPipeline?: () => void;
}

const ContactCard = forwardRef<HTMLDivElement, ContactCardProps>(function ContactCard(
  { contact, onEnriched, onSendEmail, onCompose, isHighlighted, enrollment, onEnroll, onNavigateToPipeline },
  ref
) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isEnriching, setIsEnriching] = useState(false);
  const [isEnrolling, setIsEnrolling] = useState(false);
  const [localContact, setLocalContact] = useState(contact);
  const [showSendConfirm, setShowSendConfirm] = useState(false);
  // Notes state
  const [notes, setNotes] = useState('');
  const [originalNotes, setOriginalNotes] = useState('');
  const [isLoadingNotes, setIsLoadingNotes] = useState(false);
  const [isSavingNotes, setIsSavingNotes] = useState(false);
  const [notesFetched, setNotesFetched] = useState(false);
  const authenticatedFetch = useAuthenticatedFetch();

  const isEnriched = !!localContact.enriched_at;
  const hasResponded = !!localContact.last_response_at;
  const isEnrolled = !!enrollment;
  const notesChanged = notes !== originalNotes;

  // Fetch notes when expanded for the first time
  useEffect(() => {
    if (isExpanded && !notesFetched) {
      const fetchNotes = async () => {
        setIsLoadingNotes(true);
        try {
          const response = await authenticatedFetch(API_ENDPOINTS.CONTACTS.RELATIONSHIP(contact.id));
          if (response.ok) {
            const data = await response.json();
            if (data.status === 'success' && data.data) {
              setNotes(data.data.notes || '');
              setOriginalNotes(data.data.notes || '');
            }
          }
        } catch (error) {
          console.error('Failed to fetch notes:', error);
        } finally {
          setIsLoadingNotes(false);
          setNotesFetched(true);
        }
      };
      fetchNotes();
    }
  }, [isExpanded, notesFetched, authenticatedFetch, contact.id]);

  // Save notes
  const handleSaveNotes = async () => {
    setIsSavingNotes(true);
    try {
      const response = await authenticatedFetch(
        API_ENDPOINTS.CONTACTS.RELATIONSHIP(contact.id),
        {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ notes: notes || null }),
        }
      );
      if (response.ok) {
        setOriginalNotes(notes);
      }
    } catch (error) {
      console.error('Failed to save notes:', error);
    } finally {
      setIsSavingNotes(false);
    }
  };

  // Handle Send button click - show confirmation if not enrolled
  const handleSendClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!isEnrolled && onEnroll) {
      setShowSendConfirm(true);
    } else {
      onSendEmail?.(localContact);
    }
  };

  const handleConfirmSendOnly = () => {
    setShowSendConfirm(false);
    onSendEmail?.(localContact);
  };

  const handleConfirmAddToOutreach = async () => {
    setShowSendConfirm(false);
    if (onEnroll) {
      setIsEnrolling(true);
      try {
        await onEnroll(contact.id);
        onNavigateToPipeline?.();
      } catch (error) {
        console.error('Failed to enroll contact:', error);
      } finally {
        setIsEnrolling(false);
      }
    }
  };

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

  const handleEnroll = async (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!onEnroll || isEnrolling || isEnrolled) return;

    setIsEnrolling(true);
    try {
      await onEnroll(contact.id);
    } catch (error) {
      console.error('Failed to enroll contact:', error);
    } finally {
      setIsEnrolling(false);
    }
  };

  return (
    <div ref={ref}>
      <Card
        className={cn(
          'hover:bg-elevated/50 transition-all cursor-pointer',
          isHighlighted && 'ring-2 ring-accent ring-offset-2 ring-offset-background animate-pulse'
        )}
        onClick={() => setIsExpanded(!isExpanded)}
      >
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          {/* Avatar */}
          <div className="h-10 w-10 rounded-full flex items-center justify-center flex-shrink-0 bg-accent/20">
            <span className="font-medium text-accent">
              {getInitials(localContact.name)}
            </span>
          </div>

          {/* Info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <h3 className="font-medium text-primary">
                {localContact.name}
              </h3>
              {isEnriched && (
                <span className="text-xs bg-success/20 text-success px-1.5 py-0.5 rounded flex items-center gap-1">
                  <Check className="h-3 w-3" />
                  Enriched
                </span>
              )}
              {hasResponded && (
                <span className="text-xs bg-success/20 text-success px-1.5 py-0.5 rounded flex items-center gap-1">
                  <Check className="h-3 w-3" />
                  Responded
                </span>
              )}
            </div>
            {localContact.title && (
              <p className="text-sm mt-0.5 text-secondary">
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
            {/* Add to Outreach button - sequences auto-create on enrollment */}
            {isEnrolled ? (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onNavigateToPipeline?.();
                }}
                className="h-8 px-2 text-xs bg-accent/20 text-accent rounded-md flex items-center gap-1 hover:bg-accent/30 transition-colors cursor-pointer"
                title="View in Pipeline"
              >
                <Check className="h-3.5 w-3.5" />
                In Outreach
              </button>
            ) : (
              <Button
                variant="ghost"
                size="sm"
                className="h-8 px-2 text-xs hover:text-accent"
                onClick={handleEnroll}
                disabled={isEnrolling}
                title="Add to outreach sequence for automatic follow-ups"
              >
                {isEnrolling ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <>
                    <UserPlus className="h-3.5 w-3.5 mr-1" />
                    Add to Sequence
                  </>
                )}
              </Button>
            )}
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
                onClick={handleSendClick}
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
              className="text-secondary hover:text-primary p-1 cursor-pointer"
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

            {/* Notes section */}
            <div className="mt-4 pt-4 border-t border-border">
              <div className="flex items-center justify-between mb-2">
                <p className="text-muted text-xs flex items-center gap-1">
                  <FileText className="h-3 w-3" />
                  Notes
                </p>
                {notesChanged && (
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-6 px-2 text-xs"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleSaveNotes();
                    }}
                    disabled={isSavingNotes}
                  >
                    {isSavingNotes ? <Loader2 className="h-3 w-3 animate-spin" /> : 'Save'}
                  </Button>
                )}
              </div>
              {isLoadingNotes ? (
                <div className="flex items-center justify-center py-4">
                  <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
                </div>
              ) : (
                <Textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  onClick={(e) => e.stopPropagation()}
                  placeholder="Add notes about this contact..."
                  className="min-h-[80px] text-sm resize-none"
                />
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>

    {/* Confirmation dialog for sending without enrollment */}
    <Dialog open={showSendConfirm} onClose={() => setShowSendConfirm(false)}>
      <DialogHeader onClose={() => setShowSendConfirm(false)}>
        <DialogTitle>Send without outreach sequence?</DialogTitle>
      </DialogHeader>
      <DialogContent>
        <p className="text-sm text-secondary">
          This contact isn't in an outreach sequence. Adding them to outreach will schedule automatic follow-ups if they don't respond.
        </p>
      </DialogContent>
      <DialogFooter>
        <Button
          variant="outline"
          onClick={handleConfirmSendOnly}
        >
          Send One-Time
        </Button>
        <Button
          onClick={handleConfirmAddToOutreach}
          disabled={isEnrolling}
        >
          {isEnrolling ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <UserPlus className="h-4 w-4 mr-2" />}
          Add to Sequence
        </Button>
      </DialogFooter>
    </Dialog>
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
