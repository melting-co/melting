import { useState } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import {
  Book,
  Rocket,
  Wrench,
  Workflow,
  MessageSquare,
  HelpCircle,
  Menu,
  X,
  ChevronLeft,
  Puzzle,
  Zap,
  Sparkles,
} from 'lucide-react';
import { Button } from '@/components/ui';
import { cn } from '@/lib/utils';
import { useAuth } from '@/contexts/AuthContext';

interface NavItem {
  path: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { path: '/docs/ai-agent', label: 'Overview', icon: Book },
  { path: '/docs/ai-agent/getting-started', label: 'Get Started', icon: Rocket },
  { path: '/docs/ai-agent/skills', label: 'Skills', icon: Sparkles },
  { path: '/docs/ai-agent/extension', label: 'Chrome Extension', icon: Puzzle },
  { path: '/docs/ai-agent/auto-apply', label: 'Auto-Apply', icon: Zap },
  { path: '/docs/ai-agent/workflows', label: 'Prompts', icon: Workflow },
  { path: '/docs/ai-agent/tools', label: 'Tools', icon: Wrench },
  { path: '/docs/ai-agent/examples', label: 'Examples', icon: MessageSquare },
  { path: '/docs/ai-agent/faq', label: 'FAQ', icon: HelpCircle },
];

export function DocsLayout() {
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { isAuthenticated } = useAuth();

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="sticky top-0 z-40 border-b border-border bg-background/95 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            {/* Logo */}
            <Link to="/" className="flex items-center gap-2">
              <img src="/melting-logo.svg" alt="Melting" className="h-8 w-8" />
              <span className="text-xl font-semibold text-foreground -ml-0.5">elting</span>
            </Link>

            {/* Desktop nav breadcrumb */}
            <div className="hidden md:flex items-center gap-2 text-sm">
              <Link to="/" className="text-muted-foreground hover:text-foreground">
                Home
              </Link>
              <span className="text-muted-foreground">/</span>
              <span className="text-foreground font-medium">AI Agent Docs</span>
            </div>

            {/* Actions */}
            <div className="flex items-center gap-3">
              {/* Mobile menu button */}
              <button
                className="md:hidden p-2 text-muted-foreground hover:text-foreground"
                onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              >
                {mobileMenuOpen ? (
                  <X className="h-5 w-5" />
                ) : (
                  <Menu className="h-5 w-5" />
                )}
              </button>

              {isAuthenticated ? (
                <Button asChild size="sm">
                  <Link to="/dashboard">Dashboard</Link>
                </Button>
              ) : (
                <Button asChild size="sm">
                  <Link to="/login">Log In</Link>
                </Button>
              )}
            </div>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto">
        <div className="flex">
          {/* Desktop Sidebar */}
          <aside className="hidden md:block w-64 shrink-0">
            <nav className="sticky top-20 p-6 space-y-1">
              <div className="mb-4">
                <Link
                  to="/"
                  className="flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors"
                >
                  <ChevronLeft className="h-4 w-4" />
                  Back to Melting
                </Link>
              </div>

              <div className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-3">
                AI Agent
              </div>

              {NAV_ITEMS.map((item) => {
                const isActive = location.pathname === item.path;
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    className={cn(
                      'flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors',
                      isActive
                        ? 'bg-primary/10 text-primary font-medium'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                  >
                    <item.icon className="h-4 w-4" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </aside>

          {/* Mobile Sidebar */}
          {mobileMenuOpen && (
            <div className="fixed inset-0 z-30 md:hidden">
              {/* Backdrop */}
              <div
                className="absolute inset-0 bg-black/50"
                onClick={() => setMobileMenuOpen(false)}
              />

              {/* Sidebar */}
              <aside className="absolute left-0 top-16 bottom-0 w-64 bg-background border-r border-border overflow-y-auto">
                <nav className="p-4 space-y-1">
                  <div className="text-xs font-medium text-muted-foreground uppercase tracking-wide mb-3">
                    AI Agent
                  </div>

                  {NAV_ITEMS.map((item) => {
                    const isActive = location.pathname === item.path;
                    return (
                      <Link
                        key={item.path}
                        to={item.path}
                        onClick={() => setMobileMenuOpen(false)}
                        className={cn(
                          'flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors',
                          isActive
                            ? 'bg-primary/10 text-primary font-medium'
                            : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                        )}
                      >
                        <item.icon className="h-4 w-4" />
                        {item.label}
                      </Link>
                    );
                  })}
                </nav>
              </aside>
            </div>
          )}

          {/* Main Content */}
          <main className="flex-1 min-w-0 px-4 sm:px-6 lg:px-8 py-8">
            <Outlet />
          </main>
        </div>
      </div>

      {/* Footer */}
      <footer className="border-t border-border mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
            <p className="text-sm text-muted-foreground">
              &copy; {new Date().getFullYear()} Melting. All rights reserved.
            </p>
            <div className="flex items-center gap-6">
              <Link to="/" className="text-sm text-muted-foreground hover:text-foreground">
                Home
              </Link>
              {isAuthenticated ? (
                <Link to="/dashboard" className="text-sm text-muted-foreground hover:text-foreground">
                  Dashboard
                </Link>
              ) : (
                <Link to="/login" className="text-sm text-muted-foreground hover:text-foreground">
                  Log In
                </Link>
              )}
              <Link to="/privacy" className="text-sm text-muted-foreground hover:text-foreground">
                Privacy
              </Link>
              <Link to="/terms" className="text-sm text-muted-foreground hover:text-foreground">
                Terms
              </Link>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
