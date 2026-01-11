import { Link, useLocation } from 'react-router-dom';
import { Command, ChevronDown, Bell, Menu, Search, X } from 'lucide-react';
import { cn } from '@/lib/utils';
import { mockUser } from '@/mocks';
import { useState } from 'react';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import { NotificationsDropdown, mockNotifications } from '@/components/notifications';

const navItems = [
  { label: 'Companies', path: '/' },
  { label: 'Pipeline', path: '/pipeline' },
];

export function Header() {
  const location = useLocation();
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [showMobileMenu, setShowMobileMenu] = useState(false);
  const { open: openCommandPalette } = useCommandPalette();

  // Count unread notifications
  const notificationCount = mockNotifications.filter((n) => !n.read).length;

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
        <Link to="/" className="text-primary font-semibold text-lg">
          melting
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
          onClick={openCommandPalette}
          title="Search"
          aria-label="Search"
        >
          <Search className="h-5 w-5" />
        </button>

        {/* Desktop Command Palette Trigger */}
        <button
          className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-md border border-border bg-surface text-secondary text-sm hover:bg-elevated transition-colors"
          onClick={openCommandPalette}
        >
          <span>Search...</span>
          <kbd className="flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-elevated text-xs">
            <Command className="h-3 w-3" />
            <span>K</span>
          </kbd>
        </button>

        {/* Notifications */}
        <div className="relative">
          <button
            className="relative p-2 rounded-md text-secondary hover:text-primary hover:bg-elevated transition-colors"
            onClick={() => setShowNotifications(!showNotifications)}
            title="Notifications"
            aria-label={`Notifications${notificationCount > 0 ? ` (${notificationCount} unread)` : ''}`}
          >
            <Bell className="h-5 w-5" />
            {notificationCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 flex items-center justify-center h-4 w-4 rounded-full bg-accent text-white text-xs font-medium">
                {notificationCount}
              </span>
            )}
          </button>
          <NotificationsDropdown
            isOpen={showNotifications}
            onClose={() => setShowNotifications(false)}
          />
        </div>

        {/* User Menu */}
        <div className="relative">
          <button
            className="flex items-center gap-2 px-2 py-1.5 rounded-md text-sm text-primary hover:bg-elevated transition-colors"
            onClick={() => setShowUserMenu(!showUserMenu)}
          >
            {/* Avatar circle on mobile, name on desktop */}
            <span className="hidden md:inline">{mockUser.first_name}</span>
            <span className="md:hidden flex items-center justify-center h-7 w-7 rounded-full bg-accent text-white text-xs font-medium">
              {mockUser.first_name[0]}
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
                    {mockUser.first_name} {mockUser.last_name}
                  </p>
                  <p className="text-xs text-secondary">{mockUser.email}</p>
                </div>
                <div className="p-1">
                  <Link
                    to="/settings"
                    className="block px-3 py-2 text-sm text-secondary hover:text-primary hover:bg-elevated rounded-md transition-colors"
                    onClick={() => setShowUserMenu(false)}
                  >
                    Settings
                  </Link>
                  <button
                    className="w-full text-left px-3 py-2 text-sm text-secondary hover:text-primary hover:bg-elevated rounded-md transition-colors"
                    onClick={() => {
                      setShowUserMenu(false);
                      // TODO: Sign out
                      console.log('Sign out');
                    }}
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
            </nav>
          </div>
        </>
      )}
    </header>
  );
}
