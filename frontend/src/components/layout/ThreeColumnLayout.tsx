import { type ReactNode } from 'react';
import { cn } from '@/lib/utils';

interface ThreeColumnLayoutProps {
  leftPanel: ReactNode;
  centerPanel: ReactNode;
  rightPanel?: ReactNode;
  className?: string;
}

export function ThreeColumnLayout({
  leftPanel,
  centerPanel,
  rightPanel,
  className,
}: ThreeColumnLayoutProps) {
  return (
    <div className={cn('flex h-full gap-4', className)}>
      {/* Left Sidebar - Fixed 250px */}
      <aside className="w-[250px] flex-shrink-0 overflow-y-auto">
        {leftPanel}
      </aside>

      {/* Center Panel - Flexible */}
      <main className="flex-1 min-w-0 overflow-y-auto">
        {centerPanel}
      </main>

      {/* Right Panel - Fixed 400px (only if provided) */}
      {rightPanel && (
        <aside className="w-[400px] flex-shrink-0 overflow-hidden flex flex-col">
          {rightPanel}
        </aside>
      )}
    </div>
  );
}
