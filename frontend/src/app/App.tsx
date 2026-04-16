import { Routes, Route, Outlet, Navigate, useLocation } from 'react-router-dom';
import { AppLayout } from '@/components/layout';
import { useAuth } from '@/contexts/AuthContext';
import { useProfileStatus } from '@/contexts/ProfileStatusContext';
import { ProfileWizard } from '@/components/onboarding/ProfileWizard';
import {
  LandingPage,
  ApplyPage,
  DashboardPage,
  ChecklistPage,
  PipelinePage,
  CompanyPage,
  ProfilePage,
  SettingsPage,
  LoginPage,
  ConnectMCPPage,
  AdminPage,
  ForgotPasswordPage,
  ResetPasswordPage,
  SetPasswordPage,
  OAuthConsentPage,
  SignalsPage,
  StudioPage,
  BlogPage,
  BlogPostPage,
  ChangelogPage,
  AboutPage,
  PrivacyPolicyPage,
  TermsOfServicePage,
} from '@/pages';
import {
  DocsLayout,
  MCPOverviewPage,
  MCPGettingStartedPage,
  MCPToolsPage,
  MCPPromptsPage,
  MCPExamplesPage,
  MCPFAQPage,
  ExtensionPage,
  AutoApplyPage,
  SkillsPage,
} from '@/pages/docs';
import { HelpPage } from '@/pages/HelpPage';
import { AgentConnectionProvider } from '@/contexts/AgentConnectionContext';
import { Loader2 } from 'lucide-react';

/**
 * Smart layout that shows AppLayout for authenticated users,
 * or renders children directly for guests.
 *
 * Priority order:
 * 1. Loading -> spinner
 * 2. Authenticated + mustChangePassword -> SetPasswordPage (blocking)
 * 3. Authenticated + incomplete profile -> AppLayout + ProfileWizard overlay
 * 4. Authenticated -> AppLayout
 * 5. Guest -> Outlet (landing page)
 */
function SmartLayout() {
  const { isAuthenticated, isLoading, user } = useAuth();
  const { shouldShowWizard } = useProfileStatus();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Authenticated but must change password: block all routes
  if (isAuthenticated && user?.mustChangePassword) {
    return <SetPasswordPage />;
  }

  // Authenticated: wrap with AppLayout (+ ProfileWizard overlay if incomplete)
  // Admin users bypass the wizard - they need access to admin panel
  // AgentConnectionProvider at app level keeps SSE connected across navigation
  if (isAuthenticated) {
    return (
      <AgentConnectionProvider>
        <AppLayout />
        {shouldShowWizard && !user?.isAdmin && <ProfileWizard />}
      </AgentConnectionProvider>
    );
  }

  // Guest: redirect to login if not root path (landing page)
  if (location.pathname !== '/') {
    const next = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?next=${next}`} replace />;
  }

  // Guest: render children directly (landing page via HomePage)
  return <Outlet />;
}

/**
 * Home page that shows landing for guests, redirects authenticated users to dashboard.
 */
function HomePage() {
  const { isAuthenticated } = useAuth();
  return isAuthenticated ? <Navigate to="/dashboard" replace /> : <LandingPage />;
}

export function App() {
  return (
    <Routes>
      {/* Public pages - no layout */}
      <Route path="/apply" element={<ApplyPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/connect-mcp" element={<ConnectMCPPage />} />
      <Route path="/oauth/consent" element={<OAuthConsentPage />} />
      <Route path="/blog" element={<BlogPage />} />
      <Route path="/blog/:slug" element={<BlogPostPage />} />
      <Route path="/changelog" element={<ChangelogPage />} />
      <Route path="/about" element={<AboutPage />} />
      <Route path="/privacy" element={<PrivacyPolicyPage />} />
      <Route path="/terms" element={<TermsOfServicePage />} />

      {/* Redirect old /docs/mcp URLs */}
      <Route path="/docs/mcp/*" element={<Navigate to="/docs/ai-agent" replace />} />
      <Route path="/docs/mcp" element={<Navigate to="/docs/ai-agent" replace />} />

      {/* Public docs - AI Agent documentation */}
      <Route path="/docs/ai-agent" element={<DocsLayout />}>
        <Route index element={<MCPOverviewPage />} />
        <Route path="getting-started" element={<MCPGettingStartedPage />} />
        <Route path="setup" element={<Navigate to="/docs/ai-agent/getting-started" replace />} />
        <Route path="skills" element={<SkillsPage />} />
        <Route path="extension" element={<ExtensionPage />} />
        <Route path="auto-apply" element={<AutoApplyPage />} />
        <Route path="tools" element={<MCPToolsPage />} />
        <Route path="workflows" element={<MCPPromptsPage />} />
        <Route path="prompts" element={<Navigate to="/docs/ai-agent/workflows" replace />} />
        <Route path="examples" element={<MCPExamplesPage />} />
        <Route path="faq" element={<MCPFAQPage />} />
      </Route>

      {/* Smart layout - AppLayout for auth users, direct render for guests */}
      <Route element={<SmartLayout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/checklist" element={<ChecklistPage />} />
        <Route path="/companies/:companyId" element={<CompanyPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/signals" element={<SignalsPage />} />
        <Route path="/applications" element={<PipelinePage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/help" element={<HelpPage />} />
        <Route path="/studio" element={<StudioPage />} />
        <Route path="/admin" element={<AdminPage />} />
      </Route>
    </Routes>
  );
}
