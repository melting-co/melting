import { Zap } from 'lucide-react';
import { EntityListCard } from './EntityListCard';

interface SignalItem {
  type: string;
  company_name?: string;
  title?: string;
  date?: string;
  summary?: string;
}

interface SignalResultCardProps {
  label: string;
  items: SignalItem[];
}

export function SignalResultCard({ label, items }: SignalResultCardProps) {
  return (
    <EntityListCard<SignalItem>
      label={label}
      items={items}
      icon={Zap}
      renderCompact={(item) => item.title ?? item.type}
      renderExpanded={(item) => (
        <div className="space-y-1.5">
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center rounded-full bg-elevated px-2 py-0.5 text-xs text-muted-foreground">
              {item.type}
            </span>
            {item.company_name && (
              <span className="text-xs text-muted-foreground">{item.company_name}</span>
            )}
          </div>
          {item.date && (
            <p className="text-xs text-muted-foreground">{item.date}</p>
          )}
          {item.summary && (
            <p className="text-sm text-foreground/80 leading-relaxed">{item.summary}</p>
          )}
        </div>
      )}
    />
  );
}
