import { Routes, Route, Outlet } from 'react-router-dom';
import { AppLayout } from '@/components/layout';
import { useAuth } from '@/contexts/AuthContext';
import {
  LandingPage,
  ApplyPage,
  DashboardPage,
  PipelinePage,
  CompanyPage,
  JobPage,
  ContactPage,
  SettingsPage,
  LoginPage,
  OnboardingPage,
  AdminPage,
  ForgotPasswordPage,
  ResetPasswordPage,
} from '@/pages';
import { Loader2 } from 'lucide-react';

/**
 * Smart layout that shows AppLayout for authenticated users,
 * or renders children directly for guests.
 */
function SmartLayout() {
  const { isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted" />
      </div>
    );
  }

  // Authenticated: wrap with AppLayout
  if (isAuthenticated) {
    return <AppLayout />;
  }

  // Guest: render children directly (landing page)
  return <Outlet />;
}

/**
 * Home page that shows landing for guests, dashboard for authenticated users.
 */
function HomePage() {
  const { isAuthenticated } = useAuth();
  return isAuthenticated ? <DashboardPage /> : <LandingPage />;
}

export function App() {
  return (
    <Routes>
      {/* Public pages - no layout */}
      <Route path="/apply" element={<ApplyPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/onboarding" element={<OnboardingPage />} />

      {/* Smart layout - AppLayout for auth users, direct render for guests */}
      <Route element={<SmartLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/pipeline" element={<PipelinePage />} />
        <Route path="/companies/:companyId" element={<CompanyPage />} />
        <Route path="/jobs/:jobId" element={<JobPage />} />
        <Route path="/contacts/:contactId" element={<ContactPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/admin" element={<AdminPage />} />
      </Route>
    </Routes>
  );
}
