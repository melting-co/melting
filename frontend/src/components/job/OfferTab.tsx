import { Award, DollarSign, Coins, Gift, Calendar, Clock, CheckCircle2, XCircle } from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import type { JobOffer } from '@/types';

interface OfferTabProps {
  offer: JobOffer | null;
  onRecordOffer: () => void;
  onAcceptOffer: () => void;
  onDeclineOffer: () => void;
}

function formatCurrency(amount: number): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(amount);
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString('en-US', {
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  });
}

function getDaysUntilDeadline(deadline: string): number {
  const now = new Date();
  const deadlineDate = new Date(deadline);
  return Math.ceil((deadlineDate.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
}

export function OfferTab({
  offer,
  onRecordOffer,
  onAcceptOffer,
  onDeclineOffer,
}: OfferTabProps) {
  // No offer yet
  if (!offer) {
    return (
      <div className="text-center py-12">
        <Award className="h-12 w-12 text-muted mx-auto mb-4" />
        <h3 className="text-lg font-medium text-primary mb-2">No offer yet</h3>
        <p className="text-secondary text-sm mb-6">
          When you receive an offer, record it here to track details and make your
          decision.
        </p>
        <Button onClick={onRecordOffer}>
          <Award className="h-4 w-4 mr-2" />
          Record Offer
        </Button>
      </div>
    );
  }

  const isAccepted = offer.status === 'accepted';
  const isDeclined = offer.status === 'declined';
  const isPending = offer.status === 'pending';
  const daysUntilDeadline = offer.deadline ? getDaysUntilDeadline(offer.deadline) : null;
  const isDeadlineUrgent = daysUntilDeadline !== null && daysUntilDeadline <= 3;
  const isDeadlinePassed = daysUntilDeadline !== null && daysUntilDeadline < 0;

  return (
    <div className="space-y-6">
      {/* Status Banner */}
      {isAccepted && (
        <div className="p-4 bg-green-50 dark:bg-green-900/20 rounded-lg border border-green-200 dark:border-green-800">
          <div className="flex items-center gap-3">
            <CheckCircle2 className="h-5 w-5 text-green-600" />
            <div>
              <p className="text-sm font-medium text-green-800 dark:text-green-200">
                Offer Accepted
              </p>
              {offer.accepted_at && (
                <p className="text-xs text-green-600 dark:text-green-400">
                  Accepted on {formatDate(offer.accepted_at)}
                </p>
              )}
              {offer.start_date && (
                <p className="text-xs text-green-600 dark:text-green-400">
                  Start date: {formatDate(offer.start_date)}
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {isDeclined && (
        <div className="p-4 bg-red-50 dark:bg-red-900/20 rounded-lg border border-red-200 dark:border-red-800">
          <div className="flex items-center gap-3">
            <XCircle className="h-5 w-5 text-red-600" />
            <div>
              <p className="text-sm font-medium text-red-800 dark:text-red-200">
                Offer Declined
              </p>
              {offer.declined_at && (
                <p className="text-xs text-red-600 dark:text-red-400">
                  Declined on {formatDate(offer.declined_at)}
                </p>
              )}
              {offer.decline_reason && (
                <p className="text-xs text-red-600 dark:text-red-400 mt-1">
                  Reason: {offer.decline_reason}
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Deadline Warning */}
      {isPending && offer.deadline && (
        <div
          className={cn(
            'p-4 rounded-lg border',
            isDeadlinePassed
              ? 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800'
              : isDeadlineUrgent
                ? 'bg-amber-50 dark:bg-amber-900/20 border-amber-200 dark:border-amber-800'
                : 'bg-blue-50 dark:bg-blue-900/20 border-blue-200 dark:border-blue-800'
          )}
        >
          <div className="flex items-center gap-3">
            <Clock
              className={cn(
                'h-5 w-5',
                isDeadlinePassed
                  ? 'text-red-600'
                  : isDeadlineUrgent
                    ? 'text-amber-600'
                    : 'text-blue-600'
              )}
            />
            <div>
              <p
                className={cn(
                  'text-sm font-medium',
                  isDeadlinePassed
                    ? 'text-red-800 dark:text-red-200'
                    : isDeadlineUrgent
                      ? 'text-amber-800 dark:text-amber-200'
                      : 'text-blue-800 dark:text-blue-200'
                )}
              >
                {isDeadlinePassed
                  ? 'Deadline passed'
                  : daysUntilDeadline === 0
                    ? 'Deadline is today!'
                    : daysUntilDeadline === 1
                      ? 'Deadline is tomorrow'
                      : `${daysUntilDeadline} days until deadline`}
              </p>
              <p
                className={cn(
                  'text-xs',
                  isDeadlinePassed
                    ? 'text-red-600 dark:text-red-400'
                    : isDeadlineUrgent
                      ? 'text-amber-600 dark:text-amber-400'
                      : 'text-blue-600 dark:text-blue-400'
                )}
              >
                {formatDate(offer.deadline)}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Offer Details */}
      <div>
        <h3 className="text-sm font-medium text-primary mb-3">Offer Details</h3>
        <div className="grid grid-cols-2 gap-4">
          {offer.salary && (
            <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
              <DollarSign className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
              <div>
                <p className="text-xs text-muted mb-1">Base Salary</p>
                <p className="text-lg font-semibold text-primary">
                  {formatCurrency(offer.salary)}
                </p>
              </div>
            </div>
          )}

          {offer.equity && (
            <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
              <Coins className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
              <div>
                <p className="text-xs text-muted mb-1">Equity</p>
                <p className="text-lg font-semibold text-primary">{offer.equity}</p>
              </div>
            </div>
          )}

          {offer.bonus && (
            <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
              <Gift className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
              <div>
                <p className="text-xs text-muted mb-1">Signing Bonus</p>
                <p className="text-lg font-semibold text-primary">
                  {formatCurrency(offer.bonus)}
                </p>
              </div>
            </div>
          )}

          {offer.deadline && (
            <div className="flex items-start gap-3 p-4 bg-surface rounded-lg border border-border">
              <Calendar className="h-5 w-5 text-muted flex-shrink-0 mt-0.5" />
              <div>
                <p className="text-xs text-muted mb-1">Deadline</p>
                <p className="text-sm font-medium text-primary">
                  {formatDate(offer.deadline)}
                </p>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Recorded date */}
      <p className="text-xs text-muted">
        Offer recorded on {formatDate(offer.recorded_at)}
      </p>

      {/* Action Buttons */}
      {isPending && (
        <div className="flex items-center gap-3 pt-4 border-t border-border">
          <Button onClick={onAcceptOffer} className="flex-1">
            <CheckCircle2 className="h-4 w-4 mr-2" />
            Accept Offer
          </Button>
          <Button variant="ghost" onClick={onDeclineOffer} className="flex-1">
            <XCircle className="h-4 w-4 mr-2" />
            Decline Offer
          </Button>
        </div>
      )}
    </div>
  );
}
