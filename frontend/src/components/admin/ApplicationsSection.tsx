import { useState, useEffect } from 'react';
import { ChevronDown, ChevronUp, Check, Clock, Send, FileText } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { useToast } from '@/contexts/ToastContext';
import { useAdminApplications } from '@/hooks/useAdminApplications';
import type { Application, ApplicationStatus } from '@/types/applications';
import {
  JOB_SEARCH_STAGE_LABELS,
  URGENCY_LABELS,
  CURRENT_STATUS_LABELS,
} from '@/types/applications';

const STATUS_FILTERS: { label: string; value: ApplicationStatus | undefined }[] = [
  { label: 'All', value: undefined },
  { label: 'Pending', value: 'pending' },
  { label: 'Approved', value: 'approved' },
  { label: 'Waitlisted', value: 'waitlisted' },
];

function formatDate(dateStr: string | null): string {
  if (!dateStr) return 'N/A';
  return new Date(dateStr).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

function StatusBadge({ status }: { status: ApplicationStatus }) {
  const styles: Record<ApplicationStatus, string> = {
    pending: 'bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400',
    approved: 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400',
    waitlisted: 'bg-gray-100 text-gray-800 dark:bg-gray-900/30 dark:text-gray-400',
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${styles[status]}`}
    >
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}

interface ApplicationRowProps {
  application: Application;
  onApprove: (id: string) => Promise<void>;
  onWaitlist: (id: string) => Promise<void>;
  onResendInvite: (id: string) => Promise<void>;
  onUpdateNotes: (id: string, notes: string) => Promise<void>;
}

function ApplicationRow({
  application,
  onApprove,
  onWaitlist,
  onResendInvite,
  onUpdateNotes,
}: ApplicationRowProps) {
  const [expanded, setExpanded] = useState(false);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [notes, setNotes] = useState(application.admin_notes || '');
  const [notesSaving, setNotesSaving] = useState(false);
  const { toast } = useToast();

  const handleAction = async (action: string, fn: () => Promise<void>) => {
    setActionLoading(action);
    try {
      await fn();
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : `Failed to ${action}`,
        variant: 'error',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleSaveNotes = async () => {
    setNotesSaving(true);
    try {
      await onUpdateNotes(application.id, notes);
      toast({ title: 'Notes saved', variant: 'success' });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : 'Failed to save notes',
        variant: 'error',
      });
    } finally {
      setNotesSaving(false);
    }
  };

  return (
    <>
      <tr className="hover:bg-muted/30">
        <td className="px-6 py-4">
          <div>
            <div className="font-medium text-foreground">{application.name}</div>
            <div className="text-sm text-muted-foreground">{application.email}</div>
          </div>
        </td>
        <td className="px-6 py-4">
          <StatusBadge status={application.status} />
        </td>
        <td className="px-6 py-4 text-sm text-muted-foreground">
          {formatDate(application.created_at)}
        </td>
        <td className="px-6 py-4 text-right">
          <div className="flex justify-end gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setExpanded(!expanded)}
              className="gap-1"
            >
              <FileText className="h-4 w-4" />
              {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </Button>

            {application.status === 'pending' && (
              <>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    handleAction('approve', async () => {
                      await onApprove(application.id);
                      toast({ title: 'Application approved, invite sent', variant: 'success' });
                    })
                  }
                  disabled={actionLoading !== null}
                  className="gap-1 text-green-600 hover:text-green-700"
                >
                  {actionLoading === 'approve' ? (
                    <Spinner size="sm" />
                  ) : (
                    <Check className="h-4 w-4" />
                  )}
                  Approve
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    handleAction('waitlist', async () => {
                      await onWaitlist(application.id);
                      toast({ title: 'Application waitlisted', variant: 'success' });
                    })
                  }
                  disabled={actionLoading !== null}
                  className="gap-1"
                >
                  {actionLoading === 'waitlist' ? (
                    <Spinner size="sm" />
                  ) : (
                    <Clock className="h-4 w-4" />
                  )}
                  Waitlist
                </Button>
              </>
            )}

            {application.status === 'waitlisted' && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() =>
                  handleAction('approve', async () => {
                    await onApprove(application.id);
                    toast({ title: 'Application approved, invite sent', variant: 'success' });
                  })
                }
                disabled={actionLoading !== null}
                className="gap-1 text-green-600 hover:text-green-700"
              >
                {actionLoading === 'approve' ? (
                  <Spinner size="sm" />
                ) : (
                  <Check className="h-4 w-4" />
                )}
                Approve
              </Button>
            )}

            {application.status === 'approved' && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() =>
                  handleAction('resend', async () => {
                    await onResendInvite(application.id);
                    toast({ title: 'Invite resent with new password', variant: 'success' });
                  })
                }
                disabled={actionLoading !== null}
                className="gap-1"
              >
                {actionLoading === 'resend' ? <Spinner size="sm" /> : <Send className="h-4 w-4" />}
                Resend Invite
              </Button>
            )}
          </div>
        </td>
      </tr>

      {expanded && (
        <tr className="bg-muted/20">
          <td colSpan={4} className="px-6 py-4">
            <div className="grid grid-cols-2 gap-6">
              <div className="space-y-3">
                <div>
                  <h4 className="text-sm font-medium text-muted-foreground mb-1">Job Search Stage</h4>
                  <p className="text-sm">{JOB_SEARCH_STAGE_LABELS[application.job_search_stage]}</p>
                </div>
                <div>
                  <h4 className="text-sm font-medium text-muted-foreground mb-1">Urgency</h4>
                  <p className="text-sm">{URGENCY_LABELS[application.urgency]}</p>
                </div>
                <div>
                  <h4 className="text-sm font-medium text-muted-foreground mb-1">Current Status</h4>
                  <p className="text-sm">{CURRENT_STATUS_LABELS[application.current_status]}</p>
                </div>
                {application.linkedin_url && (
                  <div>
                    <h4 className="text-sm font-medium text-muted-foreground mb-1">LinkedIn</h4>
                    <a
                      href={application.linkedin_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-sm text-primary hover:underline"
                    >
                      {application.linkedin_url}
                    </a>
                  </div>
                )}
              </div>
              <div className="space-y-3">
                {application.referral_source && (
                  <div>
                    <h4 className="text-sm font-medium text-muted-foreground mb-1">Referral Source</h4>
                    <p className="text-sm">{application.referral_source}</p>
                  </div>
                )}
                {application.additional_info && (
                  <div>
                    <h4 className="text-sm font-medium text-muted-foreground mb-1">Additional Info</h4>
                    <p className="text-sm">{application.additional_info}</p>
                  </div>
                )}
              </div>
            </div>

            <div className="mt-6 pt-4 border-t border-border">
              <h4 className="text-sm font-medium text-muted-foreground mb-2">Admin Notes</h4>
              <div className="flex gap-2">
                <textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Add notes about this application..."
                  className="flex-1 min-h-[80px] px-3 py-2 text-sm rounded-md border border-input bg-background placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                />
                <Button
                  onClick={handleSaveNotes}
                  disabled={notesSaving || notes === (application.admin_notes || '')}
                  size="sm"
                  className="self-end"
                >
                  {notesSaving ? <Spinner size="sm" /> : 'Save'}
                </Button>
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export function ApplicationsSection() {
  const [statusFilter, setStatusFilter] = useState<ApplicationStatus | undefined>(undefined);
  const {
    applications,
    total,
    loading,
    error,
    fetchApplications,
    approveApplication,
    waitlistApplication,
    resendInvite,
    updateNotes,
  } = useAdminApplications();

  useEffect(() => {
    fetchApplications(statusFilter);
  }, [fetchApplications, statusFilter]);

  const handleApprove = async (id: string) => {
    await approveApplication(id);
  };

  const handleWaitlist = async (id: string) => {
    await waitlistApplication(id);
  };

  const handleResendInvite = async (id: string) => {
    await resendInvite(id);
  };

  const handleUpdateNotes = async (id: string, notes: string) => {
    await updateNotes(id, notes);
  };

  const pendingCount = applications.filter((a) => a.status === 'pending').length;

  return (
    <div className="bg-card rounded-lg border border-border overflow-hidden">
      <div className="px-6 py-4 border-b border-border flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold flex items-center gap-2">
            Applications
            {pendingCount > 0 && statusFilter !== 'pending' && (
              <span className="text-xs bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-400 px-2 py-0.5 rounded-full">
                {pendingCount} pending
              </span>
            )}
          </h2>
          <p className="text-sm text-muted-foreground">Review and approve user applications</p>
        </div>
        <div className="flex gap-1">
          {STATUS_FILTERS.map((filter) => (
            <Button
              key={filter.label}
              variant={statusFilter === filter.value ? 'secondary' : 'ghost'}
              size="sm"
              onClick={() => setStatusFilter(filter.value)}
            >
              {filter.label}
            </Button>
          ))}
        </div>
      </div>

      {loading && (
        <div className="flex justify-center py-12">
          <Spinner size="lg" />
        </div>
      )}

      {error && (
        <div className="bg-destructive/10 text-destructive px-6 py-4">{error}</div>
      )}

      {!loading && !error && applications.length === 0 && (
        <div className="text-center py-12 text-muted-foreground">
          No applications found
          {statusFilter && ` with status "${statusFilter}"`}
        </div>
      )}

      {!loading && !error && applications.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-muted/50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Applicant
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Status
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Applied
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {applications.map((application) => (
                <ApplicationRow
                  key={application.id}
                  application={application}
                  onApprove={handleApprove}
                  onWaitlist={handleWaitlist}
                  onResendInvite={handleResendInvite}
                  onUpdateNotes={handleUpdateNotes}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}

      {!loading && !error && total > applications.length && (
        <div className="px-6 py-4 border-t border-border text-center text-sm text-muted-foreground">
          Showing {applications.length} of {total} applications
        </div>
      )}
    </div>
  );
}
