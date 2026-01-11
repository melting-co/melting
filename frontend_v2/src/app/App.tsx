import { Routes, Route } from 'react-router-dom';
import { AppLayout } from '@/components/layout';
import {
  DashboardPage,
  PipelinePage,
  CompanyPage,
  SettingsPage,
  LoginPage,
  OnboardingPage,
} from '@/pages';

export function App() {
  return (
    <Routes>
      {/* Auth pages - no layout */}
      <Route path="/login" element={<LoginPage />} />
      <Route path="/onboarding" element={<OnboardingPage />} />

      {/* Main app - with layout */}
      <Route element={<AppLayout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/pipeline" element={<PipelinePage />} />
        <Route path="/companies/:companyId" element={<CompanyPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}
