import { useState, useEffect, useCallback } from 'react';
import { AuthProvider, useAuth } from '@/contexts/AuthContext';
import { ToastProvider } from '@/contexts/ToastContext';
import { LandingPage } from '@/pages/LandingPage';
import { LoginPage } from '@/pages/LoginPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { CompanyExpertPage } from '@/pages/CompanyExpertPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { AdminPage } from '@/pages/AdminPage';
import { ReportsPage } from '@/pages/ReportsPage';
import { Spinner } from '@/components/ui/spinner';

type ActiveTab = 'dashboard' | 'company-expert' | 'settings' | 'admin' | 'reports';

const STORAGE_KEY = 'melting_nav_state';

interface NavState {
  activeTab: ActiveTab;
  selectedCompanyId: string | null;
  highlightContactId: string | null;
}

function loadNavState(): NavState {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      return JSON.parse(stored);
    }
  } catch {
    // Ignore parse errors
  }
  return { activeTab: 'dashboard', selectedCompanyId: null, highlightContactId: null };
}

function saveNavState(state: NavState) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

function AppContent() {
  const { isAuthenticated, isAdmin, isLoading } = useAuth();
  const [navState, setNavState] = useState<NavState>(loadNavState);
  const [showLogin, setShowLogin] = useState(false);

  // Handle URL parameters (e.g., from OAuth redirects)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const tab = params.get('tab');

    if (tab === 'settings') {
      setNavState({ activeTab: 'settings', selectedCompanyId: null, highlightContactId: null });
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

  // Reset nav state and login view on logout
  useEffect(() => {
    if (!isAuthenticated && !isLoading) {
      setNavState({ activeTab: 'dashboard', selectedCompanyId: null, highlightContactId: null });
      setShowLogin(false);
    }
  }, [isAuthenticated, isLoading]);

  const openCompanyExpert = useCallback((companyId: string, highlightContactId?: string) => {
    setNavState({
      activeTab: 'company-expert',
      selectedCompanyId: companyId,
      highlightContactId: highlightContactId || null
    });
  }, []);

  const goToDashboard = useCallback(() => {
    setNavState({ activeTab: 'dashboard', selectedCompanyId: null, highlightContactId: null });
  }, []);

  const handleNavigate = useCallback((tab: 'dashboard' | 'settings' | 'admin' | 'reports') => {
    setNavState({ activeTab: tab, selectedCompanyId: null, highlightContactId: null });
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
    if (showLogin) {
      return <LoginPage onBackToLanding={() => setShowLogin(false)} />;
    }
    return <LandingPage onLoginClick={() => setShowLogin(true)} />;
  }

  // Render based on active tab
  if (navState.activeTab === 'company-expert' && navState.selectedCompanyId) {
    return (
      <CompanyExpertPage
        companyId={navState.selectedCompanyId}
        highlightContactId={navState.highlightContactId}
        onBack={goToDashboard}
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
