import { useState } from 'react';
import { Check, ChevronRight, Sparkles, Zap, FileText } from 'lucide-react';
import { SlideOutPanel } from '@/components/common/SlideOutPanel';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

interface SequenceSetupWizardProps {
  open: boolean;
  onClose: () => void;
  onComplete: (config: SequenceConfig) => Promise<void>;
}

export interface SequenceConfig {
  templateType: string;
  personalizationLevel: 'full' | 'light' | 'templates_only';
  name?: string;
}

type Step = 'template' | 'personalization' | 'confirm';

const TEMPLATE_OPTIONS = [
  {
    id: 'standard_outreach',
    name: 'Cold Outreach',
    description: 'Reach out to professionals at target companies',
    steps: ['Initial outreach', 'Follow-up', 'Value add', 'Final check-in'],
  },
  {
    id: 'warm_introduction',
    name: 'Warm Introduction',
    description: 'Ask for introductions or referrals from mutual connections',
    steps: ['Connection request', 'Referral ask', 'Thank you follow-up'],
  },
  {
    id: 'post_application',
    name: 'Post Application',
    description: 'Follow up after submitting a job application',
    steps: ['Introduction', 'Application follow-up', 'Check-in'],
  },
  {
    id: 'reconnection',
    name: 'Reconnection',
    description: 'Reconnect with past contacts or colleagues',
    steps: ['Initial reconnect', 'Catch-up request', 'Follow-up'],
  },
];

const PERSONALIZATION_OPTIONS = [
  {
    id: 'full' as const,
    name: 'Full Personalization',
    description: 'AI crafts unique emails using company news, research, and contact context',
    icon: Sparkles,
    recommended: true,
  },
  {
    id: 'light' as const,
    name: 'Light Personalization',
    description: 'Templates with personalized touches based on contact role and company',
    icon: Zap,
    recommended: false,
  },
  {
    id: 'templates_only' as const,
    name: 'Templates Only',
    description: 'Use templates as-is with just name/company substitution',
    icon: FileText,
    recommended: false,
  },
];

