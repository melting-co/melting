import { useState } from 'react';
import { ExternalLink, Plus, Check, Search, Briefcase, TrendingUp } from 'lucide-react';
import { Dialog, DialogHeader, DialogTitle, DialogContent } from '@/components/ui/dialog';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { Signal } from '@/types';

interface SignalCompanyModalProps {
  signal: Signal | null;
  open: boolean;
  onClose: () => void;
  onTrack: (companyId: string) => Promise<void>;
  onFindCompany: (companyName: string) => void;
}

const signalTypeConfig = {
  hiring: {
    label: 'HIRING',
    badgeClass: 'bg-success/15 text-success border-success/30',
  },
  funding: {
    label: 'FUNDING',
    badgeClass: 'bg-warning/15 text-warning border-warning/30',
  },
  news: {
    label: 'NEWS',
    badgeClass: 'bg-accent/15 text-accent border-accent/30',
  },
};

function getCompanyInitial(name: string): string {
  return name.charAt(0).toUpperCase();
}

export function SignalCompanyModal({
  signal,
  open,
  onClose,
  onTrack,
  onFindCompany,
}: SignalCompanyModalProps) {
  const [isTracking, setIsTracking] = useState(false);
  const [justTracked, setJustTracked] = useState(false);

  if (!signal) return null;

  const config = signalTypeConfig[signal.type];
  const isTracked = signal.isTracked || justTracked;
  const hasCompanyId = !!signal.company_id;

  const handleTrack = async () => {
    if (!signal.company_id || isTracked) return;

    setIsTracking(true);
    try {
      await onTrack(signal.company_id);
      setJustTracked(true);
    } finally {
      setIsTracking(false);
    }
  };

  const handleFindCompany = () => {
    onFindCompany(signal.company_name);
    onClose();
  };

  const handleClose = () => {
    setJustTracked(false);
    onClose();
  };

  const handleExternalLink = () => {
    const url = signal.url || `https://${signal.company_domain}`;
    window.open(url, '_blank', 'noopener,noreferrer');
  };

  return (
    <Dialog open={open} onClose={handleClose} className="max-w-md">
      <DialogHeader onClose={handleClose}>
        <div className="flex items-start gap-4">
          <div className="w-14 h-14 rounded-xl bg-elevated flex items-center justify-center text-xl font-bold text-foreground">
            {getCompanyInitial(signal.company_name)}
          </div>
          <div className="flex-1">
            <DialogTitle>{signal.company_name}</DialogTitle>
            <div className="flex items-center gap-2 mt-1 flex-wrap">
              <Badge className={config.badgeClass}>
                {config.label}
              </Badge>
              <span className="text-xs text-muted-foreground">{signal.title}</span>
            </div>
          </div>
        </div>
      </DialogHeader>

      <DialogContent>
        {/* Signal description */}
        {signal.description && (
          <p className="text-sm text-muted-foreground-foreground leading-relaxed mb-4">
            {signal.description}
          </p>
        )}

        {/* Company info grid */}
        <div className="grid grid-cols-2 gap-3 mb-5">
          <div className="rounded-lg border border-border bg-muted/30 p-2.5">
            <div className="flex items-center gap-1.5 mb-0.5">
              <Briefcase className="w-3 h-3 text-muted-foreground" />
              <p className="text-[10px] text-muted-foreground uppercase tracking-wider">Domain</p>
            </div>
            <p className="text-xs font-medium text-foreground">{signal.company_domain}</p>
          </div>

          <div className="rounded-lg border border-border bg-muted/30 p-2.5">
            <div className="flex items-center gap-1.5 mb-0.5">
              <TrendingUp className="w-3 h-3 text-muted-foreground" />
              <p className="text-[10px] text-muted-foreground uppercase tracking-wider">Signal</p>
            </div>
            <p className="text-xs font-medium text-foreground">{signal.type}</p>
          </div>
        </div>

        {/* Matching roles hint */}
        {signal.matchingRoles && signal.matchingRoles > 0 && (
          <div className="flex items-center gap-2 text-sm mb-4 p-2 rounded-lg bg-success/20 border border-success/30">
            <Briefcase className="h-4 w-4 text-success" />
            <span className="text-success">{signal.matchingRoles} roles match your profile</span>
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-2">
          {hasCompanyId ? (
            <Button
              className="flex-1"
              variant={isTracked ? 'secondary' : 'default'}
              onClick={handleTrack}
              disabled={isTracked || isTracking}
            >
              {isTracked ? (
                <>
                  <Check className="w-4 h-4 mr-2" />
                  Tracking
                </>
              ) : isTracking ? (
                'Tracking...'
              ) : (
                <>
                  <Plus className="w-4 h-4 mr-2" />
                  Track Company
                </>
              )}
            </Button>
          ) : (
            <Button className="flex-1" onClick={handleFindCompany}>
              <Search className="w-4 h-4 mr-2" />
              Find Company
            </Button>
          )}

          <Button variant="outline" onClick={handleExternalLink}>
            <ExternalLink className="w-4 h-4" />
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
