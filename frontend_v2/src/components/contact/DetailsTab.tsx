import { useState } from 'react';
import {
  Mail,
  Linkedin,
  Phone,
  MapPin,
  Building2,
  Copy,
  Check,
  ExternalLink,
  Edit3,
  Loader2,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui';
import type { TrackedContact } from '@/types';

interface DetailsTabProps {
  contact: TrackedContact;
  onEnrich?: () => Promise<void>;
  isEnriching?: boolean;
  onEdit?: () => void;
}

export function DetailsTab({ contact, onEnrich, isEnriching, onEdit }: DetailsTabProps) {
  const [copiedEmail, setCopiedEmail] = useState(false);

  const handleCopyEmail = async () => {
    if (contact.email) {
      await navigator.clipboard.writeText(contact.email);
      setCopiedEmail(true);
      setTimeout(() => setCopiedEmail(false), 2000);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-primary">Details</h3>
        {onEdit && (
          <Button size="sm" variant="ghost" onClick={onEdit}>
            <Edit3 className="h-4 w-4 mr-1" />
            Edit
          </Button>
        )}
      </div>

      {/* Contact Info */}
      <div className="bg-surface rounded-lg border border-border p-4">
        <h4 className="text-xs font-medium text-muted uppercase tracking-wider mb-3">
          Contact Info
        </h4>
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm">
              <span className="text-muted w-20">Name</span>
              <span className="text-primary font-medium">
                {contact.first_name} {contact.last_name}
              </span>
            </div>
          </div>

          {contact.title && (
            <div className="flex items-center gap-2 text-sm">
              <span className="text-muted w-20">Title</span>
              <span className="text-primary">{contact.title}</span>
            </div>
          )}

          {contact.email ? (
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm">
                <Mail className="h-4 w-4 text-muted" />
                <span className="text-primary">{contact.email}</span>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={handleCopyEmail}
                  className="p-1.5 rounded hover:bg-elevated text-muted hover:text-secondary transition-colors"
                  title="Copy email"
                >
                  {copiedEmail ? (
                    <Check className="h-4 w-4 text-success" />
                  ) : (
                    <Copy className="h-4 w-4" />
                  )}
                </button>
              </div>
            </div>
          ) : (
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm">
                <Mail className="h-4 w-4 text-muted" />
                <span className="text-muted italic">No email</span>
              </div>
              {onEnrich && (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={onEnrich}
                  disabled={isEnriching}
                >
                  {isEnriching ? (
                    <Loader2 className="h-3 w-3 animate-spin mr-1" />
                  ) : (
                    <Sparkles className="h-3 w-3 mr-1" />
                  )}
                  Get Email
                </Button>
              )}
            </div>
          )}

          {contact.linkedin_url && (
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm">
                <Linkedin className="h-4 w-4 text-muted" />
                <span className="text-primary truncate max-w-[200px]">
                  {contact.linkedin_url.replace('https://linkedin.com/in/', '')}
                </span>
              </div>
              <a
                href={contact.linkedin_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-accent hover:text-accent-hover flex items-center gap-1"
              >
                Open
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          )}

          {contact.phone && (
            <div className="flex items-center gap-2 text-sm">
              <Phone className="h-4 w-4 text-muted" />
              <span className="text-primary">{contact.phone}</span>
            </div>
          )}

          {contact.location && (
            <div className="flex items-center gap-2 text-sm">
              <MapPin className="h-4 w-4 text-muted" />
              <span className="text-secondary">{contact.location}</span>
            </div>
          )}
        </div>
      </div>

      {/* Company Info */}
      {contact.company && (
        <div className="bg-surface rounded-lg border border-border p-4">
          <h4 className="text-xs font-medium text-muted uppercase tracking-wider mb-3">
            Company
          </h4>
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-elevated flex items-center justify-center">
              <Building2 className="h-5 w-5 text-secondary" />
            </div>
            <div className="flex-1">
              <p className="text-sm font-medium text-primary">{contact.company.name}</p>
              <p className="text-xs text-secondary">{contact.company.domain}</p>
            </div>
            <Link
              to={`/companies/${contact.company.id}`}
              className="text-xs text-accent hover:text-accent-hover"
            >
              View Company
            </Link>
          </div>
        </div>
      )}

      {/* Enriched Data */}
      {(contact.seniority || contact.department) && (
        <div className="bg-surface rounded-lg border border-border p-4">
          <h4 className="text-xs font-medium text-muted uppercase tracking-wider mb-3">
            Enriched Data
          </h4>
          <div className="space-y-3">
            {contact.seniority && (
              <div className="flex items-center gap-2 text-sm">
                <span className="text-muted w-24">Seniority</span>
                <span className="text-primary">{contact.seniority}</span>
              </div>
            )}
            {contact.department && (
              <div className="flex items-center gap-2 text-sm">
                <span className="text-muted w-24">Department</span>
                <span className="text-primary">{contact.department}</span>
              </div>
            )}
          </div>
        </div>
      )}

    </div>
  );
}
