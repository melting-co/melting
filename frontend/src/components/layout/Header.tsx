import { LogOut, Settings, Shield, FileText, User, Sparkles } from 'lucide-react';
import { useAuth } from '@/contexts/AuthContext';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

type NavigationTab = 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile' | 'my-hunt';

interface HeaderProps {
  onNavigate?: (tab: NavigationTab) => void;
  activeTab?: NavigationTab;
  isAdmin?: boolean;
}

export function Header({ onNavigate, activeTab = 'dashboard', isAdmin = false }: HeaderProps) {
  const { user, logout } = useAuth();

  return (
    <header className="border-b border-border bg-surface px-6 py-4">
      <div className="flex items-center justify-between max-w-7xl mx-auto">
        <div className="flex items-center gap-8">
          <h1 className="text-xl font-semibold text-primary">melting</h1>
          {onNavigate && (
            <nav className="flex items-center gap-1">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onNavigate('dashboard')}
                className={cn(
                  'text-secondary hover:text-primary',
                  activeTab === 'dashboard' && 'bg-elevated text-primary'
                )}
              >
                Dashboard
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onNavigate('my-hunt')}
                className={cn(
                  'text-secondary hover:text-primary',
                  activeTab === 'my-hunt' && 'bg-elevated text-primary'
                )}
              >
                <Sparkles className="h-4 w-4 mr-1" />
                My Hunt
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onNavigate('profile')}
                className={cn(
                  'text-secondary hover:text-primary',
                  activeTab === 'profile' && 'bg-elevated text-primary'
                )}
              >
                <User className="h-4 w-4 mr-1" />
                Profile
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onNavigate('reports')}
                className={cn(
                  'text-secondary hover:text-primary',
                  activeTab === 'reports' && 'bg-elevated text-primary'
                )}
              >
                <FileText className="h-4 w-4 mr-1" />
                Reports
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onNavigate('settings')}
                className={cn(
                  'text-secondary hover:text-primary',
                  activeTab === 'settings' && 'bg-elevated text-primary'
                )}
              >
                <Settings className="h-4 w-4 mr-1" />
                Settings
              </Button>
              {isAdmin && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onNavigate('admin')}
                  className={cn(
                    'text-secondary hover:text-primary',
                    activeTab === 'admin' && 'bg-elevated text-primary'
                  )}
                >
                  <Shield className="h-4 w-4 mr-1" />
                  Admin
                </Button>
              )}
            </nav>
          )}
        </div>
        <div className="flex items-center gap-4">
          <span className="text-sm text-secondary">{user?.username}</span>
          <Button variant="ghost" size="sm" onClick={logout} className="gap-2">
            <LogOut className="h-4 w-4" />
            Logout
          </Button>
        </div>
      </div>
    </header>
  );
}
