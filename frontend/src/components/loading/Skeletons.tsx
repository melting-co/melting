import { Skeleton } from '@/components/ui';

// Company card skeleton for dashboard
export function CompanyCardSkeleton() {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <Skeleton className="h-5 w-32 mb-2" />
          <Skeleton className="h-4 w-48" />
        </div>
        <Skeleton className="h-4 w-12" />
      </div>
      <div className="flex items-center gap-4 mt-3">
        <Skeleton className="h-3 w-20" />
        <Skeleton className="h-3 w-24" />
        <Skeleton className="h-3 w-16" />
      </div>
    </div>
  );
}

// Signal row skeleton
export function SignalSkeleton() {
  return (
    <div className="flex items-center justify-between p-3 rounded-lg border border-border bg-surface">
      <div className="flex items-center gap-3">
        <Skeleton className="h-8 w-8 rounded-md" />
        <div>
          <Skeleton className="h-4 w-48 mb-1" />
          <Skeleton className="h-3 w-32" />
        </div>
      </div>
      <Skeleton className="h-4 w-16" />
    </div>
  );
}

// Job row skeleton
export function JobRowSkeleton() {
  return (
    <div className="flex items-start gap-3 p-3 rounded-lg border border-border bg-surface">
      <Skeleton className="h-4 w-4 mt-0.5" />
      <div className="flex-1">
        <Skeleton className="h-4 w-48 mb-1" />
        <Skeleton className="h-3 w-64" />
      </div>
      <Skeleton className="h-8 w-16" />
    </div>
  );
}

// Contact card skeleton
export function ContactCardSkeleton() {
  return (
    <div className="rounded-lg border border-border bg-surface p-4">
      <div className="flex items-start justify-between mb-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Skeleton className="h-4 w-32" />
            <Skeleton className="h-3 w-8" />
          </div>
          <Skeleton className="h-3 w-48" />
        </div>
      </div>
      <div className="flex items-center gap-1.5 mb-3">
        {[1, 2, 3].map((i) => (
          <div key={i} className="flex items-center">
            <Skeleton className="h-4 w-4 rounded-full" />
            {i < 3 && <Skeleton className="h-0.5 w-4 mx-0.5" />}
          </div>
        ))}
      </div>
      <Skeleton className="h-8 w-24" />
    </div>
  );
}

// Pipeline card skeleton
export function PipelineCardSkeleton() {
  return (
    <div className="rounded-lg border border-border bg-surface p-3">
      <Skeleton className="h-3 w-20 mb-1" />
      <Skeleton className="h-4 w-full mb-2" />
      <Skeleton className="h-3 w-24" />
    </div>
  );
}

// Section loading skeleton - for dashboard sections
export function SectionSkeleton({ title, count = 3 }: { title?: string; count?: number }) {
  return (
    <section className="mb-8">
      {title && (
        <div className="flex items-center justify-between mb-4">
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-4 w-16" />
        </div>
      )}
      <div className="space-y-3">
        {Array.from({ length: count }).map((_, i) => (
          <CompanyCardSkeleton key={i} />
        ))}
      </div>
    </section>
  );
}

// Dashboard loading skeleton
export function DashboardSkeleton() {
  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      {/* Signals section */}
      <section className="mb-8">
        <div className="flex items-center justify-between mb-4">
          <Skeleton className="h-4 w-16" />
          <Skeleton className="h-4 w-20" />
        </div>
        <div className="space-y-2">
          {[1, 2, 3].map((i) => (
            <SignalSkeleton key={i} />
          ))}
        </div>
      </section>

      {/* Companies section */}
      <section className="mb-8">
        <div className="flex items-center justify-between mb-4">
          <Skeleton className="h-4 w-32" />
          <Skeleton className="h-4 w-16" />
        </div>
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <CompanyCardSkeleton key={i} />
          ))}
        </div>
      </section>

      {/* Pipeline summary */}
      <div className="rounded-lg border border-border bg-surface p-4">
        <Skeleton className="h-4 w-24 mb-3" />
        <div className="flex items-center gap-4">
          <Skeleton className="h-3 w-16" />
          <Skeleton className="h-3 w-16" />
          <Skeleton className="h-3 w-20" />
          <Skeleton className="h-3 w-14" />
        </div>
      </div>
    </div>
  );
}

// Inline loading indicator
export function InlineLoading({ text }: { text: string }) {
  return (
    <div className="flex items-center gap-2 text-muted-foreground">
      <div className="h-4 w-4 border-2 border-current border-t-transparent rounded-full animate-spin" />
      <span className="text-sm">{text}</span>
    </div>
  );
}

// AI generation loading modal
export function GeneratingDraftSkeleton() {
  return (
    <div className="p-6 text-center">
      <div className="h-8 w-8 border-2 border-accent border-t-transparent rounded-full animate-spin mx-auto mb-4" />
      <p className="text-sm font-medium text-foreground mb-1">Generating Draft...</p>
      <p className="text-xs text-muted-foreground">Creating personalized email...</p>
    </div>
  );
}
