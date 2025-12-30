import { useEffect, useState } from 'react';
import { Play } from 'lucide-react';
import { Header } from '@/components/layout/Header';
import { useAdminUsers } from '@/hooks/useAdminUsers';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';
import { Button } from '@/components/ui/button';
import { Spinner } from '@/components/ui/spinner';
import { useToast } from '@/contexts/ToastContext';
import { AdminUsageSection } from '@/components/admin/AdminUsageSection';
import { ApplicationsSection } from '@/components/admin/ApplicationsSection';
import { ScrapingProblemsSection } from '@/components/admin/ScrapingProblemsSection';
import { NewsFailuresSection } from '@/components/admin/NewsFailuresSection';
import { API_ENDPOINTS } from '@/lib/constants';
import type { AdminUser } from '@/types/admin';

interface AdminPageProps {
  onNavigate: (tab: 'dashboard' | 'settings' | 'admin' | 'reports') => void;
  activeTab: 'dashboard' | 'settings' | 'admin' | 'reports';
}

export function AdminPage({ onNavigate, activeTab }: AdminPageProps) {
  const { users, loading, error, fetchUsers, updateUser, deleteUser, resetPassword } =
    useAdminUsers();
  const authenticatedFetch = useAuthenticatedFetch();
  const { toast } = useToast();
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [pipelineRunning, setPipelineRunning] = useState(false);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const handleRunDailyIntelligence = async () => {
    setPipelineRunning(true);
    try {
      const response = await authenticatedFetch(API_ENDPOINTS.COMPANIES.DISCOVERY_RUN, {
        method: 'POST',
      });
      const data = await response.json();
      if (data.status === 'success') {
        toast({ title: 'Running daily intelligence task', variant: 'success' });
      } else {
        toast({ title: data.message || 'Pipeline failed', variant: 'error' });
      }
    } catch (err) {
      toast({ title: 'Failed to run pipeline', variant: 'error' });
    } finally {
      setPipelineRunning(false);
    }
  };

  const handleToggleActive = async (user: AdminUser) => {
    setActionLoading(user.id);
    try {
      await updateUser(user.id, { is_active: !user.is_active });
      toast({
        title: user.is_active ? 'User deactivated' : 'User activated',
        variant: 'success',
      });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : 'Failed to update user',
        variant: 'error',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleToggleAdmin = async (user: AdminUser) => {
    setActionLoading(user.id);
    try {
      await updateUser(user.id, { is_admin: !user.is_admin });
      toast({
        title: user.is_admin ? 'Admin access removed' : 'Admin access granted',
        variant: 'success',
      });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : 'Failed to update user',
        variant: 'error',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleResetPassword = async (user: AdminUser) => {
    if (!confirm(`Reset password for ${user.username}?`)) return;

    setActionLoading(user.id);
    try {
      const tempPassword = await resetPassword(user.id);
      toast({
        title: 'Password reset',
        description: `Temporary password: ${tempPassword}`,
        variant: 'success',
      });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : 'Failed to reset password',
        variant: 'error',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleDeleteUser = async (user: AdminUser) => {
    if (!confirm(`Delete user ${user.username}? This cannot be undone.`)) return;

    setActionLoading(user.id);
    try {
      await deleteUser(user.id);
      toast({ title: 'User deleted', variant: 'success' });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : 'Failed to delete user',
        variant: 'error',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return 'Never';
    return new Date(dateStr).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  };

  return (
    <div className="min-h-screen bg-background">
      <Header onNavigate={onNavigate} activeTab={activeTab} isAdmin={true} />

      <main className="container mx-auto px-4 py-8 max-w-6xl">
        <div className="mb-8 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-foreground">Admin Dashboard</h1>
            <p className="text-muted-foreground">Manage users and system settings</p>
          </div>
          <Button
            onClick={handleRunDailyIntelligence}
            disabled={pipelineRunning}
            className="gap-2"
          >
            {pipelineRunning ? (
              <>
                <Spinner size="sm" />
                Running Pipeline...
              </>
            ) : (
              <>
                <Play className="h-4 w-4" />
                Run Daily Intelligence
              </>
            )}
          </Button>
        </div>

        <div className="mb-8">
          <ApplicationsSection />
        </div>

        <div className="mb-8">
          <AdminUsageSection />
        </div>

        <div className="mb-8">
          <ScrapingProblemsSection />
        </div>

        <div className="mb-8">
          <NewsFailuresSection />
        </div>

        {loading && (
          <div className="flex justify-center py-12">
            <Spinner size="lg" />
          </div>
        )}

        {error && (
          <div className="bg-destructive/10 text-destructive px-4 py-3 rounded-lg mb-6">
            {error}
          </div>
        )}

        {!loading && users.length > 0 && (
          <div className="bg-card rounded-lg border border-border overflow-hidden">
            <div className="px-6 py-4 border-b border-border">
              <h2 className="text-lg font-semibold">Users ({users.length})</h2>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className="bg-muted/50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                      User
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                      Status
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                      Created
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                      Last Login
                    </th>
                    <th className="px-6 py-3 text-right text-xs font-medium text-muted-foreground uppercase tracking-wider">
                      Actions
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {users.map((user) => (
                    <tr key={user.id} className="hover:bg-muted/30">
                      <td className="px-6 py-4">
                        <div>
                          <div className="font-medium text-foreground">
                            {user.username}
                            {user.is_admin && (
                              <span className="ml-2 text-xs bg-primary/10 text-primary px-2 py-0.5 rounded">
                                Admin
                              </span>
                            )}
                          </div>
                          <div className="text-sm text-muted-foreground">{user.email}</div>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <span
                          className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                            user.is_active
                              ? 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400'
                              : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400'
                          }`}
                        >
                          {user.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-sm text-muted-foreground">
                        {formatDate(user.created_at)}
                      </td>
                      <td className="px-6 py-4 text-sm text-muted-foreground">
                        {formatDate(user.last_login)}
                      </td>
                      <td className="px-6 py-4 text-right">
                        <div className="flex justify-end gap-2">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleToggleActive(user)}
                            disabled={actionLoading === user.id}
                          >
                            {user.is_active ? 'Deactivate' : 'Activate'}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleToggleAdmin(user)}
                            disabled={actionLoading === user.id}
                          >
                            {user.is_admin ? 'Remove Admin' : 'Make Admin'}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleResetPassword(user)}
                            disabled={actionLoading === user.id}
                          >
                            Reset PW
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            className="text-destructive hover:text-destructive"
                            onClick={() => handleDeleteUser(user)}
                            disabled={actionLoading === user.id}
                          >
                            Delete
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {!loading && users.length === 0 && !error && (
          <div className="text-center py-12 text-muted-foreground">
            No users found
          </div>
        )}
      </main>
    </div>
  );
}
