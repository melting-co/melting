/**
 * WelcomeStep
 *
 * First step in the onboarding flow. Pure presentational component that
 * introduces the user to Melting and previews what onboarding involves.
 * No form state, no validation, no stepOverride.
 */

import { useEffect } from 'react';
import { FileText, User, Bot, Compass } from 'lucide-react';
import { useOnboardingContext } from '../context';

const CHECKLIST_ITEMS = [
  {
    icon: FileText,
    title: 'Upload your resume',
    description: 'So our AI can understand your background',
  },
  {
    icon: User,
    title: 'Add your name & LinkedIn',
    description: 'For auto-filling job applications',
  },
  {
    icon: Bot,
    title: 'Connect to Claude',
    description: 'Your AI assistant for job search',
  },
  {
    icon: Compass,
    title: 'Quick tour of the app',
    description: 'See what Melting can do for you',
  },
] as const;

export function WelcomeStep() {
  const { setStepOverride } = useOnboardingContext();

  useEffect(() => {
    setStepOverride({
      canProceed: true,
      onNext: async () => true,
      nextLabel: 'Get Started',
    });
    return () => setStepOverride(null);
  }, [setStepOverride]);

  return (
    <div data-step="welcome" className="flex flex-col items-center justify-center text-center space-y-8 min-h-[calc(100vh-12rem)]">
      {/* Heading */}
      <div className="space-y-3">
        <h2 className="text-3xl font-semibold text-foreground">
          Welcome to Melting
        </h2>
        <p className="text-base text-muted-foreground">
          Your AI-powered job search co-pilot.
          <br />
          Let's get you set up in about 2 minutes.
        </p>
      </div>

      {/* Checklist preview */}
      <div className="w-full max-w-md rounded-xl border border-border bg-elevated p-6 text-left space-y-5">
        <p className="text-base font-medium text-foreground">
          Here's what we'll do:
        </p>
        <div className="space-y-4">
          {CHECKLIST_ITEMS.map((item) => (
            <div key={item.title} className="flex items-start gap-4">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-accent/10 text-accent shrink-0 mt-0.5">
                <item.icon className="h-4 w-4" />
              </div>
              <div>
                <p className="text-sm font-medium text-foreground">{item.title}</p>
                <p className="text-sm text-muted-foreground">{item.description}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Footer text */}
      <p className="text-sm text-muted-foreground">
        You can always update your profile later in Settings
      </p>
    </div>
  );
}
