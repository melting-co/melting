import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Command, ChevronDown, Menu, Search, X, HelpCircle, ExternalLink, Sparkles } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useState, useMemo, useEffect } from 'react';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import { useAuth } from '@/contexts/AuthContext';
import { fetchChangelog, hasUnreadChangelog } from '@/lib/content';

const baseNavItems = [
  { label: 'Companies', path: '/' },
  { label: 'Pipeline', path: '/pipeline' },
];

const LAST_VIEWED_KEY = 'melting_changelog_last_viewed';

export function Header() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout, isAdmin } = useAuth();
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [showMobileMenu, setShowMobileMenu] = useState(false);
  const { open: openCommandPalette } = useCommandPalette();
  const [hasUnread, setHasUnread] = useState(false);

  // Check for unread changelog entries
  useEffect(() => {
    async function checkUnread() {
      try {
        const changelog = await fetchChangelog();
        const lastViewed = localStorage.getItem(LAST_VIEWED_KEY);
        setHasUnread(hasUnreadChangelog(changelog, lastViewed));
      } catch {
        // Silently fail - badge just won't show
      }
    }
    checkUnread();
  }, []);

  // Build nav items - include Admin link for admin users
  const navItems = useMemo(() => {
    if (isAdmin) {
      return [...baseNavItems, { label: 'Admin', path: '/admin' }];
    }
    return baseNavItems;
  }, [isAdmin]);

  // Derive display name from email (before the @)
  const displayName = user?.email.split('@')[0] || 'User';
  const displayInitial = displayName[0]?.toUpperCase() || 'U';

  const handleLogout = async () => {
    setShowUserMenu(false);
    await logout();
    navigate('/login');
  };

  return (
    <header className="h-14 border-b border-border bg-background flex items-center justify-between px-4">
      {/* Left: Logo + Nav */}
      <div className="flex items-center gap-4 md:gap-8">
        {/* Mobile menu button */}
        <button
          className="p-2 -ml-2 rounded-md text-secondary hover:text-primary hover:bg-elevated transition-colors md:hidden"
          onClick={() => setShowMobileMenu(!showMobileMenu)}
          title={showMobileMenu ? "Close menu" : "Open menu"}
          aria-label={showMobileMenu ? "Close menu" : "Open menu"}
        >
          {showMobileMenu ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>

        {/* Logo */}
        <Link to="/" className="flex items-center">
          <img src="/melting-logo.svg" alt="Melting" className="h-8 w-8" />
          <span className="text-primary font-semibold text-lg hidden sm:inline -ml-0.5">elting</span>
        </Link>

        {/* Desktop Navigation */}
        <nav className="hidden md:flex items-center gap-1">
          {navItems.map((item) => {
            const isActive = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path}
                className={cn(
                  'px-3 py-1.5 rounded-md text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-elevated text-primary'
                    : 'text-secondary hover:text-primary hover:bg-elevated/50'
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Right: Search + Notifications + User */}
      <div className="flex items-center gap-2 md:gap-3">
        {/* Mobile Search Button */}
        <button
          className="p-2 rounded-md text-secondary hover:text-primary hover:bg-elevated transition-colors md:hidden"
          onClick={() => openCommandPalette()}
          title="Search"
          aria-label="Search"
        >
          <Search className="h-5 w-5" />
        </button>

        {/* Desktop Command Palette Trigger */}
        <button
          className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-md border border-border bg-surface text-secondary text-sm hover:bg-elevated transition-colors"
          onClick={() => openCommandPalette()}
        >
          <span>Search...</span>
          <kbd className="flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-elevated text-xs">
            <Command className="h-3 w-3" />
            <span>K</span>
          </kbd>
        </button>

        {/* What's New Badge */}
        <Link
          to="/changelog"
          className="relative flex items-center gap-1.5 px-2 py-1.5 rounded-md text-sm text-secondary hover:text-primary hover:bg-elevated transition-colors"
          title="What's New"
        >
          <Sparkles className="h-4 w-4" />
          <span className="hidden md:inline">What's New</span>
          {hasUnread && (
            <span className="absolute -top-0.5 -right-0.5 md:static md:ml-1 flex h-2 w-2 md:h-1.5 md:w-1.5">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-accent opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 md:h-1.5 md:w-1.5 bg-accent" />
            </span>
          )}
        </Link>

        {/* User Menu */}
        <div className="relative">
          <button
            className="flex items-center gap-2 px-2 py-1.5 rounded-md text-sm text-primary hover:bg-elevated transition-colors"
            onClick={() => setShowUserMenu(!showUserMenu)}
          >
            {/* Avatar circle on mobile, name on desktop */}
            <span className="hidden md:inline">{displayName}</span>
            <span className="md:hidden flex items-center justify-center h-7 w-7 rounded-full bg-accent text-white text-xs font-medium">
              {displayInitial}
            </span>
            <ChevronDown className="hidden md:block h-4 w-4 text-secondary" />
          </button>

          {/* User Menu Dropdown */}
          <>
            {/* Backdrop */}
            <div
              className={cn(
                "fixed inset-0 z-40 transition-opacity duration-200",
                showUserMenu ? "opacity-100" : "opacity-0 pointer-events-none"
              )}
              onClick={() => setShowUserMenu(false)}
            />
            {/* Dropdown */}
            <div
              className={cn(
                "absolute right-0 top-full mt-1 w-48 rounded-md border border-border bg-surface shadow-lg z-50",
                "transition-all duration-200 origin-top-right",
                showUserMenu
                  ? "opacity-100 scale-100 translate-y-0"
                  : "opacity-0 scale-95 -translate-y-2 pointer-events-none"
              )}
            >
                <div className="p-3 border-b border-border">
                  <p className="text-sm font-medium text-primary">
                    {displayName}
                  </p>
                  <p className="text-xs text-secondary">{user?.email}</p>
                </div>
                <div className="p-1">
                  <Link
                    to="/settings"
                    className="block px-3 py-2 text-sm text-secondary hover:text-primary hover:bg-elevated rounded-md transition-colors"
                    onClick={() => setShowUserMenu(false)}
                  >
                    Settings
                  </Link>
                  <Link
                    to="/help"
                    className="flex items-center gap-2 px-3 py-2 text-sm text-secondary hover:text-primary hover:bg-elevated rounded-md transition-colors"
                    onClick={() => setShowUserMenu(false)}
                  >
                    <HelpCircle className="h-4 w-4" />
                    Help & Setup
                  </Link>
                  <a
                    href="/docs/mcp"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-2 px-3 py-2 text-sm text-secondary hover:text-primary hover:bg-elevated rounded-md transition-colors"
                    onClick={() => setShowUserMenu(false)}
                  >
                    <ExternalLink className="h-4 w-4" />
                    MCP Documentation
                  </a>
                  <div className="my-1 border-t border-border" />
                  <button
                    className="w-full text-left px-3 py-2 text-sm text-secondary hover:text-primary hover:bg-elevated rounded-md transition-colors"
                    onClick={handleLogout}
                  >
                    Sign out
                  </button>
                </div>
              </div>
            </>
        </div>
      </div>

      {/* Mobile Navigation Menu */}
      {showMobileMenu && (
        <>
          {/* Backdrop */}
          <div
            className="fixed inset-0 z-40 bg-background/80 md:hidden"
            onClick={() => setShowMobileMenu(false)}
          />
          {/* Menu */}
          <div className="fixed top-14 left-0 right-0 z-50 bg-surface border-b border-border p-4 md:hidden">
            <nav className="flex flex-col gap-1">
              {navItems.map((item) => {
                const isActive = location.pathname === item.path;
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    className={cn(
                      'px-4 py-3 rounded-md text-sm font-medium transition-colors',
                      isActive
                        ? 'bg-elevated text-primary'
                        : 'text-secondary hover:text-primary hover:bg-elevated/50'
                    )}
                    onClick={() => setShowMobileMenu(false)}
                  >
                    {item.label}
                  </Link>
                );
              })}
              <div className="my-2 border-t border-border" />
              <Link
                to="/changelog"
                className="flex items-center gap-2 px-4 py-3 rounded-md text-sm font-medium text-secondary hover:text-primary hover:bg-elevated/50 transition-colors"
                onClick={() => setShowMobileMenu(false)}
              >
                <Sparkles className="h-4 w-4" />
                What's New
                {hasUnread && (
                  <span className="ml-auto flex h-2 w-2">
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-accent" />
                  </span>
                )}
              </Link>
              <Link
                to="/help"
                className="flex items-center gap-2 px-4 py-3 rounded-md text-sm font-medium text-secondary hover:text-primary hover:bg-elevated/50 transition-colors"
                onClick={() => setShowMobileMenu(false)}
              >
                <HelpCircle className="h-4 w-4" />
                Help & Setup
              </Link>
              <a
                href="/docs/mcp"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-2 px-4 py-3 rounded-md text-sm font-medium text-secondary hover:text-primary hover:bg-elevated/50 transition-colors"
                onClick={() => setShowMobileMenu(false)}
              >
                <ExternalLink className="h-4 w-4" />
                MCP Docs
              </a>
            </nav>
          </div>
        </>
      )}
    </header>
  );
}
