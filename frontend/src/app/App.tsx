import { useState, useEffect, useCallback } from 'react';
import { AuthProvider, useAuth } from '@/contexts/AuthContext';
import { ToastProvider } from '@/contexts/ToastContext';
import { LoginPage } from '@/pages/LoginPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { CompanyExpertPage } from '@/pages/CompanyExpertPage';
import { Spinner } from '@/components/ui/spinner';

type ActiveTab = 'dashboard' | 'company-expert';

const STORAGE_KEY = 'melting_nav_state';

interface NavState {
  activeTab: ActiveTab;
  selectedCompanyId: string | null;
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
  return { activeTab: 'dashboard', selectedCompanyId: null };
}

function saveNavState(state: NavState) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

function AppContent() {
  const { isAuthenticated, isLoading } = useAuth();
  const [navState, setNavState] = useState<NavState>(loadNavState);

  // Persist nav state to localStorage
  useEffect(() => {
    if (isAuthenticated) {
      saveNavState(navState);
    }
  }, [navState, isAuthenticated]);

  // Reset nav state on logout
  useEffect(() => {
    if (!isAuthenticated && !isLoading) {
      setNavState({ activeTab: 'dashboard', selectedCompanyId: null });
    }
  }, [isAuthenticated, isLoading]);

  const openCompanyExpert = useCallback((companyId: string) => {
    setNavState({ activeTab: 'company-expert', selectedCompanyId: companyId });
  }, []);

  const goToDashboard = useCallback(() => {
    setNavState({ activeTab: 'dashboard', selectedCompanyId: null });
  }, []);

  // Show loading spinner while checking session
  if (isLoading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <Spinner size="lg" />
      </div>
    );
  }

  // Show login page if not authenticated
  if (!isAuthenticated) {
    return <LoginPage />;
  }

  // Render based on active tab
  if (navState.activeTab === 'company-expert' && navState.selectedCompanyId) {
    return (
      <CompanyExpertPage
        companyId={navState.selectedCompanyId}
        onBack={goToDashboard}
      />
    );
  }

  return <DashboardPage onCompanyClick={openCompanyExpert} />;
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
