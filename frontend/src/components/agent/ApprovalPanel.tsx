import { AlertTriangle } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card';
import type { ApprovalRequest } from '@/types/agent';

interface ApprovalPanelProps {
  request: ApprovalRequest;
  onApprove: () => void;
  onReject: () => void;
  isLoading?: boolean;
}

export function ApprovalPanel({
  request,
  onApprove,
  onReject,
  isLoading = false,
}: ApprovalPanelProps) {
  return (
    <Card className="border-warning/50 bg-warning/5">
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 text-base text-warning">
          <AlertTriangle className="h-4 w-4" />
          Approval Required
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-sm text-primary">{request.message}</p>

        <div className="bg-background rounded-md p-3">
          <p className="text-xs text-muted mb-1">Tool: {formatToolName(request.tool_name)}</p>
          {Object.keys(request.tool_args).length > 0 && (
            <pre className="text-xs text-secondary overflow-x-auto">
              {JSON.stringify(request.tool_args, null, 2)}
            </pre>
          )}
        </div>
      </CardContent>
      <CardFooter className="gap-2">
        <Button
          variant="secondary"
          size="sm"
          onClick={onReject}
          disabled={isLoading}
          className="flex-1"
        >
          Reject
        </Button>
        <Button
          size="sm"
          onClick={onApprove}
          disabled={isLoading}
          className="flex-1"
        >
          {isLoading ? 'Processing...' : 'Approve'}
        </Button>
      </CardFooter>
    </Card>
  );
}

function formatToolName(name: string): string {
  return name
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}
