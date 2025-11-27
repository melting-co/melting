import { useState } from 'react';
import { Users, Mail, Linkedin, MapPin, Phone, Sparkles, ChevronDown, ChevronUp, Check, Loader2 } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { EmptyState } from '@/components/shared/EmptyState';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { API_ENDPOINTS } from '@/lib/constants';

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
}

interface ContactsListProps {
  contacts: Contact[];
  isLoading: boolean;
  onFindContacts: () => void;
  onContactEnriched?: (contact: Contact) => void;
}

export function ContactsList({ contacts, isLoading, onFindContacts, onContactEnriched }: ContactsListProps) {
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

  if (contacts.length === 0) {
    return (
      <EmptyState
        icon={Users}
        title="No contacts found"
        description="Ask the Company Expert to find relevant contacts at this company."
        action={{
          label: 'Find Contacts',
          onClick: onFindContacts,
        }}
      />
    );
  }

  return (
    <div className="space-y-3">
      {contacts.map((contact) => (
        <ContactCard
          key={contact.id}
          contact={contact}
          onEnriched={onContactEnriched}
        />
      ))}
    </div>
  );
}

interface ContactCardProps {
  contact: Contact;
  onEnriched?: (contact: Contact) => void;
}

function ContactCard({ contact, onEnriched }: ContactCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [isEnriching, setIsEnriching] = useState(false);
  const [localContact, setLocalContact] = useState(contact);
  const authenticatedFetch = useAuthenticatedFetch();

  const isEnriched = !!localContact.enriched_at;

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
    <Card
      className="hover:bg-elevated/50 transition-colors cursor-pointer"
      onClick={() => setIsExpanded(!isExpanded)}
    >
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          {/* Avatar */}
          <div className="h-10 w-10 rounded-full bg-accent/20 flex items-center justify-center flex-shrink-0">
            <span className="text-accent font-medium">
              {getInitials(localContact.name)}
            </span>
          </div>

          {/* Info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2">
              <h3 className="font-medium text-primary">{localContact.name}</h3>
              {isEnriched && (
                <span className="text-xs bg-success/20 text-success px-1.5 py-0.5 rounded flex items-center gap-1">
                  <Check className="h-3 w-3" />
                  Enriched
                </span>
              )}
            </div>
            {localContact.title && (
              <p className="text-sm text-secondary mt-0.5">{localContact.title}</p>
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
            {localContact.email && (
              <a
                href={`mailto:${localContact.email}`}
                className="text-secondary hover:text-accent transition-colors p-1"
                title={localContact.email}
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
                <Linkedin className="h-4 w-4" />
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
                    <Linkedin className="h-3.5 w-3.5" />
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
  );
}

function getInitials(name: string): string {
  return name
    .split(' ')
    .map((n) => n[0])
    .join('')
    .toUpperCase()
    .slice(0, 2);
}
