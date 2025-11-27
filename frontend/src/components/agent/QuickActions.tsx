import { Briefcase, Users, Search, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface QuickActionsProps {
  onAction: (prompt: string) => void;
  disabled?: boolean;
}

const QUICK_ACTIONS = [
  {
    label: 'Find jobs',
    prompt: 'Find open job positions at this company that match my skills.',
    icon: Briefcase,
  },
  {
    label: 'Find contacts',
    prompt: 'Find relevant contacts at this company I could reach out to.',
    icon: Users,
  },
  {
    label: 'Research company',
    prompt: 'Give me a detailed overview of this company including their mission, recent news, and culture.',
    icon: Search,
  },
];

export function QuickActions({ onAction, disabled = false }: QuickActionsProps) {
  return (
    <div className="space-y-2">
      <p className="text-xs text-muted flex items-center gap-1">
        <Sparkles className="h-3 w-3" />
        Quick actions
      </p>
      <div className="flex flex-wrap gap-2">
        {QUICK_ACTIONS.map((action) => (
          <Button
            key={action.label}
            variant="secondary"
            size="sm"
            onClick={() => onAction(action.prompt)}
            disabled={disabled}
            className="gap-1.5"
          >
            <action.icon className="h-3.5 w-3.5" />
            {action.label}
          </Button>
        ))}
      </div>
    </div>
  );
}
