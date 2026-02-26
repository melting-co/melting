import { Navigate, Outlet } from 'react-router-dom';
import { Header } from './Header';
import { Footer } from './Footer';
import { ExtensionReviewBanner } from '@/components/ExtensionReviewBanner';
import { CommandPaletteProvider } from '@/contexts/CommandPaletteContext';
import { CommandPalette } from '@/components/command-palette';
import { useAuth } from '@/contexts/AuthContext';

export function AppLayout() {
  const { isAuthenticated, isLoading } = useAuth();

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
      <div className="min-h-screen bg-background flex flex-col">
        <Header />
        <ExtensionReviewBanner />
        <main className="flex-1 overflow-auto">
          <Outlet />
        </main>
        <Footer />
        <CommandPalette />
      </div>
    </CommandPaletteProvider>
  );
}
