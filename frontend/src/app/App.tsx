import { useState, useEffect, useCallback } from 'react';
import { AuthProvider, useAuth } from '@/contexts/AuthContext';
import { ToastProvider } from '@/contexts/ToastContext';
import { LandingPage } from '@/pages/LandingPage';
import { LoginPage } from '@/pages/LoginPage';
import { ApplicationPage } from '@/pages/ApplicationPage';
import { ForgotPasswordPage } from '@/pages/ForgotPasswordPage';
import { ResetPasswordPage } from '@/pages/ResetPasswordPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { CompanyExpertPage } from '@/pages/CompanyExpertPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { AdminPage } from '@/pages/AdminPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { ProfilePage } from '@/pages/ProfilePage';
import { PersonalizationStudio } from '@/pages/studio';
import { Spinner } from '@/components/ui/spinner';

type ActiveTab = 'dashboard' | 'company-expert' | 'settings' | 'admin' | 'reports' | 'profile' | 'studio';

const STORAGE_KEY = 'melting_nav_state';

interface StudioContext {
  contact?: {
    first_name: string;
    last_name: string;
    email: string;
    title?: string;
  };
  company?: {
    name: string;
    domain?: string;
  };
}

interface NavState {
  activeTab: ActiveTab;
  selectedCompanyId: string | null;
  highlightContactId: string | null;
  // Which tab to show within company-expert page
  companyTab: 'discover' | 'pipeline' | 'research' | null;
  // Studio state
  studioContactId: string | null;
  studioCompanyId: string | null;
  studioJobId: string | null;
  studioContext: StudioContext | null;
}

function loadNavState(): NavState {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      const parsed = JSON.parse(stored);
      // Ensure all fields exist (for backwards compatibility)
      return {
        activeTab: parsed.activeTab || 'dashboard',
        selectedCompanyId: parsed.selectedCompanyId || null,
        highlightContactId: parsed.highlightContactId || null,
        companyTab: parsed.companyTab || null,
        studioContactId: null, // Don't persist studio state
        studioCompanyId: null,
        studioJobId: null,
        studioContext: null,
      };
    }
  } catch {
    // Ignore parse errors
  }
  return {
    activeTab: 'dashboard',
    selectedCompanyId: null,
    highlightContactId: null,
    companyTab: null,
    studioContactId: null,
    studioCompanyId: null,
    studioJobId: null,
    studioContext: null,
  };
}

function saveNavState(state: NavState) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

type AuthView = 'landing' | 'login' | 'application' | 'forgot-password' | 'reset-password';

