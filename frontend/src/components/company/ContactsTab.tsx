import { useMemo, useState, useCallback, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
<<<<<<< HEAD
import { Loader2, Linkedin, Mail, Search, ChevronDown, UserPlus, Sparkles, MapPin, Phone, ExternalLink, Clock, FileText, History, Circle, MailOpen, Calendar, CheckCircle2, Zap, TrendingUp, MessageSquare, Plus } from 'lucide-react';
import { Button, Input, Textarea } from '@/components/ui';
=======
import { Loader2, Linkedin, Mail, Search, ChevronDown, UserPlus, Sparkles, MapPin, Phone, ExternalLink, Clock, FileText, History, Circle, MailOpen, Calendar, CheckCircle2, Zap, TrendingUp, MessageSquare, Plus, MoreHorizontal, UserMinus } from 'lucide-react';
import { Button, Input, Textarea } from '@/components/ui';
import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem } from '@/components/ui/dropdown-menu';
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
import { EnrollSequenceModal, LogActivityModal } from '@/components/contact/modals';
import { useTrackContact, useSearchContacts, useTrackedContacts, useContactEnrollment, useContactTimeline, useContactNotes, useContactActivity, type TrackedContactRecord } from '@/hooks';
import { useToast } from '@/contexts/ToastContext';
import { cn } from '@/lib/utils';
import type { Contact, ContactActivity, ContactActivityType } from '@/types';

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
  const [displayCount, setDisplayCount] = useState(PAGE_SIZE);
  const [viewMode, setViewMode] = useState<ContactViewMode>('all');
  const [enrollingContactId, setEnrollingContactId] = useState<string | null>(null);
  const [departmentFilter, setDepartmentFilter] = useState<string>('All');
  const [expandedContactId, setExpandedContactId] = useState<string | null>(null);

  const { trackedContactIds, trackingData, addTrackedContact, refetch: refetchTrackedContacts } = useTrackedContacts(companyId);
<<<<<<< HEAD
  const { trackContact, isLoading: isTracking } = useTrackContact();
