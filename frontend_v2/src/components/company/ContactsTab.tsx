import { useMemo, useState, useCallback } from 'react';
import { User, Loader2, Linkedin, Mail, Check, Search, ChevronDown, RefreshCw, UserPlus } from 'lucide-react';
import { Button, Input } from '@/components/ui';
import { ContactDetailPanel } from './ContactDetailPanel';
import { EnrollSequenceModal } from '@/components/contact/modals';
import { useTrackContact, useSearchContacts, useTrackedContacts, useContactEnrollment } from '@/hooks';
import type { Contact } from '@/types';

const PAGE_SIZE = 100;

type ContactViewMode = 'all' | 'tracked';

/** Format a relative time string like "2 hours ago", "3 days ago" */
function formatRelativeTime(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return 'just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;
  if (diffDays < 30) return `${Math.floor(diffDays / 7)}w ago`;
  return date.toLocaleDateString();
}

interface ContactsTabProps {
  companyId: string;
  contacts?: Contact[];
  isLoading?: boolean;
  onRefresh?: () => void;
  /** When contacts were last searched via Apollo */
  lastSearchedAt?: string;
}

export function ContactsTab({ companyId, contacts = [], isLoading = false, onRefresh, lastSearchedAt }: ContactsTabProps) {
  const [filter, setFilter] = useState('');
  const [selectedContact, setSelectedContact] = useState<Contact | null>(null);
  const [displayCount, setDisplayCount] = useState(PAGE_SIZE);
  const [viewMode, setViewMode] = useState<ContactViewMode>('all');
  const [enrollingContactId, setEnrollingContactId] = useState<string | null>(null);

  const { trackedContactIds, addTrackedContact } = useTrackedContacts(companyId);
  const { trackContact, isLoading: isTracking } = useTrackContact();
  const { searchContacts, isSearching } = useSearchContacts();

  // Enrollment hook
  const { enrollContact, isEnrolling } = useContactEnrollment(
    enrollingContactId ?? '',
    () => {
      setEnrollingContactId(null);
      onRefresh?.();
    }
  );

  const handleEnroll = async (sequenceId: string) => {
    return await enrollContact({ sequence_id: sequenceId });
  };

  const handleTrackContact = useCallback(async (contactId: string) => {
    const result = await trackContact({ contactId });
    if (result) {
      addTrackedContact(contactId);
    }
  }, [trackContact, addTrackedContact]);

  const handleSearchContacts = useCallback(async () => {
    const result = await searchContacts(companyId);
    if (result && onRefresh) {
      onRefresh();
    }
  }, [searchContacts, companyId, onRefresh]);

  const handleLoadMore = () => {
    setDisplayCount((prev) => prev + PAGE_SIZE);
  };

  // Count of tracked contacts
  const trackedCount = useMemo(() => {
    return contacts.filter((c) => trackedContactIds.has(c.id)).length;
  }, [contacts, trackedContactIds]);

  // Filter contacts by view mode and search term
  const filteredContacts = useMemo(() => {
    let result = contacts;

    // Filter by view mode
    if (viewMode === 'tracked') {
      result = result.filter((c) => trackedContactIds.has(c.id));
    }

    // Filter by search term
    if (filter) {
      const lowerFilter = filter.toLowerCase();
      result = result.filter(
        (c) =>
          c.first_name.toLowerCase().includes(lowerFilter) ||
          c.last_name.toLowerCase().includes(lowerFilter) ||
          c.title?.toLowerCase().includes(lowerFilter)
      );
    }

    return result;
  }, [contacts, filter, viewMode, trackedContactIds]);

  // Paginate the contacts list
  const displayedContacts = filteredContacts.slice(0, displayCount);
  const hasMore = filteredContacts.length > displayCount;
  const remainingCount = filteredContacts.length - displayCount;

  // Loading state
  if (isLoading) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 flex items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted" />
      </div>
    );
  }

  // Empty state
  if (contacts.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <p className="text-primary font-medium mb-2">No contacts found yet</p>
        <p className="text-secondary text-sm mb-4">
          Click "Find Contacts" to discover people at this company.
        </p>
        <Button onClick={handleSearchContacts} disabled={isSearching}>
          {isSearching ? (
            <>
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              Searching...
            </>
          ) : (
            <>
              <Search className="h-4 w-4 mr-2" />
              Find Contacts
            </>
          )}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Last searched indicator */}
      {lastSearchedAt && (
        <p className="text-sm text-muted" title={new Date(lastSearchedAt).toLocaleString()}>
          Last searched {formatRelativeTime(lastSearchedAt)}
        </p>
      )}

      {/* View mode toggle */}
      <div className="flex items-center gap-1 p-1 bg-elevated rounded-lg w-fit">
        <button
          onClick={() => setViewMode('all')}
          className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${
            viewMode === 'all'
              ? 'bg-surface text-primary shadow-sm'
              : 'text-secondary hover:text-primary'
          }`}
        >
          All Contacts
          <span className="ml-1.5 text-muted">{contacts.length}</span>
        </button>
        <button
          onClick={() => setViewMode('tracked')}
          className={`px-3 py-1.5 text-sm font-medium rounded-md transition-colors ${
            viewMode === 'tracked'
              ? 'bg-surface text-primary shadow-sm'
              : 'text-secondary hover:text-primary'
          }`}
        >
          My Contacts
          <span className="ml-1.5 text-muted">{trackedCount}</span>
        </button>
      </div>

      {/* Filter and search */}
      <div className="flex items-center gap-3">
        <Input
          placeholder="Filter contacts..."
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="flex-1 focus:ring-0 focus:border-border"
        />
        <Button
          variant="secondary"
          size="sm"
          onClick={handleSearchContacts}
          disabled={isSearching}
        >
          {isSearching ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <Search className="h-4 w-4 mr-2" />
          )}
          Find Contacts
        </Button>
        {onRefresh && (
          <Button variant="ghost" size="sm" onClick={onRefresh}>
            <RefreshCw className="h-4 w-4" />
          </Button>
        )}
      </div>

      {/* Contacts list */}
      <section>
        <h3 className="text-sm font-medium text-secondary uppercase tracking-wide mb-3">
          {viewMode === 'tracked' ? 'My Contacts' : 'All Contacts'}
          <span className="ml-2 text-muted">{filteredContacts.length}</span>
        </h3>
        {displayedContacts.length > 0 ? (
          <>
            <div className="space-y-2">
              {displayedContacts.map((contact) => (
                <ContactRow
                  key={contact.id}
                  contact={contact}
                  onClick={() => setSelectedContact(contact)}
                  isTracked={trackedContactIds.has(contact.id)}
                  isTracking={isTracking}
                  onTrack={() => handleTrackContact(contact.id)}
                  onEnroll={() => setEnrollingContactId(contact.id)}
                />
              ))}
            </div>
            {hasMore && (
              <div className="mt-4 text-center">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleLoadMore}
                  className="text-muted hover:text-primary"
                >
                  <ChevronDown className="h-4 w-4 mr-2" />
                  Load More ({remainingCount} remaining)
                </Button>
              </div>
            )}
          </>
        ) : viewMode === 'tracked' ? (
          <div className="text-center py-8 text-muted">
            <p className="mb-2">No tracked contacts yet</p>
            <button
              onClick={() => setViewMode('all')}
              className="text-sm text-accent hover:text-accent-hover"
            >
              Browse all contacts to track some
            </button>
          </div>
        ) : (
          <p className="text-sm text-muted py-4">
            {filter ? 'No contacts match your filter.' : 'No contacts found.'}
          </p>
        )}
      </section>

      {/* Contact Detail Panel */}
      <ContactDetailPanel
        contact={selectedContact}
        open={selectedContact !== null}
        onClose={() => setSelectedContact(null)}
        isTracked={selectedContact !== null && trackedContactIds.has(selectedContact.id)}
        onContactTracked={() => {
          if (selectedContact) {
            addTrackedContact(selectedContact.id);
          }
        }}
        onContactUpdated={(updatedContact) => {
          // Update the selected contact with enriched data
          setSelectedContact(updatedContact);
          // Refresh the contact list to get updated data
          onRefresh?.();
        }}
      />

      {/* Enroll in Sequence Modal */}
      <EnrollSequenceModal
        open={enrollingContactId !== null}
        onClose={() => setEnrollingContactId(null)}
        companyId={companyId}
        contactEmail={contacts.find(c => c.id === enrollingContactId)?.email}
        onSubmit={handleEnroll}
        isLoading={isEnrolling}
      />
    </div>
  );
}

interface ContactRowProps {
  contact: Contact;
  onClick: () => void;
  isTracked: boolean;
  isTracking: boolean;
  onTrack: () => void;
  onEnroll: () => void;
}

function ContactRow({ contact, onClick, isTracked, isTracking, onTrack, onEnroll }: ContactRowProps) {
  return (
    <div
      onClick={onClick}
      className="flex items-center justify-between p-3 rounded-lg border border-border bg-surface hover:bg-elevated transition-colors group cursor-pointer"
    >
      <div className="flex items-center gap-3">
        <div className="w-8 h-8 rounded-full bg-elevated flex items-center justify-center">
          <User className="h-4 w-4 text-muted" />
        </div>
        <div>
          <h4 className="text-sm font-medium text-primary">
            {contact.first_name} {contact.last_name}
          </h4>
          <p className="text-xs text-secondary mt-0.5">{contact.title}</p>
        </div>
      </div>
      <div className="flex items-center gap-2">
        {contact.linkedin_url && (
          <a
            href={contact.linkedin_url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}
            className="text-muted hover:text-secondary p-1"
          >
            <Linkedin className="h-4 w-4" />
          </a>
        )}
        {contact.email && (
          <a
            href={`mailto:${contact.email}`}
            onClick={(e) => e.stopPropagation()}
            className="text-muted hover:text-secondary p-1"
          >
            <Mail className="h-4 w-4" />
          </a>
        )}
        {isTracked ? (
          <div className="flex items-center gap-2">
            <span className="flex items-center gap-1 text-xs text-green-600">
              <Check className="h-3 w-3" />
              Tracked
            </span>
            <Button
              size="sm"
              variant="ghost"
              onClick={(e) => {
                e.stopPropagation();
                onEnroll();
              }}
              className="opacity-0 group-hover:opacity-100 transition-opacity"
              title="Enroll in sequence"
            >
              <UserPlus className="h-3 w-3" />
            </Button>
          </div>
        ) : (
          <Button
            size="sm"
            variant="secondary"
            onClick={(e) => {
              e.stopPropagation();
              onTrack();
            }}
            disabled={isTracking}
            className="opacity-0 group-hover:opacity-100 transition-opacity"
          >
            {isTracking ? <Loader2 className="h-3 w-3 animate-spin" /> : 'Track'}
          </Button>
        )}
      </div>
    </div>
  );
}
