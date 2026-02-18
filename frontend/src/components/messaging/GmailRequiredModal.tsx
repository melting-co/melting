/**
 * Modal shown when user tries to send an email without Gmail connected.
 */

import { Mail, AlertTriangle } from 'lucide-react';
import { Dialog, DialogHeader, DialogTitle, DialogContent, Button } from '@/components/ui';
import { useGmailConnect } from '@/hooks';

interface GmailRequiredModalProps {
  open: boolean;
  onClose: () => void;
}

export function GmailRequiredModal({ open, onClose }: GmailRequiredModalProps) {
  const { connect, isConnecting, error } = useGmailConnect();

  const handleConnect = async () => {
    await connect();
    // Note: connect() redirects to Google OAuth, so we don't need to close the modal
  };

  return (
    <Dialog open={open} onClose={onClose} className="max-w-md">
      <DialogHeader onClose={onClose}>
        <DialogTitle>Gmail Connection Required</DialogTitle>
      </DialogHeader>

      <DialogContent>
        <div className="text-center py-4">
          <div className="w-12 h-12 rounded-full bg-warning/10 flex items-center justify-center mx-auto mb-4">
            <AlertTriangle className="h-6 w-6 text-warning" />
          </div>

          <p className="text-foreground font-medium mb-2">
            Connect Gmail to send emails
          </p>
          <p className="text-muted-foreground text-sm mb-6">
            To send emails through Melting, you need to connect your Gmail account.
            This allows us to send emails on your behalf.
          </p>

          {error && (
            <p className="text-error text-sm mb-4">{error}</p>
          )}

          <div className="flex items-center justify-center gap-3">
            <Button variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button onClick={handleConnect} disabled={isConnecting}>
              <Mail className="h-4 w-4 mr-2" />
              {isConnecting ? 'Connecting...' : 'Connect Gmail'}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
