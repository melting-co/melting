/**
 * AppTourStep
 *
 * Step 5 (final) in the onboarding flow. Shows a 5-slide carousel with dot
 * navigation, previewing key app features. Uses stepOverride to control
 * Next button behavior: advance slides within the carousel, then complete
 * onboarding on the last slide.
 */

import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { cn } from '@/lib/utils';
import { useOnboardingContext } from '../context';

const TOUR_SLIDES = [
  {
    id: 'dashboard',
    image: '/images/tour/dashboard.png',
    title: 'Dashboard',
    description:
      "Your home base. See which companies just raised funding, who's hiring, and your pipeline at a glance.",
  },
  {
    id: 'discover',
    image: '/images/tour/discover.png',
    title: 'Discover Companies',
    description:
      'Find companies that just raised funding or are actively hiring. Track the ones you want to pursue.',
  },
  {
    id: 'company',
    image: '/images/tour/company.png',
    title: 'Company Pages',
    description:
      'Everything about a company in one place — matched jobs, contacts for outreach, and AI research. Apply to roles directly from here.',
  },
  {
    id: 'apply',
    image: '/images/tour/apply.png',
    title: 'Apply with AI',
    description:
      "When you're ready to apply, Claude opens the application, fills every field, and tailors your resume. You review everything before it submits.",
  },
  {
    id: 'tasks',
    image: '/images/tour/tasks.png',
    title: 'Tasks',
    description:
      'Your daily to-do list — auto-generated as you use Melting. Follow-ups, replies, interview prep. Nothing falls through the cracks.',
  },
] as const;

export function AppTourStep() {
  const { setStepOverride, close, refetchProfileStatus } = useOnboardingContext();
  const navigate = useNavigate();
  const [slideIndex, setSlideIndex] = useState(0);
  const [imageErrors, setImageErrors] = useState<Set<string>>(new Set());

  const isLastSlide = slideIndex === TOUR_SLIDES.length - 1;
  const currentSlide = TOUR_SLIDES[slideIndex]!;

  const handleNext = useCallback(async (): Promise<boolean> => {
    if (!isLastSlide) {
      setSlideIndex((i) => i + 1);
      return false; // Don't advance to next onboarding step
    }
    return true; // Complete onboarding
  }, [isLastSlide]);

  useEffect(() => {
    setStepOverride({
      canProceed: true,
      onNext: handleNext,
      nextLabel: isLastSlide ? 'Start Using Melting' : 'Next',
    });
    return () => setStepOverride(null);
  }, [handleNext, isLastSlide, setStepOverride]);

  const handleImageError = (slideId: string) => {
    setImageErrors((prev) => new Set(prev).add(slideId));
  };

  // Placeholder colors for fallback
  const PLACEHOLDER_COLORS = [
    'bg-blue-500/20',
    'bg-emerald-500/20',
    'bg-purple-500/20',
    'bg-orange-500/20',
    'bg-pink-500/10',
  ];

  return (
    <div data-step="app_tour" className="space-y-6">
      {/* Heading */}
      <h2 className="text-lg font-semibold text-foreground text-center">
        Here's how Melting works
      </h2>

      {/* Slide content */}
      <div className="space-y-4">
        {/* Image container */}
        <div className="rounded-xl border border-border overflow-hidden aspect-video">
          {imageErrors.has(currentSlide.id) ? (
            <div
              className={cn(
                'w-full h-full flex items-center justify-center',
                PLACEHOLDER_COLORS[slideIndex]
              )}
            >
              <span className="text-lg font-medium text-muted-foreground">
                {currentSlide.title}
              </span>
            </div>
          ) : (
            <img
              src={currentSlide.image}
              alt={`${currentSlide.title} screenshot`}
              className="w-full h-full object-cover"
              onError={() => handleImageError(currentSlide.id)}
            />
          )}
        </div>

        {/* Title + description */}
        <div className="text-center space-y-1">
          <h3 className="text-base font-semibold text-foreground">
            {currentSlide.title}
          </h3>
          <p className="text-sm text-muted-foreground max-w-md mx-auto">
            {currentSlide.description}
          </p>
        </div>
      </div>

      {/* Dot navigation */}
      <div className="flex justify-center gap-2">
        {TOUR_SLIDES.map((slide, idx) => (
          <button
            key={slide.id}
            type="button"
            onClick={() => setSlideIndex(idx)}
            className={cn(
              'h-2 rounded-full transition-all',
              idx === slideIndex
                ? 'w-6 bg-accent'
                : 'w-2 bg-muted-foreground/30 hover:bg-muted-foreground/50'
            )}
            aria-label={`Go to slide ${idx + 1}: ${slide.title}`}
          />
        ))}
      </div>

      {/* Skip Tour */}
      <div className="text-center">
        <button
          type="button"
          onClick={async () => {
            await refetchProfileStatus();
            close();
            navigate('/dashboard');
          }}
          className="text-sm text-muted-foreground hover:text-foreground transition-colors"
        >
          Skip Tour
        </button>
      </div>
    </div>
  );
}
