import { Loader2, CheckCircle, Circle, Building2, Briefcase, Users, Sparkles } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { HuntStep, HuntStepEvent } from '@/types/hunt';

interface HuntProgressProps {
  currentStep: HuntStepEvent | null;
  jobMatchCount: number;
  contactMatchCount: number;
}

type Phase = 'setup' | 'jobs' | 'contacts' | 'matching';

const PHASES: { key: Phase; label: string; icon: typeof Building2 }[] = [
  { key: 'setup', label: 'Setup', icon: Building2 },
  { key: 'jobs', label: 'Jobs', icon: Briefcase },
  { key: 'contacts', label: 'Contacts', icon: Users },
  { key: 'matching', label: 'Matching', icon: Sparkles },
];

function getPhaseFromStep(step: HuntStep): Phase {
  switch (step) {
    case 'enriching_company':
    case 'company_enriched':
    case 'enrichment_skipped':
    case 'tracking_company':
    case 'company_tracked':
      return 'setup';
    case 'discovering_jobs':
    case 'jobs_discovered':
      return 'jobs';
    case 'discovering_contacts':
    case 'contacts_discovered':
      return 'contacts';
    case 'matching':
      return 'matching';
  }
}

function getPhaseStatus(phase: Phase, currentPhase: Phase | null): 'complete' | 'active' | 'pending' {
  if (!currentPhase) return 'pending';

  const phaseOrder = ['setup', 'jobs', 'contacts', 'matching'];
  const currentIndex = phaseOrder.indexOf(currentPhase);
  const phaseIndex = phaseOrder.indexOf(phase);

  if (phaseIndex < currentIndex) return 'complete';
  if (phaseIndex === currentIndex) return 'active';
  return 'pending';
}

export function HuntProgress({ currentStep, jobMatchCount, contactMatchCount }: HuntProgressProps) {
  const currentPhase = currentStep ? getPhaseFromStep(currentStep.step) : null;

  return (
    <div className="bg-elevated rounded-lg p-4 space-y-3">
      {/* Phase indicators */}
      <div className="flex items-center justify-between">
        {PHASES.map((phase, index) => {
          const status = getPhaseStatus(phase.key, currentPhase);

          return (
            <div key={phase.key} className="flex items-center">
              <div className="flex flex-col items-center">
                <div
                  className={cn(
                    'h-8 w-8 rounded-full flex items-center justify-center transition-colors',
                    status === 'complete' && 'bg-green-500/20 text-green-500',
                    status === 'active' && 'bg-accent/20 text-accent',
                    status === 'pending' && 'bg-muted/20 text-muted'
                  )}
                >
                  {status === 'complete' ? (
                    <CheckCircle className="h-4 w-4" />
                  ) : status === 'active' ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Circle className="h-4 w-4" />
                  )}
                </div>
                <span
                  className={cn(
                    'text-xs mt-1',
                    status === 'active' ? 'text-accent font-medium' : 'text-muted'
                  )}
                >
                  {phase.label}
                </span>
              </div>
              {index < PHASES.length - 1 && PHASES[index + 1] && (
                <div
                  className={cn(
                    'w-8 h-0.5 mx-1',
                    getPhaseStatus(PHASES[index + 1]!.key, currentPhase) !== 'pending'
                      ? 'bg-green-500/50'
                      : 'bg-muted/30'
                  )}
                />
              )}
            </div>
          );
        })}
      </div>

      {/* Current step message */}
      {currentStep && (
        <div className="text-sm text-secondary text-center">
          {currentStep.message}
        </div>
      )}

      {/* Live counts */}
      {(jobMatchCount > 0 || contactMatchCount > 0) && (
        <div className="flex justify-center gap-6 pt-2 border-t border-border">
          <div className="flex items-center gap-2 text-sm">
            <Briefcase className="h-4 w-4 text-accent" />
            <span className="text-primary font-medium">{jobMatchCount}</span>
            <span className="text-muted">matched jobs</span>
          </div>
          <div className="flex items-center gap-2 text-sm">
            <Users className="h-4 w-4 text-accent" />
            <span className="text-primary font-medium">{contactMatchCount}</span>
            <span className="text-muted">contacts</span>
          </div>
        </div>
      )}
    </div>
  );
}
