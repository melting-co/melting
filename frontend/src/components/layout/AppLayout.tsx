import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { Header } from './Header';
import { Footer } from './Footer';
import { ExtensionReviewBanner } from '@/components/ExtensionReviewBanner';
import { CommandPaletteProvider } from '@/contexts/CommandPaletteContext';
import { CommandPalette } from '@/components/command-palette';
import { useAuth } from '@/contexts/AuthContext';

// Pages that fill the viewport — no footer, no outer scroll
const FULL_BLEED_ROUTES = new Set(['/studio']);

export function AppLayout() {
  const { isAuthenticated, isLoading } = useAuth();
  const { pathname } = useLocation();
  const isFullBleed = FULL_BLEED_ROUTES.has(pathname);

  // Show nothing while checking auth status
  if (isLoading) {
    return null;
  }

  // Redirect to landing if not authenticated
  if (!isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  return (
    <CommandPaletteProvider>
      <div className={`bg-background flex flex-col ${isFullBleed ? 'h-screen overflow-hidden' : 'min-h-screen'}`}>
        <Header />
        <ExtensionReviewBanner />
        <main className={`flex-1 ${isFullBleed ? 'overflow-hidden min-h-0' : 'overflow-auto'}`}>
          <Outlet />
        </main>
        {!isFullBleed && <Footer />}
        <CommandPalette />
      </div>
    </CommandPaletteProvider>
  );
}
