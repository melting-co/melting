import { Plus, Clock, FileEdit } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';

interface QuickActionsProps {
  onTrackCompany?: () => void;
  pendingFollowupsCount?: number;
  draftMessagesCount?: number;
}

export function QuickActions({
  onTrackCompany,
  pendingFollowupsCount = 0,
  draftMessagesCount = 0,
}: QuickActionsProps) {
  return (
    <Card className="p-6">
      <h3 className="text-sm font-medium text-secondary mb-4">Quick Actions</h3>
      <div className="space-y-2">
        <Button
          variant="outline"
          className="w-full justify-start"
          onClick={onTrackCompany}
        >
          <Plus className="w-4 h-4 mr-2" />
          Track Company
        </Button>

        <Button
          variant="outline"
          className="w-full justify-between"
          disabled={pendingFollowupsCount === 0}
        >
          <span className="flex items-center">
            <Clock className="w-4 h-4 mr-2" />
            Pending Followups
          </span>
          {pendingFollowupsCount > 0 && (
            <span className="bg-orange-500/10 text-orange-500 text-xs font-medium px-2 py-0.5 rounded">
              {pendingFollowupsCount}
            </span>
          )}
        </Button>

        <Button
          variant="outline"
          className="w-full justify-between"
          disabled={draftMessagesCount === 0}
        >
          <span className="flex items-center">
            <FileEdit className="w-4 h-4 mr-2" />
            Review Drafts
          </span>
          {draftMessagesCount > 0 && (
            <span className="bg-blue-500/10 text-blue-500 text-xs font-medium px-2 py-0.5 rounded">
              {draftMessagesCount}
            </span>
          )}
        </Button>
      </div>
    </Card>
  );
}
