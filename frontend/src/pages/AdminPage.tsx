import { useState, useEffect } from 'react';
import { Navigate } from 'react-router-dom';
import {
  Loader2,
  AlertCircle,
  Users,
  ClipboardList,
  BarChart3,
  Coins,
  Check,
  X,
  Shield,
  ShieldOff,
  Trash2,
  Key,
  Copy,
  ExternalLink,
  Puzzle,
  Mail,
  Cpu,
  ChevronDown,
  ChevronRight,
} from 'lucide-react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui';
import { Button, Badge } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { useAdminUsers, useAdminApplications, useAdminStats, useAdminCredits, useAdminAgentSpend } from '@/hooks';
import type { AgentSpendDetail } from '@/hooks/useAdmin';
import { API_ENDPOINTS } from '@/lib/constants';
import type { AdminUser } from '@/types/admin';
import type { Application } from '@/types/application';
import type { ApolloCreditStats, OpenAIUsageStats } from '@/hooks/useAdmin';
import { cn } from '@/lib/utils';

export function AdminPage() {
  const { isAdmin, isLoading: authLoading } = useAuth();

  // Auth loading
  if (authLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Not admin - redirect
  if (!isAdmin) {
    return <Navigate to="/" replace />;
  }

  return (
    <div className="max-w-6xl mx-auto px-6 py-8">
      <h1 className="text-2xl font-semibold text-foreground mb-6">Admin</h1>

      <Tabs defaultValue="applications">
        <TabsList>
          <TabsTrigger value="applications">
            <ClipboardList className="h-4 w-4 mr-2" />
            Applications
          </TabsTrigger>
          <TabsTrigger value="users">
            <Users className="h-4 w-4 mr-2" />
            Users
          </TabsTrigger>
          <TabsTrigger value="stats">
            <BarChart3 className="h-4 w-4 mr-2" />
            Stats
          </TabsTrigger>
          <TabsTrigger value="credits">
            <Coins className="h-4 w-4 mr-2" />
            Credits
          </TabsTrigger>
          <TabsTrigger value="agent-spend">
            <Cpu className="h-4 w-4 mr-2" />
            Agent Spend
          </TabsTrigger>
          <TabsTrigger value="extension">
            <Puzzle className="h-4 w-4 mr-2" />
            Extension
          </TabsTrigger>
          <TabsTrigger value="gmail-requests">
            <Mail className="h-4 w-4 mr-2" />
            Gmail Requests
          </TabsTrigger>
        </TabsList>

        <TabsContent value="applications">
          <ApplicationsTab />
        </TabsContent>

        <TabsContent value="users">
          <UsersTab />
        </TabsContent>

        <TabsContent value="stats">
          <StatsTab />
        </TabsContent>

        <TabsContent value="credits">
          <CreditsTab />
        </TabsContent>

        <TabsContent value="agent-spend">
          <AgentSpendTab />
        </TabsContent>

        <TabsContent value="extension">
          <ExtensionTab />
        </TabsContent>

        <TabsContent value="gmail-requests">
          <GmailRequestsTab />
        </TabsContent>
      </Tabs>
    </div>
  );
}

// =============================================================================
// Applications Tab
// =============================================================================

function ApplicationsTab() {
  const {
    applications,
    isLoading,
    error,
    refetch,
    approveApplication,
    rejectApplication,
    updateNotes,
    isUpdating,
    filter,
    setFilter,
  } = useAdminApplications();
  const [tempPassword, setTempPassword] = useState<{ applicationId: string; password: string } | null>(null);

  const handleApprove = async (applicationId: string) => {
    const result = await approveApplication(applicationId);
    if (result) {
      setTempPassword({ applicationId, password: result.temporary_password });
    }
  };

  const handleReject = async (applicationId: string) => {
    if (confirm('Are you sure you want to reject this application?')) {
      await rejectApplication(applicationId);
    }
  };

  const copyPassword = (password: string) => {
    navigator.clipboard.writeText(password);
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          Try Again
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Filter */}
      <div className="flex items-center gap-2">
        <span className="text-sm text-muted-foreground">Filter:</span>
        {(['pending', 'approved', 'rejected', null] as const).map((status) => (
          <button
            key={status ?? 'all'}
            onClick={() => setFilter(status)}
            className={cn(
              'px-3 py-1.5 rounded-md text-sm transition-colors',
              filter === status
                ? 'bg-accent text-white'
                : 'bg-surface border border-border text-muted-foreground hover:bg-elevated'
            )}
          >
            {status === null ? 'All' : status.charAt(0).toUpperCase() + status.slice(1)}
          </button>
        ))}
      </div>

      {/* Temp password modal */}
      {tempPassword && (
        <div className="p-4 rounded-lg bg-success/20 border border-success/30">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-success">User account created!</p>
              <p className="text-sm text-muted-foreground mt-1">
                Temporary password: <code className="bg-elevated px-2 py-0.5 rounded">{tempPassword.password}</code>
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => copyPassword(tempPassword.password)}
              >
                <Copy className="h-4 w-4" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setTempPassword(null)}
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Applications list */}
      {applications.length === 0 ? (
        <div className="text-center py-12 rounded-lg border border-dashed border-border">
          <ClipboardList className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
          <p className="text-muted-foreground">No {filter ? filter : ''} applications</p>
        </div>
      ) : (
        <div className="space-y-3">
          {applications.map((app) => (
            <ApplicationCard
              key={app.id}
              application={app}
              onApprove={() => handleApprove(app.id)}
              onReject={() => handleReject(app.id)}
              onUpdateNotes={(notes) => updateNotes(app.id, notes)}
              isUpdating={isUpdating}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function ApplicationCard({
  application,
  onApprove,
  onReject,
  onUpdateNotes,
  isUpdating,
}: {
  application: Application;
  onApprove: () => void;
  onReject: () => void;
  onUpdateNotes: (notes: string) => void;
  isUpdating: boolean;
}) {
  const [showNotes, setShowNotes] = useState(false);
  const [notes, setNotes] = useState(application.admin_notes ?? '');

  const statusColors = {
    pending: 'bg-warning/20 text-warning border-warning/30',
    approved: 'bg-success/20 text-success border-success/30',
    rejected: 'bg-error/20 text-error border-error/30',
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start justify-between">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h3 className="font-medium text-foreground">{application.name}</h3>
            <Badge className={statusColors[application.status]}>
              {application.status}
            </Badge>
          </div>
          <p className="text-sm text-muted-foreground">{application.email}</p>
          {application.linkedin_url && (
            <a
              href={application.linkedin_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-accent hover:underline inline-flex items-center gap-1"
            >
              LinkedIn <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>

        {application.status === 'pending' && (
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={onApprove}
              disabled={isUpdating}
              className="text-success hover:text-success"
            >
              <Check className="h-4 w-4 mr-1" />
              Approve
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={onReject}
              disabled={isUpdating}
              className="text-error hover:text-error"
            >
              <X className="h-4 w-4 mr-1" />
              Reject
            </Button>
          </div>
        )}
      </div>

      <div className="mt-3 grid grid-cols-3 gap-4 text-sm">
        <div>
          <span className="text-muted-foreground">Stage:</span>{' '}
          <span className="text-muted-foreground">{application.job_search_stage}</span>
        </div>
        <div>
          <span className="text-muted-foreground">Urgency:</span>{' '}
          <span className="text-muted-foreground">{application.urgency}</span>
        </div>
        <div>
          <span className="text-muted-foreground">Status:</span>{' '}
          <span className="text-muted-foreground">{application.current_status}</span>
        </div>
      </div>

      {application.additional_info && (
        <p className="mt-2 text-sm text-muted-foreground bg-elevated p-2 rounded">
          {application.additional_info}
        </p>
      )}

      <div className="mt-3 pt-3 border-t border-border flex items-center justify-between">
        <span className="text-xs text-muted-foreground">
          Applied: {formatDate(application.created_at)}
          {application.referral_source && ` • Via: ${application.referral_source}`}
        </span>

        <button
          className="text-xs text-accent hover:underline"
          onClick={() => setShowNotes(!showNotes)}
        >
          {showNotes ? 'Hide notes' : 'Add notes'}
        </button>
      </div>

      {showNotes && (
        <div className="mt-3 space-y-2">
          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Admin notes..."
            className="w-full p-2 rounded-lg bg-elevated border border-border text-sm text-foreground resize-none focus:outline-none focus:ring-2 focus:ring-accent"
            rows={2}
          />
          <Button
            size="sm"
            onClick={() => onUpdateNotes(notes)}
            disabled={isUpdating || notes === application.admin_notes}
          >
            Save Notes
          </Button>
        </div>
      )}
    </div>
  );
}

// =============================================================================
// Users Tab
// =============================================================================

function UsersTab() {
  const { users, isLoading, error, refetch, updateUser, deleteUser, resetPassword, isUpdating } =
    useAdminUsers();
  const { user: currentUser } = useAuth();
  const [tempPassword, setTempPassword] = useState<{ userId: string; password: string } | null>(null);

  const handleToggleAdmin = async (user: AdminUser) => {
    if (user.id === currentUser?.id) {
      alert("You can't modify your own admin status");
      return;
    }
    await updateUser(user.id, { is_admin: !user.is_admin });
  };

  const handleToggleActive = async (user: AdminUser) => {
    if (user.id === currentUser?.id) {
      alert("You can't deactivate your own account");
      return;
    }
    await updateUser(user.id, { is_active: !user.is_active });
  };

  const handleDelete = async (user: AdminUser) => {
    if (user.id === currentUser?.id) {
      alert("You can't delete your own account");
      return;
    }
    if (confirm(`Are you sure you want to permanently delete ${user.email}? This cannot be undone.`)) {
      await deleteUser(user.id);
    }
  };

  const handleResetPassword = async (user: AdminUser) => {
    const result = await resetPassword(user.id);
    if (result) {
      setTempPassword({ userId: user.id, password: result.temporary_password });
    }
  };

  const copyPassword = (password: string) => {
    navigator.clipboard.writeText(password);
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          Try Again
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Temp password modal */}
      {tempPassword && (
        <div className="p-4 rounded-lg bg-accent/20 border border-accent/30">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-accent">Password reset!</p>
              <p className="text-sm text-muted-foreground mt-1">
                Temporary password: <code className="bg-elevated px-2 py-0.5 rounded">{tempPassword.password}</code>
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => copyPassword(tempPassword.password)}
              >
                <Copy className="h-4 w-4" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setTempPassword(null)}
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Users table */}
      <div className="rounded-lg border border-border overflow-hidden">
        <table className="w-full">
          <thead className="bg-elevated">
            <tr>
              <th className="text-left px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                User
              </th>
              <th className="text-left px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                Status
              </th>
              <th className="text-left px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                Last Login
              </th>
              <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                Actions
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {users.map((user) => (
              <tr key={user.id} className="bg-surface hover:bg-elevated/50">
                <td className="px-4 py-3">
                  <div>
                    <p className="text-sm font-medium text-foreground">
                      {user.first_name && user.last_name
                        ? `${user.first_name} ${user.last_name}`
                        : user.email.split('@')[0]}
                    </p>
                    <p className="text-xs text-muted-foreground">{user.email}</p>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-2">
                    {user.is_admin && (
                      <Badge className="bg-accent/20 text-accent border-accent/30">Admin</Badge>
                    )}
                    {user.is_active ? (
                      <Badge className="bg-success/20 text-success border-success/30">Active</Badge>
                    ) : (
                      <Badge className="bg-error/20 text-error border-error/30">Inactive</Badge>
                    )}
                    {user.id === currentUser?.id && (
                      <Badge className="bg-muted/10 text-muted-foreground border-muted/20">You</Badge>
                    )}
                  </div>
                </td>
                <td className="px-4 py-3 text-sm text-muted-foreground">
                  {user.last_login
                    ? new Date(user.last_login).toLocaleDateString('en-US', {
                        month: 'short',
                        day: 'numeric',
                        year: 'numeric',
                      })
                    : 'Never'}
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center justify-end gap-1">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleToggleAdmin(user)}
                      disabled={isUpdating || user.id === currentUser?.id}
                      title={user.is_admin ? 'Remove admin' : 'Make admin'}
                    >
                      {user.is_admin ? (
                        <ShieldOff className="h-4 w-4 text-warning" />
                      ) : (
                        <Shield className="h-4 w-4" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleToggleActive(user)}
                      disabled={isUpdating || user.id === currentUser?.id}
                      title={user.is_active ? 'Deactivate' : 'Activate'}
                    >
                      {user.is_active ? (
                        <X className="h-4 w-4 text-error" />
                      ) : (
                        <Check className="h-4 w-4 text-success" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleResetPassword(user)}
                      disabled={isUpdating}
                      title="Reset password"
                    >
                      <Key className="h-4 w-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleDelete(user)}
                      disabled={isUpdating || user.id === currentUser?.id}
                      title="Delete user"
                      className="text-error hover:text-error"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="text-xs text-muted-foreground">
        {users.length} total user{users.length !== 1 ? 's' : ''}
      </p>
    </div>
  );
}

// =============================================================================
// Stats Tab
// =============================================================================

function StatsTab() {
  const { stats, usage, isLoading, error, refetch, usageDays, setUsageDays } = useAdminStats();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          Try Again
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Platform Stats */}
      {stats && (
        <section>
          <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide mb-4">
            Platform Overview
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <StatCard label="Total Users" value={stats.total_users} />
            <StatCard label="Total Companies" value={stats.total_companies} />
            <StatCard label="Active Jobs" value={stats.total_active_jobs} />
            <StatCard label="Total Contacts" value={stats.total_contacts} />
            <StatCard label="Pending Applications" value={stats.pending_applications} highlight={stats.pending_applications > 0} />
            <StatCard label="Enriched Companies" value={stats.enriched_companies} />
            <StatCard label="Jobs (7 days)" value={stats.jobs_last_7_days} />
            <StatCard label="Companies (7 days)" value={stats.companies_last_7_days} />
          </div>
        </section>
      )}

      {/* Usage Stats */}
      {usage && (
        <section>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide">
              Sourcing Activity
            </h3>
            <div className="flex items-center gap-2">
              <span className="text-sm text-muted-foreground">Period:</span>
              {[7, 30, 90].map((days) => (
                <button
                  key={days}
                  onClick={() => setUsageDays(days)}
                  className={cn(
                    'px-2 py-1 rounded text-xs transition-colors',
                    usageDays === days
                      ? 'bg-accent text-white'
                      : 'bg-surface border border-border text-muted-foreground hover:bg-elevated'
                  )}
                >
                  {days}d
                </button>
              ))}
            </div>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <StatCard label="Companies Discovered" value={usage.companies_discovered} />
            <StatCard label="Companies Enriched" value={usage.companies_enriched} />
            <StatCard label="Jobs Discovered" value={usage.jobs_discovered} />
            <StatCard label="Contacts Discovered" value={usage.contacts_discovered} />
            <StatCard label="Scrape Failures" value={usage.scrape_failures} highlight={usage.scrape_failures > 0} isNegative />
            <StatCard label="Contact Search Failures" value={usage.contact_search_failures} highlight={usage.contact_search_failures > 0} isNegative />
          </div>
        </section>
      )}
    </div>
  );
}

function StatCard({
  label,
  value,
  highlight = false,
  isNegative = false,
}: {
  label: string;
  value: number;
  highlight?: boolean;
  isNegative?: boolean;
}) {
  return (
    <div
      className={cn(
        'rounded-lg border p-4',
        highlight && isNegative
          ? 'border-error/30 bg-error/10'
          : highlight
          ? 'border-warning/30 bg-warning/10'
          : 'border-border bg-surface'
      )}
    >
      <p className="text-xs text-muted-foreground uppercase tracking-wide">{label}</p>
      <p
        className={cn(
          'text-2xl font-semibold mt-1',
          highlight && isNegative ? 'text-error' : highlight ? 'text-warning' : 'text-foreground'
        )}
      >
        {value.toLocaleString()}
      </p>
    </div>
  );
}

// =============================================================================
// Credits Tab
// =============================================================================

const OPERATION_DISPLAY_NAMES: Record<string, string> = {
  enrich_person: 'Person Enrichment',
  bulk_enrich_people: 'Bulk Person Enrichment',
  bulk_enrich_organizations: 'Bulk Org Enrichment',
  get_job_postings: 'Job Postings',
  enrich_organization: 'Org Enrichment',
};

function formatOperationName(operationType: string): string {
  return OPERATION_DISPLAY_NAMES[operationType] ??
    operationType.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

function getProgressColor(percent: number): string {
  if (percent > 90) return 'bg-error';
  if (percent >= 70) return 'bg-warning';
  return 'bg-success';
}

function formatPeriodLabel(period: string): string {
  // period is "YYYY-MM"
  const date = new Date(`${period}-01T00:00:00`);
  return date.toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
}

function CreditsTab() {
  const { apolloCredits, openaiUsage, isLoading, error, refetch } = useAdminCredits();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          Try Again
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {apolloCredits && (
        <div className="space-y-6">
          <ApolloCreditsCard credits={apolloCredits} />

          {apolloCredits.by_operation.length > 0 && (
            <section>
              <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide mb-3">
                Apollo Usage by Operation
              </h3>
              <div className="rounded-lg border border-border overflow-hidden">
                <table className="w-full">
                  <thead className="bg-elevated">
                    <tr>
                      <th className="text-left px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Operation
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Credits
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Requests
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {apolloCredits.by_operation.map((op) => (
                      <tr key={op.operation_type} className="bg-surface">
                        <td className="px-4 py-3 text-sm text-foreground">
                          {formatOperationName(op.operation_type)}
                        </td>
                        <td className="px-4 py-3 text-sm text-foreground text-right">
                          {op.units_used.toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-sm text-muted-foreground text-right">
                          {op.request_count.toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {apolloCredits.by_user.length > 0 && (
            <section>
              <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide mb-3">
                Apollo Usage by User
              </h3>
              <div className="rounded-lg border border-border overflow-hidden">
                <table className="w-full">
                  <thead className="bg-elevated">
                    <tr>
                      <th className="text-left px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        User
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Credits
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Requests
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {apolloCredits.by_user.map((user) => (
                      <tr key={user.user_id} className="bg-surface">
                        <td className="px-4 py-3 text-sm text-foreground">
                          {user.username}
                        </td>
                        <td className="px-4 py-3 text-sm text-foreground text-right">
                          {user.units_used.toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-sm text-muted-foreground text-right">
                          {user.request_count.toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      )}

      {openaiUsage && (
        <div className="space-y-6">
          <OpenAIUsageCard usage={openaiUsage} />

          {openaiUsage.by_operation.length > 0 && (
            <section>
              <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide mb-3">
                OpenAI Usage by Operation
              </h3>
              <div className="rounded-lg border border-border overflow-hidden">
                <table className="w-full">
                  <thead className="bg-elevated">
                    <tr>
                      <th className="text-left px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Operation
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Tokens
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Cost
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Requests
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {openaiUsage.by_operation.map((op) => (
                      <tr key={op.operation_type} className="bg-surface">
                        <td className="px-4 py-3 text-sm text-foreground">
                          {formatOperationName(op.operation_type)}
                        </td>
                        <td className="px-4 py-3 text-sm text-foreground text-right">
                          {op.units_used.toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-sm text-foreground text-right">
                          {formatCentsToDollars(op.total_cost_cents)}
                        </td>
                        <td className="px-4 py-3 text-sm text-muted-foreground text-right">
                          {op.request_count.toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {openaiUsage.by_user.length > 0 && (
            <section>
              <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide mb-3">
                OpenAI Usage by User
              </h3>
              <div className="rounded-lg border border-border overflow-hidden">
                <table className="w-full">
                  <thead className="bg-elevated">
                    <tr>
                      <th className="text-left px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        User
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Tokens
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Cost
                      </th>
                      <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        Requests
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {openaiUsage.by_user.map((user) => (
                      <tr key={user.user_id} className="bg-surface">
                        <td className="px-4 py-3 text-sm text-foreground">
                          {user.username}
                        </td>
                        <td className="px-4 py-3 text-sm text-foreground text-right">
                          {user.units_used.toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-sm text-foreground text-right">
                          {formatCentsToDollars(user.total_cost_cents)}
                        </td>
                        <td className="px-4 py-3 text-sm text-muted-foreground text-right">
                          {user.request_count.toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}

function formatCentsToDollars(cents: number): string {
  return `$${(cents / 100).toFixed(2)}`;
}

function OpenAIUsageCard({ usage }: { usage: OpenAIUsageStats }) {
  const progressColor = getProgressColor(usage.percent_used);

  return (
    <div className="rounded-lg border border-border bg-surface p-6">
      <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide mb-4">
        OpenAI Usage — {formatPeriodLabel(usage.period)}
      </h3>

      <div className="space-y-3">
        <div className="flex items-baseline justify-between">
          <p className="text-2xl font-semibold text-foreground">
            {formatCentsToDollars(usage.cost_cents)} / {formatCentsToDollars(usage.budget_cents)}
            <span className="text-sm font-normal text-muted-foreground ml-2">
              spent ({usage.percent_used}%)
            </span>
          </p>
        </div>

        <div className="w-full h-3 bg-elevated rounded-full overflow-hidden">
          <div
            className={cn('h-full rounded-full transition-all', progressColor)}
            style={{ width: `${Math.min(usage.percent_used, 100)}%` }}
          />
        </div>

        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>{formatCentsToDollars(usage.budget_remaining_cents)} remaining</span>
          <span>{usage.tokens_used.toLocaleString()} tokens</span>
        </div>
      </div>
    </div>
  );
}

function ApolloCreditsCard({ credits }: { credits: ApolloCreditStats }) {
  const progressColor = getProgressColor(credits.percent_used);

  return (
    <div className="rounded-lg border border-border bg-surface p-6">
      <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide mb-4">
        Apollo Credits — {formatPeriodLabel(credits.period)}
      </h3>

      <div className="space-y-3">
        <div className="flex items-baseline justify-between">
          <p className="text-2xl font-semibold text-foreground">
            {credits.credits_used.toLocaleString()} / {credits.credits_limit.toLocaleString()}
            <span className="text-sm font-normal text-muted-foreground ml-2">
              credits used ({credits.percent_used}%)
            </span>
          </p>
        </div>

        <div className="w-full h-3 bg-elevated rounded-full overflow-hidden">
          <div
            className={cn('h-full rounded-full transition-all', progressColor)}
            style={{ width: `${Math.min(credits.percent_used, 100)}%` }}
          />
        </div>

        <p className="text-sm text-muted-foreground">
          {credits.credits_remaining.toLocaleString()} remaining
        </p>
      </div>
    </div>
  );
}

function ExtensionTab() {
  const [version, setVersion] = useState('');
  const [isActive, setIsActive] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  useEffect(() => {
    fetch(`https://storage.googleapis.com/melting-io-content/extension/status.json?t=${Date.now()}`)
      .then((r) => r.json())
      .then((data) => {
        setIsActive(data.is_active ?? false);
        setVersion(data.version ?? '');
      })
      .catch(() => {})
      .finally(() => setIsLoading(false));
  }, []);

  const save = async (active: boolean) => {
    setIsSaving(true);
    setError(null);
    try {
      const response = await authenticatedFetch<{ status: string; data: { is_active: boolean; version: string | null } }>(
        API_ENDPOINTS.ADMIN.EXTENSION_STATUS,
        { method: 'PUT', body: { is_active: active, version: version || null } },
      );
      if (response.status === 'success' && response.data) {
        setIsActive(response.data.is_active);
        setVersion(response.data.version ?? '');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update');
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-border bg-surface p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-medium text-foreground">Extension Review Status</h3>
          <Badge className={isActive ? 'bg-warning/20 text-warning border-warning/30' : 'bg-success/20 text-success border-success/30'}>
            {isActive ? 'In Review' : 'Approved'}
          </Badge>
        </div>

        <div className="space-y-2">
          <label className="text-sm text-muted-foreground">Version</label>
          <input
            type="text"
            value={version}
            onChange={(e) => setVersion(e.target.value)}
            placeholder="e.g. v0.3.0"
            className="w-full px-3 py-2 rounded-lg bg-elevated border border-border text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>

        {error && (
          <p className="text-sm text-error flex items-center gap-2">
            <AlertCircle className="w-4 h-4" /> {error}
          </p>
        )}

        <div className="flex items-center gap-3">
          {!isActive ? (
            <Button onClick={() => save(true)} disabled={isSaving || !version.trim()}>
              {isSaving ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : null}
              Flag as In Review
            </Button>
          ) : (
            <Button onClick={() => save(false)} disabled={isSaving} className="bg-success hover:bg-success/90 text-white">
              {isSaving ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <Check className="h-4 w-4 mr-2" />}
              Mark as Approved
            </Button>
          )}
        </div>
      </div>

      {isActive && version && (
        <div className="rounded-lg border border-border bg-surface p-6 space-y-3">
          <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide">Banner Preview</h3>
          <div className="bg-warning/20 border border-warning/30 rounded-lg px-4 py-2.5 flex items-center gap-3">
            <AlertCircle className="w-4 h-4 text-warning flex-shrink-0" />
            <p className="text-sm text-foreground">
              Extension <strong>{version}</strong> is pending Web Store review.{' '}
              <span className="text-primary">Download latest</span>
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

interface GmailTestRequest {
  id: string;
  user_id: string;
  user_email: string;
  requested_at: string;
  signup_date: string;
}

function GmailRequestsTab() {
  const [requests, setRequests] = useState<GmailTestRequest[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [resolvingId, setResolvingId] = useState<string | null>(null);
  const authenticatedFetch = useAuthenticatedFetch();

  const fetchRequests = async () => {
    setIsLoading(true);
    try {
      const response = await authenticatedFetch<{
        status: string;
        data: { requests: GmailTestRequest[]; count: number };
      }>(API_ENDPOINTS.ADMIN.GMAIL_TEST_REQUESTS);
      if (response.status === 'success' && response.data) {
        setRequests(response.data.requests);
      }
    } catch {
      // ignore
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchRequests();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const handleResolve = async (requestId: string) => {
    setResolvingId(requestId);
    try {
      const response = await authenticatedFetch<{ status: string }>(
        API_ENDPOINTS.ADMIN.RESOLVE_GMAIL_TEST_REQUEST(requestId),
        { method: 'POST' },
      );
      if (response.status === 'success') {
        setRequests((prev) => prev.filter((r) => r.id !== requestId));
      }
    } catch {
      // ignore
    } finally {
      setResolvingId(null);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (requests.length === 0) {
    return (
      <div className="text-center py-16">
        <Mail className="w-8 h-8 text-muted-foreground mx-auto mb-3 opacity-40" />
        <p className="text-sm text-muted-foreground">No pending requests</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        {requests.length} pending {requests.length === 1 ? 'request' : 'requests'}
      </p>

      <div className="rounded-lg border border-border overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="bg-elevated border-b border-border">
              <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wider px-4 py-3">User Email</th>
              <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wider px-4 py-3">Request Date</th>
              <th className="text-left text-xs font-medium text-muted-foreground uppercase tracking-wider px-4 py-3">Signup Date</th>
              <th className="text-right text-xs font-medium text-muted-foreground uppercase tracking-wider px-4 py-3">Action</th>
            </tr>
          </thead>
          <tbody>
            {requests.map((req) => (
              <tr key={req.id} className="border-b border-border last:border-0 hover:bg-elevated/50">
                <td className="px-4 py-3 text-sm text-foreground">{req.user_email}</td>
                <td className="px-4 py-3 text-sm text-muted-foreground">
                  {new Date(req.requested_at).toLocaleDateString()}
                </td>
                <td className="px-4 py-3 text-sm text-muted-foreground">
                  {new Date(req.signup_date).toLocaleDateString()}
                </td>
                <td className="px-4 py-3 text-right">
                  <Button
                    size="sm"
                    onClick={() => handleResolve(req.id)}
                    disabled={resolvingId === req.id}
                  >
                    {resolvingId === req.id ? (
                      <Loader2 className="h-4 w-4 animate-spin mr-1" />
                    ) : (
                      <Check className="h-4 w-4 mr-1" />
                    )}
                    Resolve
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// =============================================================================
// Agent Spend Tab
// =============================================================================

function AgentSpendTab() {
  const { spendSummary, platformCredits, isLoading, error, refetch, getUserSpend, setCredits, setPlatformCredits, isUpdating } =
    useAdminAgentSpend();
  const [expandedUser, setExpandedUser] = useState<string | null>(null);
  const [userDetail, setUserDetail] = useState<AgentSpendDetail | null>(null);

  const handleExpand = async (userId: string) => {
    if (expandedUser === userId) {
      setExpandedUser(null);
      setUserDetail(null);
      return;
    }
    setExpandedUser(userId);
    const detail = await getUserSpend(userId);
    setUserDetail(detail);
  };

  const handleAdjust = async (userId: string, email: string) => {
    const input = prompt(`Set new credit balance (in cents) for ${email}:`);
    if (input === null) return;
    const cents = parseInt(input, 10);
    if (isNaN(cents)) return;
    await setCredits(userId, cents);
  };

  const handleSetPlatformCredits = async () => {
    const current = platformCredits?.balance_cents ?? 0;
    const input = prompt(`Set platform credit balance (in cents).\nCurrent: ${current} (${formatCentsToDollars(current)}):`);
    if (input === null) return;
    const cents = parseInt(input, 10);
    if (isNaN(cents) || cents < 0) return;
    await setPlatformCredits(cents);
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-16">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-16">
        <AlertCircle className="h-8 w-8 text-error mx-auto mb-2" />
        <p className="text-error mb-4">{error}</p>
        <Button variant="secondary" onClick={refetch}>
          Try Again
        </Button>
      </div>
    );
  }

  const spent = platformCredits
    ? platformCredits.initial_balance_cents - platformCredits.balance_cents
    : 0;
  const spentPct = platformCredits && platformCredits.initial_balance_cents > 0
    ? Math.round((spent / platformCredits.initial_balance_cents) * 100)
    : 0;

  return (
    <div className="space-y-4">
      {platformCredits && (
        <div className="rounded-lg border border-border bg-surface p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wide">
              Platform Wallet
            </h3>
            <Button variant="secondary" size="sm" onClick={handleSetPlatformCredits} disabled={isUpdating}>
              Set Balance
            </Button>
          </div>
          <div className="flex items-baseline gap-2 mb-3">
            <span className="text-2xl font-semibold text-foreground">
              {formatCentsToDollars(platformCredits.balance_cents)}
            </span>
            <span className="text-sm text-muted-foreground">
              remaining of {formatCentsToDollars(platformCredits.initial_balance_cents)}
            </span>
          </div>
          {platformCredits.initial_balance_cents > 0 && (
            <div>
              <div className="flex justify-between text-xs text-muted-foreground mb-1">
                <span>{formatCentsToDollars(spent)} spent ({spentPct}%)</span>
              </div>
              <div className="w-full bg-elevated rounded-full h-2">
                <div
                  className={`h-2 rounded-full transition-all ${
                    spentPct >= 90 ? 'bg-error' : spentPct >= 70 ? 'bg-warning' : 'bg-success'
                  }`}
                  style={{ width: `${Math.min(spentPct, 100)}%` }}
                />
              </div>
            </div>
          )}
          {platformCredits.updated_at && (
            <p className="text-xs text-muted-foreground mt-2">
              Last updated: {new Date(platformCredits.updated_at).toLocaleString()}
            </p>
          )}
        </div>
      )}

      <div className="rounded-lg border border-border overflow-hidden">
        <table className="w-full">
          <thead className="bg-elevated">
            <tr>
              <th className="text-left px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">Email</th>
              <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">Runs</th>
              <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">Total Spent</th>
              <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">Balance</th>
              <th className="text-right px-4 py-3 text-xs font-medium text-muted-foreground uppercase tracking-wide">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {spendSummary.map((user) => (
              <>
                <tr
                  key={user.user_id}
                  className="bg-surface hover:bg-elevated/50 cursor-pointer"
                  onClick={() => handleExpand(user.user_id)}
                >
                  <td className="px-4 py-3 text-sm text-foreground">
                    <div className="flex items-center gap-2">
                      {expandedUser === user.user_id ? (
                        <ChevronDown className="h-4 w-4 text-muted-foreground flex-shrink-0" />
                      ) : (
                        <ChevronRight className="h-4 w-4 text-muted-foreground flex-shrink-0" />
                      )}
                      {user.email}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-sm text-foreground text-right">{user.run_count}</td>
                  <td className="px-4 py-3 text-sm text-foreground text-right">
                    {formatCentsToDollars(user.total_spent_cents)}
                  </td>
                  <td className="px-4 py-3 text-sm text-foreground text-right">
                    {formatCentsToDollars(user.credit_balance_cents)}
                  </td>
                  <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleAdjust(user.user_id, user.email)}
                      disabled={isUpdating}
                    >
                      Adjust
                    </Button>
                  </td>
                </tr>
                {expandedUser === user.user_id && userDetail && (
                  <tr key={`${user.user_id}-detail`} className="bg-elevated/30">
                    <td colSpan={5} className="px-6 py-4">
                      <div className="space-y-4">
                        {userDetail.by_day.length > 0 && (
                          <div>
                            <h4 className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-2">
                              By Day
                            </h4>
                            <table className="w-full text-sm">
                              <thead>
                                <tr className="border-b border-border">
                                  <th className="text-left pb-2 text-xs text-muted-foreground font-medium">Day</th>
                                  <th className="text-right pb-2 text-xs text-muted-foreground font-medium">Runs</th>
                                  <th className="text-right pb-2 text-xs text-muted-foreground font-medium">Cost</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-border/50">
                                {userDetail.by_day.map((day) => (
                                  <tr key={day.day}>
                                    <td className="py-1.5 text-foreground">{day.day}</td>
                                    <td className="py-1.5 text-foreground text-right">{day.run_count}</td>
                                    <td className="py-1.5 text-foreground text-right">
                                      {formatCentsToDollars(day.cost_cents)}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}

                        {userDetail.runs.length > 0 && (
                          <div>
                            <h4 className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-2">
                              Recent Runs
                            </h4>
                            <table className="w-full text-sm">
                              <thead>
                                <tr className="border-b border-border">
                                  <th className="text-left pb-2 text-xs text-muted-foreground font-medium">Model</th>
                                  <th className="text-left pb-2 text-xs text-muted-foreground font-medium">Status</th>
                                  <th className="text-right pb-2 text-xs text-muted-foreground font-medium">Cost</th>
                                  <th className="text-right pb-2 text-xs text-muted-foreground font-medium">Input Tokens</th>
                                  <th className="text-right pb-2 text-xs text-muted-foreground font-medium">Output Tokens</th>
                                  <th className="text-right pb-2 text-xs text-muted-foreground font-medium">Date</th>
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-border/50">
                                {userDetail.runs.map((run) => (
                                  <tr key={run.id}>
                                    <td className="py-1.5 text-foreground font-mono text-xs">{run.model}</td>
                                    <td className="py-1.5">
                                      <span
                                        className={cn(
                                          'text-xs',
                                          run.status === 'completed'
                                            ? 'text-success'
                                            : run.status === 'failed'
                                            ? 'text-error'
                                            : 'text-muted-foreground'
                                        )}
                                      >
                                        {run.status}
                                      </span>
                                    </td>
                                    <td className="py-1.5 text-foreground text-right">
                                      {formatCentsToDollars(run.total_cost_cents)}
                                    </td>
                                    <td className="py-1.5 text-muted-foreground text-right">
                                      {run.total_input_tokens.toLocaleString()}
                                    </td>
                                    <td className="py-1.5 text-muted-foreground text-right">
                                      {run.total_output_tokens.toLocaleString()}
                                    </td>
                                    <td className="py-1.5 text-muted-foreground text-right">
                                      {new Date(run.created_at).toLocaleDateString()}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )}
                      </div>
                    </td>
                  </tr>
                )}
              </>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