=======
  const { trackContact, untrackContact, isLoading: isTracking } = useTrackContact();
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
  const { searchContacts, isSearching, error: searchError } = useSearchContacts();
  const { toast } = useToast();

  useEffect(() => {
    if (searchError) {
      toast({
        title: 'Contact Search Failed',
        description: searchError,
        variant: 'error',
      });
    }
  }, [searchError, toast]);

  // Enrollment hook
  const { enrollContact, isEnrolling, error: enrollError, clearError: clearEnrollError } = useContactEnrollment(
    enrollingContactId ?? '',
    () => {
      setEnrollingContactId(null);
      refetchTrackedContacts(); // Refresh enrollment status
      onRefresh?.();
    }
  );

  const handleEnroll = async (sequenceId: string) => {
    return await enrollContact({ sequence_id: sequenceId });
  };

  const handleCloseEnrollModal = () => {
    setEnrollingContactId(null);
    clearEnrollError();
  };

  const handleTrackContact = useCallback(async (contactId: string) => {
    const result = await trackContact({ contactId });
    if (result) {
      addTrackedContact(contactId);
    }
  }, [trackContact, addTrackedContact]);

  const handleUntrackContact = useCallback(async (contactId: string) => {
    const success = await untrackContact(contactId);
    if (success) {
      refetchTrackedContacts();
    }
  }, [untrackContact, refetchTrackedContacts]);

  const handleUntrackContact = useCallback(async (contactId: string) => {
    const success = await untrackContact(contactId);
    if (success) {
      refetchTrackedContacts();
    }
  }, [untrackContact, refetchTrackedContacts]);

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

  // Extract unique departments from contacts for filter pills
  const departments = useMemo(() => {
    const deptSet = new Set<string>();
    contacts.forEach((c) => {
      if (c.department) {
        deptSet.add(c.department);
      }
    });
    // Sort alphabetically and add "All" at the beginning
    const sorted = Array.from(deptSet).sort();
    return ['All', ...sorted];
  }, [contacts]);

  // Filter contacts by view mode, department, and search term
  const filteredContacts = useMemo(() => {
    let result = contacts;

    // Filter by view mode
    if (viewMode === 'tracked') {
      result = result.filter((c) => trackedContactIds.has(c.id));
    }

    // Filter by department
    if (departmentFilter !== 'All') {
      result = result.filter((c) => c.department === departmentFilter);
    }

    // Filter by search term
    if (filter) {
      const lowerFilter = filter.toLowerCase();
      result = result.filter(
        (c) =>
          c.first_name.toLowerCase().includes(lowerFilter) ||
          c.last_name.toLowerCase().includes(lowerFilter) ||
          c.title?.toLowerCase().includes(lowerFilter) ||
          c.department?.toLowerCase().includes(lowerFilter)
      );
    }

    return result;
  }, [contacts, filter, viewMode, trackedContactIds, departmentFilter]);

  // Paginate the contacts list
  const displayedContacts = filteredContacts.slice(0, displayCount);
  const hasMore = filteredContacts.length > displayCount;
  const remainingCount = filteredContacts.length - displayCount;

  // Loading state
  if (isLoading) {
    return (
      <div className="rounded-lg border border-border bg-surface p-12 flex items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Empty state
  if (contacts.length === 0) {
    const hasSearchedBefore = !!lastSearchedAt;
    return (
      <div className="rounded-lg border border-border bg-surface p-12 text-center">
        <p className="text-foreground font-medium mb-2">No contacts found yet</p>
        <p className="text-muted-foreground-foreground text-sm mb-4">
          Click "{hasSearchedBefore ? 'Scan for New' : 'Find Contacts'}" to discover people at this company.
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
              {hasSearchedBefore ? 'Scan for New' : 'Find Contacts'}
            </>
          )}
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* View mode toggle and last searched */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Button
            variant={viewMode === 'all' ? 'secondary' : 'ghost'}
            size="sm"
            onClick={() => setViewMode('all')}
          >
            All Contacts {contacts.length}
          </Button>
          <Button
            variant={viewMode === 'tracked' ? 'secondary' : 'ghost'}
            size="sm"
            onClick={() => setViewMode('tracked')}
          >
            My Contacts {trackedCount}
          </Button>
        </div>
        {lastSearchedAt && (
          <p className="text-xs text-muted-foreground flex items-center gap-1" title={new Date(lastSearchedAt).toLocaleString()}>
            <Clock className="w-3 h-3" />
            Last searched {formatRelativeTime(lastSearchedAt)}
          </p>
        )}
      </div>

      {/* Search and Apollo button */}
      <div className="flex gap-3">
        <Input
          placeholder="Filter contacts..."
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="bg-secondary border-border flex-1"
        />
        <Button
          variant="secondary"
          onClick={handleSearchContacts}
          disabled={isSearching}
        >
          {isSearching ? (
            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
          ) : (
            <Search className="w-4 h-4 mr-2" />
          )}
          Search Apollo
        </Button>
      </div>

      {/* Department filter pills */}
      {departments.length > 1 && (
        <div className="flex items-center gap-2 flex-wrap">
          {departments.map((dept) => (
            <button
              key={dept}
              onClick={() => setDepartmentFilter(dept)}
              className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
                departmentFilter === dept
                  ? 'bg-primary/15 text-primary border border-primary/20'
                  : 'bg-secondary text-muted-foreground hover:text-foreground border border-transparent'
              }`}
            >
              {dept}
            </button>
          ))}
        </div>
      )}

      {/* Contacts list */}
      {displayedContacts.length > 0 ? (
        <>
          <div className="space-y-2">
            {displayedContacts.map((contact, index) => (
              <ExpandableContactCard
                key={contact.id}
                contact={contact}
                index={index}
                isExpanded={expandedContactId === contact.id}
                onToggle={() => setExpandedContactId(expandedContactId === contact.id ? null : contact.id)}
                isTracked={trackedContactIds.has(contact.id)}
                isTracking={isTracking}
                onTrack={() => handleTrackContact(contact.id)}
<<<<<<< HEAD
=======
                onUntrack={() => handleUntrackContact(contact.id)}
>>>>>>> f2a7f1cbf94a1313096bb4ed369d4d6130cfee3f
                onEnroll={() => setEnrollingContactId(contact.id)}
                trackingRecord={trackingData.get(contact.id)}
                onRefreshTracking={refetchTrackedContacts}
              />
            ))}
          </div>
          {hasMore && (
            <div className="mt-4 text-center">
              <Button
                variant="ghost"
                size="sm"
                onClick={handleLoadMore}
                className="text-muted-foreground hover:text-foreground"
              >
                <ChevronDown className="h-4 w-4 mr-2" />
                Load More ({remainingCount} remaining)
              </Button>
            </div>
          )}
        </>
      ) : viewMode === 'tracked' ? (
        <div className="text-center py-8 text-muted-foreground">
          <p className="mb-2">No tracked contacts yet</p>
          <button
            onClick={() => setViewMode('all')}
            className="text-sm text-accent hover:text-accent-hover"
          >
            Browse all contacts to track some
          </button>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground py-4">
          {filter ? 'No contacts match your filter.' : 'No contacts found.'}
        </p>
      )}

      {/* AI tip */}
      <div className="rounded-lg border border-primary/20 bg-primary/5 p-5 flex items-start gap-3">
        <Sparkles className="w-5 h-5 text-primary shrink-0 mt-0.5" />
        <div>
          <p className="text-base text-foreground font-medium">Find the right people faster</p>
          <p className="text-sm text-muted-foreground mt-1 leading-relaxed">
            Tell your AI assistant: <span className="text-primary">"Find hiring managers at this company and add them to outreach"</span>
            — Melting will search Apollo, filter by relevance, and draft personalized emails.
          </p>
        </div>
      </div>

      {/* Enroll in Sequence Modal */}
      <EnrollSequenceModal
        open={enrollingContactId !== null}
        onClose={handleCloseEnrollModal}
        companyId={companyId}
        contactEmail={contacts.find(c => c.id === enrollingContactId)?.email}
        onSubmit={handleEnroll}
        isLoading={isEnrolling}
        enrollError={enrollError}
      />
    </div>
  );
}

type ContactCardTab = 'overview' | 'timeline' | 'notes';

interface ExpandableContactCardProps {
  contact: Contact;
  index: number;
  isExpanded: boolean;
  onToggle: () => void;
  isTracked: boolean;
  isTracking: boolean;
  onTrack: () => void;
  onUntrack?: () => void;
  onUntrack?: () => void;
  onEnroll: () => void;
  trackingRecord?: TrackedContactRecord;
  onRefreshTracking?: () => void;
}

function ExpandableContactCard({
  contact,
  index,
  isExpanded,
  onToggle,
  isTracked,
  isTracking,
  onTrack,
  onUntrack,
  onUntrack,
  onEnroll,
  trackingRecord,
  onRefreshTracking,
}: ExpandableContactCardProps) {
  const [activeTab, setActiveTab] = useState<ContactCardTab>('overview');
  const [showActivityModal, setShowActivityModal] = useState(false);
  const initials = `${contact.first_name.charAt(0)}${contact.last_name.charAt(0)}`.toUpperCase();

  // Hook for logging activities (only active when contact is tracked)
  const { logActivity, isLogging } = useContactActivity(contact.id, () => {
    setShowActivityModal(false);
    onRefreshTracking?.();
  });

  return (
    <motion.div
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.03 }}
      className={`glass-card transition-all ${isExpanded ? 'border-primary/30' : 'hover:border-primary/30'}`}
    >
      {/* Header row - clickable */}
      <div
        className="p-4 flex items-center justify-between cursor-pointer group"
        onClick={onToggle}
      >
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-primary/15 flex items-center justify-center text-sm font-medium text-primary">
            {initials}
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <p className="text-sm font-medium text-foreground group-hover:text-primary transition-colors">
                {contact.first_name} {contact.last_name}
              </p>
              {contact.seniority && (
                <span className="text-[10px] h-5 px-2 py-0.5 rounded-full border border-border bg-secondary/50 text-muted-foreground">
                  {contact.seniority}
                </span>
              )}
              {isTracked && (
                <span className="text-[10px] h-5 px-2 py-0.5 rounded-full border border-success/20 bg-success/15 text-success">
                  Tracked
                </span>
              )}
              {trackingRecord?.sequence_id && (
                <span className="text-[10px] h-5 px-2 py-0.5 rounded-full border border-primary/20 bg-primary/15 text-primary">
                  In Sequence
                </span>
              )}
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">
              {contact.title}
              {contact.department && ` · ${contact.department}`}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {isTracked ? (
            trackingRecord?.sequence_id ? (
              <span className="text-xs h-7 px-2 py-1 text-primary flex items-center">
                <UserPlus className="h-3 w-3 mr-1" />
                In Sequence
              </span>
            ) : (
              <Button
                size="sm"
                variant="ghost"
                onClick={(e) => {
                  e.stopPropagation();
                  onEnroll();
                }}
                className="text-xs h-7 text-muted-foreground"
              >
                <UserPlus className="h-3 w-3 mr-1" />
                Add to Sequence
              </Button>
            )
          ) : (
            <Button
              size="sm"
              variant="outline"
              onClick={(e) => {
                e.stopPropagation();
                onTrack();
              }}
              disabled={isTracking}
              className="text-xs h-7"
            >
              {isTracking ? <Loader2 className="h-3 w-3 animate-spin" /> : 'Track'}
            </Button>
          )}
          {isTracked && onUntrack && (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  className={cn(
                    'p-1.5 rounded-md text-muted-foreground hover:text-foreground hover:bg-elevated transition-all cursor-pointer'
                  )}
                  onClick={(e) => {
                    e.stopPropagation();
                  }}
                >
                  <MoreHorizontal className="h-4 w-4" />
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-36">
                <DropdownMenuItem
                  className="text-hot focus:text-hot cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    onUntrack();
                  }}
                >
                  <UserMinus className="h-4 w-4 mr-2" />
                  Untrack
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
          <div className={`transition-transform ${isExpanded ? 'rotate-180' : ''}`}>
            <ChevronDown className="w-4 h-4 text-muted-foreground" />
          </div>
        </div>
      </div>

      {/* Expanded content */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="border-t border-border/50">
              {/* Tabs - only show for tracked contacts */}
              {isTracked && (
                <div className="flex items-center gap-1 px-4 pt-3 border-b border-border/30">
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('overview'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'overview'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <UserPlus className="w-3 h-3 inline mr-1.5" />
                    Overview
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('timeline'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'timeline'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <History className="w-3 h-3 inline mr-1.5" />
                    Timeline
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('notes'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'notes'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <FileText className="w-3 h-3 inline mr-1.5" />
                    Notes
                  </button>
                </div>
              )}

              {/* Tab content */}
              <div className="p-4 space-y-4">
                {/* Overview tab (or default for untracked) */}
                {(activeTab === 'overview' || !isTracked) && (
                  <ContactOverviewContent
                    contact={contact}
                    isTracked={isTracked}
                    isEnrolled={!!trackingRecord?.sequence_id}
                    isTracking={isTracking}
                    onTrack={onTrack}
                    onEnroll={onEnroll}
                  />
                )}

                {/* Timeline tab */}
                {activeTab === 'timeline' && isTracked && (
                  <ContactTimelineContent contactId={contact.id} onAddActivity={() => setShowActivityModal(true)} />
                )}

                {/* Notes tab */}
                {activeTab === 'notes' && isTracked && (
                  <ContactNotesContent
                    contactId={contact.id}
                    initialNotes={trackingRecord?.notes || ''}
                    onSaved={onRefreshTracking}
                  />
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Log Activity Modal (only for tracked contacts) */}
      {isTracked && (
        <LogActivityModal
          open={showActivityModal}
          onClose={() => setShowActivityModal(false)}
          onSubmit={async (data) => {
            return await logActivity({
              activity_type: data.type,
              title: data.title,
              notes: data.notes,
            });
          }}
          isLoading={isLogging}
        />
      )}
    </motion.div>
  );
}

// =============================================================================
// Contact Overview Content (extracted from original expanded content)
// =============================================================================

interface ContactOverviewContentProps {
  contact: Contact;
  isTracked: boolean;
  isEnrolled: boolean;
  isTracking: boolean;
  onTrack: () => void;
  onEnroll: () => void;
  trackingRecord?: TrackedContactRecord;
  onRefreshTracking?: () => void;
}

function ExpandableContactCard({
  contact,
  index,
  isExpanded,
  onToggle,
  isTracked,
  isTracking,
  onTrack,
  onEnroll,
  trackingRecord,
  onRefreshTracking,
}: ExpandableContactCardProps) {
  const [activeTab, setActiveTab] = useState<ContactCardTab>('overview');
  const [showActivityModal, setShowActivityModal] = useState(false);
  const initials = `${contact.first_name.charAt(0)}${contact.last_name.charAt(0)}`.toUpperCase();

  // Hook for logging activities (only active when contact is tracked)
  const { logActivity, isLogging } = useContactActivity(contact.id, () => {
    setShowActivityModal(false);
    onRefreshTracking?.();
  });

  return (
    <motion.div
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.03 }}
      className={`glass-card transition-all ${isExpanded ? 'border-primary/30' : 'hover:border-primary/30'}`}
    >
      {/* Header row - clickable */}
      <div
        className="p-4 flex items-center justify-between cursor-pointer group"
        onClick={onToggle}
      >
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-primary/15 flex items-center justify-center text-sm font-medium text-primary">
            {initials}
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <p className="text-sm font-medium text-foreground group-hover:text-primary transition-colors">
                {contact.first_name} {contact.last_name}
              </p>
              {contact.seniority && (
                <span className="text-[10px] h-5 px-2 py-0.5 rounded-full border border-border bg-secondary/50 text-muted-foreground">
                  {contact.seniority}
                </span>
              )}
              {isTracked && (
                <span className="text-[10px] h-5 px-2 py-0.5 rounded-full border border-success/20 bg-success/15 text-success">
                  Tracked
                </span>
              )}
              {trackingRecord?.sequence_id && (
                <span className="text-[10px] h-5 px-2 py-0.5 rounded-full border border-primary/20 bg-primary/15 text-primary">
                  In Sequence
                </span>
              )}
            </div>
            <p className="text-xs text-muted-foreground mt-0.5">
              {contact.title}
              {contact.department && ` · ${contact.department}`}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {isTracked ? (
            trackingRecord?.sequence_id ? (
              <span className="text-xs h-7 px-2 py-1 text-primary flex items-center">
                <UserPlus className="h-3 w-3 mr-1" />
                In Sequence
              </span>
            ) : (
              <Button
                size="sm"
                variant="ghost"
                onClick={(e) => {
                  e.stopPropagation();
                  onEnroll();
                }}
                className="text-xs h-7 text-muted-foreground"
              >
                <UserPlus className="h-3 w-3 mr-1" />
                Add to Sequence
              </Button>
            )
          ) : (
            <Button
              size="sm"
              variant="outline"
              onClick={(e) => {
                e.stopPropagation();
                onTrack();
              }}
              disabled={isTracking}
              className="text-xs h-7"
            >
              {isTracking ? <Loader2 className="h-3 w-3 animate-spin" /> : 'Track'}
            </Button>
          )}
          <div className={`transition-transform ${isExpanded ? 'rotate-180' : ''}`}>
            <ChevronDown className="w-4 h-4 text-muted-foreground" />
          </div>
        </div>
      </div>

      {/* Expanded content */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="border-t border-border/50">
              {/* Tabs - only show for tracked contacts */}
              {isTracked && (
                <div className="flex items-center gap-1 px-4 pt-3 border-b border-border/30">
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('overview'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'overview'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <UserPlus className="w-3 h-3 inline mr-1.5" />
                    Overview
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('timeline'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'timeline'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <History className="w-3 h-3 inline mr-1.5" />
                    Timeline
                  </button>
                  <button
                    onClick={(e) => { e.stopPropagation(); setActiveTab('notes'); }}
                    className={cn(
                      'px-3 py-1.5 text-xs font-medium rounded-t-md transition-all cursor-pointer',
                      activeTab === 'notes'
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <FileText className="w-3 h-3 inline mr-1.5" />
                    Notes
                  </button>
                </div>
              )}

              {/* Tab content */}
              <div className="p-4 space-y-4">
                {/* Overview tab (or default for untracked) */}
                {(activeTab === 'overview' || !isTracked) && (
                  <ContactOverviewContent
                    contact={contact}
                    isTracked={isTracked}
                    isEnrolled={!!trackingRecord?.sequence_id}
                    isTracking={isTracking}
                    onTrack={onTrack}
                    onEnroll={onEnroll}
                  />
                )}

                {/* Timeline tab */}
                {activeTab === 'timeline' && isTracked && (
                  <ContactTimelineContent contactId={contact.id} onAddActivity={() => setShowActivityModal(true)} />
                )}

                {/* Notes tab */}
                {activeTab === 'notes' && isTracked && (
                  <ContactNotesContent
                    contactId={contact.id}
                    initialNotes={trackingRecord?.notes || ''}
                    onSaved={onRefreshTracking}
                  />
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Log Activity Modal (only for tracked contacts) */}
      {isTracked && (
        <LogActivityModal
          open={showActivityModal}
          onClose={() => setShowActivityModal(false)}
          onSubmit={async (data) => {
            return await logActivity({
              activity_type: data.type,
              title: data.title,
              notes: data.notes,
            });
          }}
          isLoading={isLogging}
        />
      )}
    </motion.div>
  );
}

// =============================================================================
// Contact Overview Content (extracted from original expanded content)
// =============================================================================

interface ContactOverviewContentProps {
  contact: Contact;
  isTracked: boolean;
  isEnrolled: boolean;
  isTracking: boolean;
  onTrack: () => void;
  onEnroll: () => void;
}

function ContactOverviewContent({ contact, isTracked, isEnrolled, isTracking, onTrack, onEnroll }: ContactOverviewContentProps) {
  return (
    <>
      {/* Contact details grid */}
      <div className="grid grid-cols-2 gap-3">
        {contact.email && (
          <div className="flex items-center gap-2 text-xs">
            <Mail className="h-3.5 w-3.5 text-muted-foreground" />
            <a href={`mailto:${contact.email}`} className="text-accent hover:underline truncate">
              {contact.email}
            </a>
          </div>
        )}
        {contact.phone && (
          <div className="flex items-center gap-2 text-xs">
            <Phone className="h-3.5 w-3.5 text-muted-foreground" />
            <span className="text-secondary-foreground">{contact.phone}</span>
          </div>
        )}
        {contact.location && (
          <div className="flex items-center gap-2 text-xs">
            <MapPin className="h-3.5 w-3.5 text-muted-foreground" />
            <span className="text-secondary-foreground">{contact.location}</span>
          </div>
        )}
        {contact.linkedin_url && (
          <div className="flex items-center gap-2 text-xs">
            <Linkedin className="h-3.5 w-3.5 text-muted-foreground" />
            <a
              href={contact.linkedin_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent hover:underline flex items-center gap-1"
            >
              LinkedIn <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        )}
      </div>

      {/* Action buttons */}
      <div className="flex items-center gap-2">
        {!isTracked && (
          <Button
            size="sm"
            onClick={(e) => {
              e.stopPropagation();
              onTrack();
            }}
            disabled={isTracking}
          >
            {isTracking ? <Loader2 className="h-3.5 w-3.5 mr-1.5 animate-spin" /> : null}
            Track Contact
          </Button>
        )}
        {isTracked && !isEnrolled && (
          <Button
            size="sm"
            onClick={(e) => {
              e.stopPropagation();
              onEnroll();
            }}
          >
            <UserPlus className="h-3.5 w-3.5 mr-1.5" />
            Add to Sequence
          </Button>
        )}
        {isTracked && isEnrolled && (
          <span className="text-sm text-primary flex items-center gap-1.5 px-2">
            <UserPlus className="h-3.5 w-3.5" />
            In Sequence
          </span>
        )}
      </div>
    </>
  );
}

// =============================================================================
// Contact Timeline Content (compact inline timeline)
// =============================================================================

const CONTACT_ACTIVITY_CONFIG: Record<
  ContactActivityType,
  { icon: typeof Circle; color: string; bgColor: string }
> = {
  contact_added: {
    icon: UserPlus,
    color: 'text-blue-600',
    bgColor: 'bg-blue-100 dark:bg-blue-900/30',
  },
  email_sent: {
    icon: Mail,
    color: 'text-accent',
    bgColor: 'bg-accent/10',
  },
  email_received: {
    icon: MailOpen,
    color: 'text-green-600',
    bgColor: 'bg-green-100 dark:bg-green-900/30',
  },
  email_opened: {
    icon: MailOpen,
    color: 'text-purple-600',
    bgColor: 'bg-purple-100 dark:bg-purple-900/30',
  },
  call_logged: {
    icon: Phone,
    color: 'text-amber-600',
    bgColor: 'bg-amber-100 dark:bg-amber-900/30',
  },
  meeting_scheduled: {
    icon: Calendar,
    color: 'text-blue-600',
    bgColor: 'bg-blue-100 dark:bg-blue-900/30',
  },
  meeting_completed: {
    icon: CheckCircle2,
    color: 'text-green-600',
    bgColor: 'bg-green-100 dark:bg-green-900/30',
  },
  sequence_enrolled: {
    icon: Zap,
    color: 'text-accent',
    bgColor: 'bg-accent/10',
  },
  sequence_step: {
    icon: Mail,
    color: 'text-accent',
    bgColor: 'bg-accent/10',
  },
  sequence_completed: {
    icon: CheckCircle2,
    color: 'text-green-600',
    bgColor: 'bg-green-100 dark:bg-green-900/30',
  },
  warmth_changed: {
    icon: TrendingUp,
    color: 'text-amber-600',
    bgColor: 'bg-amber-100 dark:bg-amber-900/30',
  },
  note_added: {
    icon: MessageSquare,
    color: 'text-gray-600',
    bgColor: 'bg-gray-100 dark:bg-gray-800',
  },
  custom: {
    icon: Circle,
    color: 'text-gray-600',
    bgColor: 'bg-gray-100 dark:bg-gray-800',
  },
};

function formatContactActivityDate(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  // Future dates
  if (diffDays < 0) {
    const futureDays = Math.abs(diffDays);
    if (futureDays === 0) return 'Today';
    if (futureDays === 1) return 'Tomorrow';
    if (futureDays < 7) return `In ${futureDays} days`;
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  }

  // Past dates
  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays} days ago`;
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function formatContactActivityTime(dateStr: string): string {
  return new Date(dateStr).toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  });
}

function ContactTimelineContent({ contactId, onAddActivity }: { contactId: string; onAddActivity?: () => void }) {
  const { activities, isLoading, error } = useContactTimeline(contactId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-6 text-sm text-muted-foreground">
        Failed to load timeline
      </div>
    );
  }

  if (activities.length === 0) {
    return (
      <div className="text-center py-8">
        <History className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
        <p className="text-sm text-muted-foreground">No activity yet</p>
        <p className="text-xs text-muted-foreground mt-1">
          Activity will appear here as you interact with this contact.
        </p>
        {onAddActivity && (
          <Button size="sm" variant="secondary" className="mt-3" onClick={onAddActivity}>
            <Plus className="h-3.5 w-3.5 mr-1.5" />
            Log Interaction
          </Button>
        )}
      </div>
    );
  }

  // Group activities by date
  const groupedActivities = activities.reduce<Record<string, ContactActivity[]>>(
    (groups, activity) => {
      const date = formatContactActivityDate(activity.occurred_at);
      if (!groups[date]) {
        groups[date] = [];
      }
      groups[date].push(activity);
      return groups;
    },
    {}
  );

  return (
    <div className="space-y-4">
      {/* Header with Log Interaction button */}
      {onAddActivity && (
        <div className="flex items-center justify-between">
          <h4 className="text-xs font-medium text-muted-foreground">Timeline</h4>
          <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={onAddActivity}>
            <Plus className="h-3 w-3 mr-1" />
            Log Interaction
          </Button>
        </div>
      )}

      <div className="space-y-4 max-h-64 overflow-y-auto">
        {Object.entries(groupedActivities).map(([date, dayActivities]) => (
        <div key={date}>
          <h4 className="text-xs font-medium text-muted-foreground mb-2">{date}</h4>
          <div className="space-y-2">
            {dayActivities.map((activity) => {
              const config = CONTACT_ACTIVITY_CONFIG[activity.activity_type] || CONTACT_ACTIVITY_CONFIG.custom;
              const Icon = config.icon;

              return (
                <div
                  key={activity.id}
                  className="flex gap-2 p-2.5 bg-secondary/30 rounded-lg"
                >
                  <div
                    className={cn(
                      'flex-shrink-0 w-6 h-6 rounded-full flex items-center justify-center',
                      config.bgColor
                    )}
                  >
                    <Icon className={cn('h-3 w-3', config.color)} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-medium text-foreground truncate">
                        {activity.title}
                      </p>
                      <span className="text-[10px] text-muted-foreground flex-shrink-0">
                        {formatContactActivityTime(activity.occurred_at)}
                      </span>
                    </div>
                    {activity.notes && (
                      <p className="text-xs text-muted-foreground mt-0.5 line-clamp-2">{activity.notes}</p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
      </div>
    </div>
  );
}

// =============================================================================
// Contact Notes Content (compact inline notes editor)
// =============================================================================

interface ContactNotesContentProps {
  contactId: string;
  initialNotes: string;
  onSaved?: () => void;
}

function ContactNotesContent({ contactId, initialNotes, onSaved }: ContactNotesContentProps) {
  const [notes, setNotes] = useState(initialNotes);
  const [hasChanges, setHasChanges] = useState(false);
  const { updateNotes, isUpdating: isSaving } = useContactNotes(contactId, () => {
    setHasChanges(false);
    onSaved?.();
  });

  const handleChange = (value: string) => {
    setNotes(value);
    setHasChanges(value !== initialNotes);
  };

  const handleSave = async () => {
    await updateNotes(notes);
  };

  const handleCancel = () => {
    setNotes(initialNotes);
    setHasChanges(false);
  };

  return (
    <div className="space-y-3" onClick={(e) => e.stopPropagation()}>
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FileText className="h-3.5 w-3.5 text-muted-foreground" />
          <h4 className="text-xs font-medium text-foreground">Your Notes</h4>
        </div>
        {hasChanges && (
          <span className="text-[10px] text-muted-foreground">Unsaved changes</span>
        )}
      </div>

      <Textarea
        value={notes}
        onChange={(e) => handleChange(e.target.value)}
        placeholder="Add notes about this contact...

• How you know them
• Topics discussed
• Follow-up reminders"
        rows={6}
        className="text-sm resize-none"
        onClick={(e) => e.stopPropagation()}
      />

      {hasChanges && (
        <div className="flex items-center justify-end gap-2">
          <Button variant="ghost" size="sm" onClick={handleCancel} disabled={isSaving} className="h-7 text-xs">
            Cancel
          </Button>
          <Button size="sm" onClick={handleSave} disabled={isSaving} className="h-7 text-xs">
            {isSaving ? (
              <>
                <Loader2 className="h-3 w-3 mr-1 animate-spin" />
                Saving...
              </>
            ) : (
              'Save Notes'
            )}
          </Button>
        </div>
      )}

      {!notes && !hasChanges && (
        <p className="text-xs text-muted-foreground text-center py-2">
          Click above to add notes.
        </p>
      )}
    </div>
  );
}
