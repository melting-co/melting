import { Outlet } from 'react-router-dom';
import { Header } from './Header';
import { CommandPaletteProvider } from '@/contexts/CommandPaletteContext';
import { CommandPalette } from '@/components/command-palette';

export function AppLayout() {
  return (
    <CommandPaletteProvider>
      <div className="min-h-screen bg-background flex flex-col">
        <Header />
        <main className="flex-1 overflow-auto">
          <Outlet />
        </main>
        <CommandPalette />
      </div>
    </CommandPaletteProvider>
  );
}
