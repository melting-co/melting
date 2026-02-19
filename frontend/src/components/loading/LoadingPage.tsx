import { Spinner } from '@/components/ui';

interface LoadingPageProps {
  message?: string;
}

export function LoadingPage({ message = 'Loading...' }: LoadingPageProps) {
  return (
    <div className="flex flex-col items-center justify-center min-h-[400px]">
      <Spinner size="lg" className="text-accent mb-4" />
      <p className="text-sm text-muted-foreground">{message}</p>
    </div>
  );
}