export function SequenceSetupWizard({
  open,
  onClose,
  onComplete,
}: SequenceSetupWizardProps) {
  const [step, setStep] = useState<Step>('template');
  const [templateType, setTemplateType] = useState<string>('');
  const [personalizationLevel, setPersonalizationLevel] = useState<'full' | 'light' | 'templates_only'>('full');
  const [sequenceName, setSequenceName] = useState('');
  const [isCreating, setIsCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const selectedTemplate = TEMPLATE_OPTIONS.find((t) => t.id === templateType);
  const selectedPersonalization = PERSONALIZATION_OPTIONS.find((p) => p.id === personalizationLevel);

  const handleNext = () => {
    if (step === 'template' && templateType) {
      setStep('personalization');
    } else if (step === 'personalization') {
      setStep('confirm');
    }
  };

  const handleBack = () => {
    if (step === 'personalization') {
      setStep('template');
    } else if (step === 'confirm') {
      setStep('personalization');
    }
  };

  const handleComplete = async () => {
    setIsCreating(true);
    setError(null);

    try {
      await onComplete({
        templateType,
        personalizationLevel,
        name: sequenceName || undefined,
      });
      // Reset and close
      resetState();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create sequence');
    } finally {
      setIsCreating(false);
    }
  };

  const resetState = () => {
    setStep('template');
    setTemplateType('');
    setPersonalizationLevel('full');
    setSequenceName('');
    setError(null);
  };

  const handleClose = () => {
    resetState();
    onClose();
  };

  return (
    <SlideOutPanel open={open} onClose={handleClose} title="Create Outreach Sequence" width="lg">
      <div className="flex flex-col h-full">
        {/* Progress indicator */}
        <div className="px-4 py-3 border-b border-border">
          <div className="flex items-center gap-2">
            <StepIndicator active={step === 'template'} completed={step !== 'template'} label="1. Template" />
            <ChevronRight className="h-4 w-4 text-muted-foreground" />
            <StepIndicator active={step === 'personalization'} completed={step === 'confirm'} label="2. Personalization" />
            <ChevronRight className="h-4 w-4 text-muted-foreground" />
            <StepIndicator active={step === 'confirm'} completed={false} label="3. Confirm" />
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-4">
          {step === 'template' && (
            <div className="space-y-4">
              <div>
                <h3 className="text-sm font-medium text-foreground mb-1">Choose a sequence template</h3>
                <p className="text-xs text-muted-foreground">
                  Select the type of outreach that best fits your goal
                </p>
              </div>

              <div className="space-y-2">
                {TEMPLATE_OPTIONS.map((template) => (
                  <button
                    key={template.id}
                    onClick={() => setTemplateType(template.id)}
                    className={cn(
                      'w-full text-left p-4 rounded-lg border transition-all',
                      templateType === template.id
                        ? 'border-primary bg-primary/5'
                        : 'border-border hover:border-primary/50'
                    )}
                  >
                    <div className="flex items-start justify-between">
                      <div>
                        <h4 className="font-medium text-foreground">{template.name}</h4>
                        <p className="text-sm text-muted-foreground mt-0.5">
                          {template.description}
                        </p>
                        <div className="flex flex-wrap gap-1.5 mt-2">
                          {template.steps.map((s, i) => (
                            <span
                              key={i}
                              className="text-xs bg-muted px-2 py-0.5 rounded-full text-muted-foreground"
                            >
                              {i + 1}. {s}
                            </span>
                          ))}
                        </div>
                      </div>
                      {templateType === template.id && (
                        <Check className="h-5 w-5 text-primary flex-shrink-0" />
                      )}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}

          {step === 'personalization' && (
            <div className="space-y-4">
              <div>
                <h3 className="text-sm font-medium text-foreground mb-1">Choose personalization level</h3>
                <p className="text-xs text-muted-foreground">
                  Higher personalization creates more relevant emails but takes longer to generate
                </p>
              </div>

              <div className="space-y-2">
                {PERSONALIZATION_OPTIONS.map((option) => {
                  const Icon = option.icon;
                  return (
                    <button
                      key={option.id}
                      onClick={() => setPersonalizationLevel(option.id)}
                      className={cn(
                        'w-full text-left p-4 rounded-lg border transition-all',
                        personalizationLevel === option.id
                          ? 'border-primary bg-primary/5'
                          : 'border-border hover:border-primary/50'
                      )}
                    >
                      <div className="flex items-start gap-3">
                        <div
                          className={cn(
                            'p-2 rounded-lg',
                            personalizationLevel === option.id
                              ? 'bg-primary/10 text-primary'
                              : 'bg-muted text-muted-foreground'
                          )}
                        >
                          <Icon className="h-5 w-5" />
                        </div>
                        <div className="flex-1">
                          <div className="flex items-center gap-2">
                            <h4 className="font-medium text-foreground">{option.name}</h4>
                            {option.recommended && (
                              <span className="text-[10px] font-medium bg-primary/10 text-primary px-1.5 py-0.5 rounded">
                                Recommended
                              </span>
                            )}
                          </div>
                          <p className="text-sm text-muted-foreground mt-0.5">
                            {option.description}
                          </p>
                        </div>
                        {personalizationLevel === option.id && (
                          <Check className="h-5 w-5 text-primary flex-shrink-0" />
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {step === 'confirm' && (
            <div className="space-y-6">
              <div>
                <h3 className="text-sm font-medium text-foreground mb-1">Review your sequence</h3>
                <p className="text-xs text-muted-foreground">
                  Confirm your selections and optionally name your sequence
                </p>
              </div>

              {/* Summary */}
              <div className="bg-muted/30 rounded-lg p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-muted-foreground">Template</span>
                  <span className="text-sm font-medium text-foreground">
                    {selectedTemplate?.name}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-muted-foreground">Personalization</span>
                  <span className="text-sm font-medium text-foreground">
                    {selectedPersonalization?.name}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-muted-foreground">Steps</span>
                  <span className="text-sm font-medium text-foreground">
                    {selectedTemplate?.steps.length || 0} emails
                  </span>
                </div>
              </div>

              {/* Sequence name (optional) */}
              <div>
                <label className="block text-sm font-medium text-foreground mb-1.5">
                  Sequence name (optional)
                </label>
                <input
                  type="text"
                  value={sequenceName}
                  onChange={(e) => setSequenceName(e.target.value)}
                  placeholder="e.g., Stripe Outreach Q1"
                  className="w-full px-3 py-2 rounded-md border border-border bg-background text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                />
                <p className="text-xs text-muted-foreground mt-1">
                  A custom name helps you identify this sequence later
                </p>
              </div>

              {error && (
                <div className="p-3 bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-800 rounded-lg text-sm text-red-600">
                  {error}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Footer actions */}
        <div className="px-4 py-3 border-t border-border flex items-center justify-between">
          <Button
            variant="ghost"
            size="sm"
            onClick={step === 'template' ? handleClose : handleBack}
          >
            {step === 'template' ? 'Cancel' : 'Back'}
          </Button>

          {step === 'confirm' ? (
            <Button
              size="sm"
              onClick={handleComplete}
              disabled={isCreating}
            >
              {isCreating ? 'Creating...' : 'Create Sequence'}
            </Button>
          ) : (
            <Button
              size="sm"
              onClick={handleNext}
              disabled={step === 'template' && !templateType}
            >
              Continue
            </Button>
          )}
        </div>
      </div>
    </SlideOutPanel>
  );
}

function StepIndicator({
  active,
  completed,
  label,
}: {
  active: boolean;
  completed: boolean;
  label: string;
}) {
  return (
    <div className="flex items-center gap-1.5">
      <div
        className={cn(
          'w-5 h-5 rounded-full flex items-center justify-center text-xs font-medium',
          active && 'bg-primary text-primary-foreground',
          completed && 'bg-green-500 text-white',
          !active && !completed && 'bg-muted text-muted-foreground'
        )}
      >
        {completed ? <Check className="h-3 w-3" /> : label.charAt(0)}
      </div>
      <span
        className={cn(
          'text-xs',
          active ? 'text-foreground font-medium' : 'text-muted-foreground'
        )}
      >
        {label.slice(3)}
      </span>
    </div>
  );
}
