import { useState, useCallback } from 'react';
import { Plus, Trash2, Loader2, GripVertical } from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Input,
} from '@/components/ui';
import { useSequenceManagement } from '@/hooks';
import type { SequenceStep } from '@/hooks';

interface CreateSequenceModalProps {
  open: boolean;
  onClose: () => void;
  companyId: string;
  onSuccess: () => void;
}

interface StepFormData {
  delay_days: number;
  description: string;
}

const DEFAULT_STEPS: StepFormData[] = [
  { delay_days: 0, description: 'Initial outreach' },
  { delay_days: 3, description: 'First follow-up' },
  { delay_days: 5, description: 'Second follow-up' },
];

export function CreateSequenceModal({
  open,
  onClose,
  companyId,
  onSuccess,
}: CreateSequenceModalProps) {
  const [name, setName] = useState('Outreach Sequence');
  const [steps, setSteps] = useState<StepFormData[]>(DEFAULT_STEPS);

  const { createSequence, isCreating, error } = useSequenceManagement(companyId, () => {
    onSuccess();
    handleClose();
  });

  const handleClose = useCallback(() => {
    setName('Outreach Sequence');
    setSteps(DEFAULT_STEPS);
    onClose();
  }, [onClose]);

  const MAX_STEPS = 3;

  const handleAddStep = () => {
    if (steps.length >= MAX_STEPS) return;
    const lastStep = steps[steps.length - 1];
    const newDelayDays = lastStep ? lastStep.delay_days + 3 : 0;
    setSteps([
      ...steps,
      { delay_days: newDelayDays, description: `Follow-up ${steps.length}` },
    ]);
  };

  const handleRemoveStep = (index: number) => {
    if (steps.length <= 1) return;
    setSteps(steps.filter((_, i) => i !== index));
  };

  const handleUpdateStep = (index: number, field: keyof StepFormData, value: string | number) => {
    setSteps(
      steps.map((step, i) =>
        i === index ? { ...step, [field]: value } : step
      )
    );
  };

  const handleSubmit = async () => {
    if (!name.trim() || steps.length === 0) return;

    const sequenceSteps: SequenceStep[] = steps.map((step, index) => ({
      step_number: index + 1,
      delay_days: step.delay_days,
      description: step.description,
      email_type: index === 0 ? 'initial' : 'follow_up',
    }));

    await createSequence({
      name: name.trim(),
      steps: sequenceSteps,
      status: 'active',
    });
  };

  // Calculate total duration
  const totalDays = steps.reduce((sum, step) => sum + step.delay_days, 0);

  const isValid = name.trim() && steps.length > 0 && steps.every((s) => s.description.trim());

  return (
    <Dialog open={open} onClose={handleClose}>
      <DialogHeader onClose={handleClose}>
        <DialogTitle>Create Sequence</DialogTitle>
      </DialogHeader>
      <DialogContent>
        <div className="space-y-6">
          {/* Sequence Name */}
          <div>
            <label className="text-sm font-medium text-foreground">Sequence Name</label>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Initial Outreach"
              className="mt-1"
            />
          </div>

          {/* Steps */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <label className="text-sm font-medium text-foreground">Steps</label>
              <span className="text-xs text-muted-foreground">
                {steps.length} step{steps.length !== 1 ? 's' : ''} &middot; {totalDays} days total
              </span>
            </div>

            <div className="space-y-3">
              {steps.map((step, index) => (
                <div
                  key={index}
                  className="flex items-start gap-3 p-3 rounded-lg border border-border bg-surface"
                >
                  <div className="flex items-center gap-2 pt-2">
                    <GripVertical className="h-4 w-4 text-muted-foreground" />
                    <span className="w-6 h-6 rounded-full bg-accent/20 flex items-center justify-center text-xs font-medium text-accent">
                      {index + 1}
                    </span>
                  </div>

                  <div className="flex-1 space-y-2">
                    <Input
                      value={step.description}
                      onChange={(e) => handleUpdateStep(index, 'description', e.target.value)}
                      placeholder="Step description..."
                      className="text-sm"
                    />
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground">Wait</span>
                      <Input
                        type="number"
                        min={0}
                        value={step.delay_days}
                        onChange={(e) =>
                          handleUpdateStep(index, 'delay_days', parseInt(e.target.value) || 0)
                        }
                        className="w-16 text-sm text-center"
                      />
                      <span className="text-xs text-muted-foreground">days{index === 0 ? ' (from enrollment)' : ' (after previous step)'}</span>
                    </div>
                  </div>

                  <button
                    onClick={() => handleRemoveStep(index)}
                    disabled={steps.length <= 1}
                    className="p-1.5 rounded hover:bg-elevated text-muted-foreground hover:text-error transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>

            {steps.length < MAX_STEPS && (
              <Button
                variant="ghost"
                size="sm"
                onClick={handleAddStep}
                className="mt-3"
              >
                <Plus className="h-4 w-4 mr-1" />
                Add Step
              </Button>
            )}
          </div>

          {/* Error */}
          {error && (
            <p className="text-sm text-error">{error}</p>
          )}

          {/* Actions */}
          <div className="flex justify-end gap-2 pt-4">
            <Button variant="ghost" onClick={handleClose} disabled={isCreating}>
              Cancel
            </Button>
            <Button onClick={handleSubmit} disabled={isCreating || !isValid}>
              {isCreating ? (
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
              ) : null}
              Create Sequence
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
