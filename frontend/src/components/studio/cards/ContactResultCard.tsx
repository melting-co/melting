import { Users } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { useTrackContact } from '@/hooks/useTrackContact';
import type { ContactSummary } from '@/types/studio';
import { EntityListCard } from './EntityListCard';

interface ContactResultCardProps {
  label: string;
  items: ContactSummary[];
}

export function ContactResultCard({ label, items }: ContactResultCardProps) {
  const { trackContact } = useTrackContact();

  return (
    <EntityListCard<ContactSummary>
      label={label}
      items={items}
      icon={Users}
      renderCompact={(contact) => contact.name}
      renderExpanded={(contact) => (
        <div className="space-y-1">
          <p className="text-sm font-medium">{contact.name}</p>
          {contact.title && (
            <p className="text-xs text-muted-foreground">{contact.title}</p>
          )}
          <p className="text-xs text-muted-foreground">{contact.company}</p>
          {contact.email && (
            <p className="text-xs text-muted-foreground">{contact.email}</p>
          )}
          <div className="flex items-center gap-2 pt-1">
            <Button
              variant="outline"
              size="sm"
              onClick={() => trackContact({ contactId: contact.contact_id })}
            >
              Track
            </Button>
          </div>
        </div>
      )}
    />
  );
}