function AppContent() {
  const { isAuthenticated, isAdmin, isLoading } = useAuth();
  const [navState, setNavState] = useState<NavState>(loadNavState);
  const [authView, setAuthView] = useState<AuthView>('landing');
  const [resetToken, setResetToken] = useState<string | null>(null);

  // Handle URL parameters (e.g., from OAuth redirects, password reset)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const tab = params.get('tab');
    const token = params.get('token');
    const path = window.location.pathname;

    // Handle password reset URL
    if (path === '/reset-password' && token) {
      setResetToken(token);
      setAuthView('reset-password');
      // Clean up URL parameters but keep path for context
      window.history.replaceState({}, '', '/reset-password');
      return;
    }

    // Handle forgot password URL
    if (path === '/forgot-password') {
      setAuthView('forgot-password');
      return;
    }

    // Handle login URL (from invite emails)
    if (path === '/login') {
      setAuthView('login');
      return;
    }

    if (tab === 'settings') {
      setNavState({
        activeTab: 'settings',
        selectedCompanyId: null,
        highlightContactId: null,
        companyTab: null,
        studioContactId: null,
        studioCompanyId: null,
        studioJobId: null,
        studioContext: null,
      });
      // Clean up URL parameters
      window.history.replaceState({}, '', window.location.pathname);
    }
  }, []);

  // Persist nav state to localStorage
  useEffect(() => {
    if (isAuthenticated) {
      saveNavState(navState);
    }
  }, [navState, isAuthenticated]);

  // Reset nav state on logout
  useEffect(() => {
    if (!isAuthenticated && !isLoading) {
      setNavState({
        activeTab: 'dashboard',
        selectedCompanyId: null,
        highlightContactId: null,
        companyTab: null,
        studioContactId: null,
        studioCompanyId: null,
        studioJobId: null,
        studioContext: null,
      });
    }
  }, [isAuthenticated, isLoading]);

  const openCompanyExpert = useCallback((
    companyId: string,
    highlightContactId?: string,
    companyTab?: 'discover' | 'pipeline' | 'research'
  ) => {
    setNavState({
      activeTab: 'company-expert',
      selectedCompanyId: companyId,
      highlightContactId: highlightContactId || null,
      companyTab: companyTab || null,
      studioContactId: null,
      studioCompanyId: null,
      studioJobId: null,
      studioContext: null,
    });
  }, []);

  const goToDashboard = useCallback(() => {
    setNavState({
      activeTab: 'dashboard',
      selectedCompanyId: null,
      highlightContactId: null,
      companyTab: null,
      studioContactId: null,
      studioCompanyId: null,
      studioJobId: null,
      studioContext: null,
    });
  }, []);

  const handleNavigate = useCallback((tab: 'dashboard' | 'settings' | 'admin' | 'reports' | 'profile') => {
    setNavState({
      activeTab: tab,
      selectedCompanyId: null,
      highlightContactId: null,
      companyTab: null,
      studioContactId: null,
      studioCompanyId: null,
      studioJobId: null,
      studioContext: null,
    });
  }, []);

  // Close studio and return to company page (Pipeline tab)
  const closeStudio = useCallback(() => {
    if (navState.studioCompanyId) {
      openCompanyExpert(navState.studioCompanyId, undefined, 'pipeline');
    } else {
      goToDashboard();
    }
  }, [navState.studioCompanyId, openCompanyExpert, goToDashboard]);

  // Close studio and go to settings (for Gmail reconnect)
  const closeStudioAndGoToSettings = useCallback(() => {
    handleNavigate('settings');
  }, [handleNavigate]);

  // Open studio for a contact
  const openStudio = useCallback((params: {
    contactId: string;
    companyId: string;
    jobId?: string;
    context?: StudioContext;
  }) => {
    setNavState({
      activeTab: 'studio',
      selectedCompanyId: params.companyId,
      highlightContactId: null,
      companyTab: 'pipeline', // Return to pipeline when closing
      studioContactId: params.contactId,
      studioCompanyId: params.companyId,
      studioJobId: params.jobId || null,
      studioContext: params.context || null,
    });
  }, []);

  // Helper to go back to login (and clean up URL)
  const goToLogin = useCallback(() => {
    setAuthView('login');
    setResetToken(null);
    window.history.replaceState({}, '', '/');
  }, []);

  // Show loading spinner while checking session
  if (isLoading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }

  // Show landing or login page if not authenticated
  if (!isAuthenticated) {
    if (authView === 'reset-password') {
      return <ResetPasswordPage token={resetToken || ''} onBackToLogin={goToLogin} />;
    }
    if (authView === 'forgot-password') {
      return <ForgotPasswordPage onBackToLogin={goToLogin} />;
    }
    if (authView === 'application') {
      return <ApplicationPage onBackToLanding={() => setAuthView('landing')} />;
    }
    if (authView === 'login') {
      return (
        <LoginPage
          onBackToLanding={() => setAuthView('landing')}
          onForgotPassword={() => setAuthView('forgot-password')}
        />
      );
    }
    return (
      <LandingPage
        onLoginClick={() => setAuthView('login')}
        onApplyClick={() => setAuthView('application')}
      />
    );
  }

  // Render based on active tab
  if (navState.activeTab === 'studio' && navState.studioContactId && navState.studioCompanyId) {
    return (
      <PersonalizationStudio
        contactId={navState.studioContactId}
        companyId={navState.studioCompanyId}
        jobId={navState.studioJobId || undefined}
        context={navState.studioContext || undefined}
        onClose={closeStudio}
        onSent={closeStudio}
        onReconnectGmail={closeStudioAndGoToSettings}
      />
    );
  }

  if (navState.activeTab === 'company-expert' && navState.selectedCompanyId) {
    return (
      <CompanyExpertPage
        companyId={navState.selectedCompanyId}
        highlightContactId={navState.highlightContactId}
        initialTab={navState.companyTab}
        onBack={goToDashboard}
        onOpenStudio={openStudio}
      />
    );
  }

  if (navState.activeTab === 'settings') {
    return <SettingsPage onNavigate={handleNavigate} activeTab="settings" isAdmin={isAdmin} />;
  }

  if (navState.activeTab === 'admin' && isAdmin) {
    return <AdminPage onNavigate={handleNavigate} activeTab="admin" />;
  }

  if (navState.activeTab === 'reports') {
    return <ReportsPage onNavigate={handleNavigate} activeTab="reports" isAdmin={isAdmin} />;
  }

  if (navState.activeTab === 'profile') {
    return <ProfilePage onNavigate={handleNavigate} activeTab="profile" isAdmin={isAdmin} />;
  }

  return (
    <DashboardPage
      onCompanyClick={openCompanyExpert}
      onNavigate={handleNavigate}
      activeTab="dashboard"
      isAdmin={isAdmin}
    />
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <AppContent />
      </ToastProvider>
    </AuthProvider>
  );
}
