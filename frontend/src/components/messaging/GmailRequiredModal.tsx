/**
 * Modal shown when user tries to send an email without Gmail access.
 * Shows different messages based on the user's Gmail test request state.
 */

import { Mail, AlertTriangle, Clock } from 'lucide-react';
import { Dialog, DialogHeader, DialogTitle, DialogContent, Button } from '@/components/ui';
import { useGmailConnect, useGmailTestRequest } from '@/hooks';

interface GmailRequiredModalProps {
  open: boolean;
  onClose: () => void;
}

export function GmailRequiredModal({ open, onClose }: GmailRequiredModalProps) {
  const { connect, isConnecting, error } = useGmailConnect();
  const { requestStatus, isSubmitting, submitRequest } = useGmailTestRequest();

  const handleConnect = async () => {
    await connect();
  };

  const handleRequestAccess = async () => {
    const success = await submitRequest();
    if (success) {
      // Stay open so user sees the "pending" state
    }
  };

  const renderContent = () => {
    if (requestStatus === 'none') {
      return (
        <>
          <p className="text-foreground font-medium mb-2">Gmail access required</p>
          <p className="text-muted-foreground text-sm mb-6">
            Gmail integration is currently in limited beta. Request access to start sending emails through Melting.
          </p>
          <div className="flex items-center justify-center gap-3">
            <Button variant="ghost" onClick={onClose}>Cancel</Button>
            <Button onClick={handleRequestAccess} disabled={isSubmitting}>
              <Mail className="h-4 w-4 mr-2" />
              {isSubmitting ? 'Requesting...' : 'Request Gmail Access'}
            </Button>
          </div>
        </>
      );
    }

    if (requestStatus === 'pending') {
      return (
        <>
          <p className="text-foreground font-medium mb-2">Gmail request pending</p>
          <p className="text-muted-foreground text-sm mb-6">
            Your Gmail access request is being reviewed. You'll receive an email when approved.
          </p>
          <Button variant="ghost" onClick={onClose}>OK</Button>
        </>
      );
    }

    // resolved but not connected
    return (
      <>
        <p className="text-foreground font-medium mb-2">Connect Gmail to send emails</p>
        <p className="text-muted-foreground text-sm mb-6">
          Your access has been approved! Connect your Gmail account to start sending emails.
        </p>
        {error && <p className="text-error text-sm mb-4">{error}</p>}
        <div className="flex items-center justify-center gap-3">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={handleConnect} disabled={isConnecting}>
            <Mail className="h-4 w-4 mr-2" />
            {isConnecting ? 'Connecting...' : 'Connect Gmail'}
          </Button>
        </div>
      </>
    );
  };

  const icon = requestStatus === 'pending' ? Clock : AlertTriangle;
  const IconComponent = icon;

  return (
    <Dialog open={open} onClose={onClose} className="max-w-md">
      <DialogHeader onClose={onClose}>
        <DialogTitle>Gmail Connection Required</DialogTitle>
      </DialogHeader>

      <DialogContent>
        <div className="text-center py-4">
          <div className="w-12 h-12 rounded-full bg-warning/20 flex items-center justify-center mx-auto mb-4">
            <IconComponent className="h-6 w-6 text-warning" />
          </div>
          {renderContent()}
        </div>
      </DialogContent>
    </Dialog>
  );
}
