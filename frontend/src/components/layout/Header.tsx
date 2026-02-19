import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Plus, User, LogOut, HelpCircle, BookOpen, Menu, X, Settings, ChevronDown } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useState, useMemo } from 'react';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import { useAuth } from '@/contexts/AuthContext';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

const baseNavItems = [
  { label: 'Checklist', path: '/checklist' },
  { label: 'Dashboard', path: '/dashboard' },
  { label: 'My Companies', path: '/companies' },
  { label: 'Applications', path: '/applications' },
  { label: 'Hiring & Funding News', path: '/signals' },
];

const accountNavItems = [
  { label: 'Profile', path: '/profile', icon: User },
  { label: 'Settings', path: '/settings', icon: Settings },
];

export function Header() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout, isAdmin } = useAuth();
  const [showMobileMenu, setShowMobileMenu] = useState(false);
  const { open: openCommandPalette } = useCommandPalette();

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
    await logout();
    navigate('/login');
  };

  // Check if a path is active
  // /companies needs exact match to avoid highlighting when on /companies/:companyId
  const isPathActive = (path: string) => {
    if (path === '/companies') {
      return location.pathname === '/companies';
    }
    if (path === '/') {
      return location.pathname === '/';
    }
    return location.pathname.startsWith(path);
  };

  return (
    <header className="sticky top-0 z-50 border-b border-border bg-background px-6 py-3 flex items-center justify-between">
      {/* Left: Logo + Nav */}
      <div className="flex items-center gap-6">
        {/* Mobile menu button */}
        <button
          className="p-2 -ml-2 rounded-md text-muted-foreground hover:text-foreground hover:bg-secondary transition-colors md:hidden"
          onClick={() => setShowMobileMenu(!showMobileMenu)}
          title={showMobileMenu ? "Close menu" : "Open menu"}
          aria-label={showMobileMenu ? "Close menu" : "Open menu"}
        >
          {showMobileMenu ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>

        {/* Logo */}
        <Link to="/" className="flex items-center gap-1 text-lg font-bold">
          <span className="text-primary">M</span>
          <span className="text-foreground">elting</span>
        </Link>

        {/* Desktop Navigation */}
        <nav className="hidden md:flex items-center gap-1">
          {navItems.map((item) => {
            const isActive = isPathActive(item.path);
            return (
              <Link
                key={`${item.path}-${item.label}`}
                to={item.path}
                className={cn(
                  'px-3 py-1.5 rounded-md text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-secondary text-foreground'
                    : 'text-muted-foreground hover:text-foreground'
                )}
              >
                {item.label}
              </Link>
            );
          })}

          {/* Account & Settings Dropdown */}
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                className={cn(
                  'px-3 py-1.5 rounded-md text-sm font-medium transition-colors inline-flex items-center gap-1 cursor-pointer',
                  (isPathActive('/profile') || isPathActive('/settings'))
                    ? 'bg-secondary text-foreground'
                    : 'text-muted-foreground hover:text-foreground'
                )}
              >
                Account & Settings
                <ChevronDown className="h-3.5 w-3.5" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" className="w-40">
              {accountNavItems.map((item) => (
                <DropdownMenuItem key={item.path} asChild>
                  <Link to={item.path} className="flex items-center gap-2 cursor-pointer">
                    <item.icon className="w-4 h-4" />
                    {item.label}
                  </Link>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        </nav>
      </div>

      {/* Right: Search + User */}
      <div className="flex items-center gap-4">
        {/* Find New Companies Button */}
        <button
          onClick={() => openCommandPalette()}
          className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-md bg-primary/10 border border-primary/20 text-primary text-sm font-medium hover:bg-primary/15 transition-colors cursor-pointer"
        >
          <Plus className="w-3.5 h-3.5" />
          Find New Companies
          <kbd className="ml-2 text-[10px] bg-primary/10 px-1.5 py-0.5 rounded text-primary">⌘K</kbd>
        </button>

        {/* Mobile Search Button */}
        <button
          className="p-2 rounded-md text-muted-foreground hover:text-foreground hover:bg-secondary transition-colors md:hidden"
          onClick={() => openCommandPalette()}
          title="Find companies"
          aria-label="Find companies"
        >
          <Plus className="h-5 w-5" />
        </button>

        {/* User Dropdown Menu */}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button className="w-8 h-8 rounded-full bg-primary/20 text-primary flex items-center justify-center text-sm font-medium hover:bg-primary/30 transition-colors cursor-pointer">
              {displayInitial}
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-48">
            <div className="px-2 py-1.5 text-sm">
              <p className="font-medium text-foreground">{displayName}</p>
              <p className="text-xs text-muted-foreground">{user?.email}</p>
            </div>
            <DropdownMenuSeparator />
            <DropdownMenuItem asChild>
              <Link to="/profile" className="flex items-center gap-2 cursor-pointer">
                <User className="w-4 h-4" />
                Profile
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <Link to="/help" className="flex items-center gap-2 cursor-pointer">
                <HelpCircle className="w-4 h-4" />
                Help & Setup
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <a
                href="/docs/mcp"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-2 cursor-pointer"
              >
                <BookOpen className="w-4 h-4" />
                MCP Documentation
              </a>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              onClick={handleLogout}
              className="flex items-center gap-2 text-destructive focus:text-destructive cursor-pointer"
            >
              <LogOut className="w-4 h-4" />
              Sign Out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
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
          <div className="fixed top-14 left-0 right-0 z-50 bg-card border-b border-border p-4 md:hidden">
            <nav className="flex flex-col gap-1">
              {navItems.map((item) => {
                const isActive = isPathActive(item.path);
                return (
                  <Link
                    key={`mobile-${item.path}-${item.label}`}
                    to={item.path}
                    className={cn(
                      'px-4 py-3 rounded-md text-sm font-medium transition-colors',
                      isActive
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                    onClick={() => setShowMobileMenu(false)}
                  >
                    {item.label}
                  </Link>
                );
              })}
              <div className="border-t border-border my-2" />
              {accountNavItems.map((item) => {
                const isActive = isPathActive(item.path);
                return (
                  <Link
                    key={`mobile-${item.path}-${item.label}`}
                    to={item.path}
                    className={cn(
                      'px-4 py-3 rounded-md text-sm font-medium transition-colors flex items-center gap-2',
                      isActive
                        ? 'bg-secondary text-foreground'
                        : 'text-muted-foreground hover:text-foreground hover:bg-secondary/50'
                    )}
                    onClick={() => setShowMobileMenu(false)}
                  >
                    <item.icon className="w-4 h-4" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>
        </>
      )}
    </header>
  );
}
