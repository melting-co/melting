import { useState, useEffect } from 'react';
import { Loader2, AlertCircle, Plus, Trash2 } from 'lucide-react';
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogContent,
  Button,
  Textarea,
  Input,
} from '@/components/ui';
import { useSequences, useSequenceManagement } from '@/hooks';
import type { ContactWarmth } from '@/types';
import type { SequenceStep } from '@/hooks';

// =============================================================================
// Log Activity Modal
// =============================================================================

interface LogActivityModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (data: { type: string; title: string; notes?: string }) => Promise<boolean>;
  isLoading: boolean;
}

const ACTIVITY_TYPES = [
  { value: 'call_logged', label: 'Phone Call' },
  { value: 'meeting_completed', label: 'Meeting' },
  { value: 'email_sent', label: 'Email Sent' },
  { value: 'custom', label: 'Other' },
];

export function LogActivityModal({
  open,
  onClose,
  onSubmit,
  isLoading,
}: LogActivityModalProps) {
  const [type, setType] = useState('call_logged');
  const [title, setTitle] = useState('');
  const [notes, setNotes] = useState('');

  const handleSubmit = async () => {
    if (!title.trim()) return;
    const success = await onSubmit({ type, title, notes: notes || undefined });
    if (success) {
      setType('call_logged');
      setTitle('');
      setNotes('');
      onClose();
    }
  };

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <DialogTitle>Log Interaction</DialogTitle>
      </DialogHeader>
      <DialogContent>
        <div className="space-y-4">
          <div>
            <label className="text-sm font-medium text-primary">Interaction Type</label>
            <select
              value={type}
              onChange={(e) => setType(e.target.value)}
              className="w-full mt-1 px-3 py-2 bg-surface border border-border rounded-lg text-primary focus:outline-none focus:ring-2 focus:ring-accent/50"
            >
              {ACTIVITY_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-sm font-medium text-primary">Title</label>
            <Input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., 30 min intro call"
              className="mt-1"
            />
          </div>

          <div>
            <label className="text-sm font-medium text-primary">Notes (optional)</label>
            <Textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Key discussion points, follow-ups..."
              rows={4}
              className="mt-1"
            />
          </div>

          <div className="flex justify-end gap-2 pt-4">
            <Button variant="ghost" onClick={onClose} disabled={isLoading}>
              Cancel
            </Button>
            <Button onClick={handleSubmit} disabled={isLoading || !title.trim()}>
              {isLoading ? (
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
              ) : null}
              Log Interaction
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// =============================================================================
// Update Warmth Modal
// =============================================================================

interface UpdateWarmthModalProps {
  open: boolean;
  onClose: () => void;
  currentWarmth: ContactWarmth;
  onSubmit: (warmth: ContactWarmth, notes?: string) => Promise<boolean>;
  isLoading: boolean;
}

const WARMTH_OPTIONS: { value: ContactWarmth; label: string; description: string }[] = [
  { value: 'cold', label: 'Cold', description: 'No relationship yet, initial outreach' },
  { value: 'warm', label: 'Warm', description: 'Have connected, positive response' },
  { value: 'hot', label: 'Hot', description: 'Strong relationship, actively engaged' },
];

export function UpdateWarmthModal({
  open,
  onClose,
  currentWarmth,
  onSubmit,
  isLoading,
}: UpdateWarmthModalProps) {
  const [warmth, setWarmth] = useState<ContactWarmth>(currentWarmth);
  const [notes, setNotes] = useState('');

  const handleSubmit = async () => {
    const success = await onSubmit(warmth, notes || undefined);
    if (success) {
      setNotes('');
      onClose();
    }
  };

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <DialogTitle>Update Relationship Warmth</DialogTitle>
      </DialogHeader>
      <DialogContent>
        <div className="space-y-4">
          <div className="space-y-2">
            {WARMTH_OPTIONS.map((option) => (
              <label
                key={option.value}
                className={`flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-colors ${
                  warmth === option.value
                    ? 'border-accent bg-accent/5'
                    : 'border-border hover:border-accent/50'
                }`}
              >
                <input
                  type="radio"
                  name="warmth"
                  value={option.value}
                  checked={warmth === option.value}
                  onChange={() => setWarmth(option.value)}
                  className="mt-1"
                />
                <div>
                  <p className="font-medium text-primary">{option.label}</p>
                  <p className="text-sm text-secondary">{option.description}</p>
                </div>
              </label>
            ))}
          </div>

          <div>
            <label className="text-sm font-medium text-primary">Reason for change (optional)</label>
            <Textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g., Had a great call, they're interested..."
              rows={3}
              className="mt-1"
            />
          </div>

          <div className="flex justify-end gap-2 pt-4">
            <Button variant="ghost" onClick={onClose} disabled={isLoading}>
              Cancel
            </Button>
            <Button
              onClick={handleSubmit}
              disabled={isLoading || warmth === currentWarmth}
            >
              {isLoading ? (
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
              ) : null}
              Update Warmth
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// =============================================================================
// Add Note Modal
// =============================================================================

interface AddNoteModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (content: string) => Promise<boolean>;
  isLoading: boolean;
}

export function AddNoteModal({
  open,
  onClose,
  onSubmit,
  isLoading,
}: AddNoteModalProps) {
  const [content, setContent] = useState('');

  const handleSubmit = async () => {
    if (!content.trim()) return;
    const success = await onSubmit(content);
    if (success) {
      setContent('');
      onClose();
    }
  };

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <DialogTitle>Add Note</DialogTitle>
      </DialogHeader>
      <DialogContent>
        <div className="space-y-4">
          <div>
            <Textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Write your note..."
              rows={6}
              autoFocus
            />
          </div>

          <div className="flex justify-end gap-2 pt-4">
            <Button variant="ghost" onClick={onClose} disabled={isLoading}>
              Cancel
            </Button>
            <Button onClick={handleSubmit} disabled={isLoading || !content.trim()}>
              {isLoading ? (
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
              ) : null}
              Save Note
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// =============================================================================
// Enroll in Sequence Modal
// =============================================================================

interface EnrollSequenceModalProps {
  open: boolean;
  onClose: () => void;
  companyId: string;
  contactEmail?: string;
  isAlreadyEnrolled?: boolean;
  /** Now only requires sequence_id - draft is auto-generated from template */
  onSubmit: (sequenceId: string) => Promise<boolean>;
  isLoading: boolean;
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

export function EnrollSequenceModal({
  open,
  onClose,
  companyId,
  contactEmail,
  isAlreadyEnrolled = false,
  onSubmit,
  isLoading,
}: EnrollSequenceModalProps) {
  const hasEmail = !!contactEmail;
  const [isCreatingSequence, setIsCreatingSequence] = useState(false);
  const [sequenceName, setSequenceName] = useState('Outreach Sequence');
  const [steps, setSteps] = useState<StepFormData[]>(DEFAULT_STEPS);

  // Fetch the sequence for this company
  const { sequence, isLoading: isSequenceLoading, error: sequenceError, refetch } = useSequences(companyId);

  // Sequence creation
  const { createSequence, isCreating, error: createError } = useSequenceManagement(companyId, () => {
    refetch();
    setIsCreatingSequence(false);
  });

  // Reset form when modal opens
  useEffect(() => {
    if (open) {
      setIsCreatingSequence(false);
      setSequenceName('Outreach Sequence');
      setSteps(DEFAULT_STEPS);
    }
  }, [open]);

  const handleSubmit = async () => {
    if (!sequence) return;
    const success = await onSubmit(sequence.id);
    if (success) {
      onClose();
    }
  };

  const handleCreateSequence = async () => {
    if (!sequenceName.trim() || steps.length === 0) return;

    const sequenceSteps: SequenceStep[] = steps.map((step, index) => ({
      step_number: index + 1,
      delay_days: step.delay_days,
      description: step.description,
      email_type: index === 0 ? 'initial' : 'follow_up',
    }));

    await createSequence({
      name: sequenceName.trim(),
      steps: sequenceSteps,
      status: 'active',
    });
  };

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

  const isValid = !isAlreadyEnrolled && !!sequence;
  const isCreateValid = sequenceName.trim() && steps.length > 0 && steps.every((s) => s.description.trim());
  const totalDays = steps.reduce((sum, step) => sum + step.delay_days, 0);

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <DialogTitle>
          {isCreatingSequence ? 'Create Sequence' : 'Enroll in Sequence'}
        </DialogTitle>
      </DialogHeader>
      <DialogContent>
        <div className="space-y-4">
          {/* Loading state */}
          {isSequenceLoading && (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="h-6 w-6 animate-spin text-muted" />
            </div>
          )}

          {/* Error state */}
          {sequenceError && (
            <div className="flex items-center gap-2 p-3 rounded-lg bg-error/10 text-error">
              <AlertCircle className="h-4 w-4" />
              <span className="text-sm">{sequenceError}</span>
            </div>
          )}

          {/* Already enrolled state */}
          {isAlreadyEnrolled && (
            <div className="text-center py-8">
              <p className="text-primary font-medium mb-2">Already enrolled</p>
              <p className="text-sm text-secondary">
                This contact is already enrolled in a sequence.
              </p>
            </div>
          )}

          {/* No email state */}
          {!isAlreadyEnrolled && !hasEmail && !isSequenceLoading && (
            <div className="text-center py-8">
              <div className="w-12 h-12 rounded-full bg-warning/10 flex items-center justify-center mx-auto mb-3">
                <AlertCircle className="h-6 w-6 text-warning" />
              </div>
              <p className="text-primary font-medium mb-2">No email address</p>
              <p className="text-sm text-secondary">
                This contact doesn't have an email address yet. Enrich the contact to get their email before enrolling in a sequence.
              </p>
            </div>
          )}

          {/* No sequence state - show option to create */}
          {!isAlreadyEnrolled && hasEmail && !isSequenceLoading && !sequence && !sequenceError && !isCreatingSequence && (
            <div className="text-center py-8">
              <p className="text-primary font-medium mb-2">No sequence created</p>
              <p className="text-sm text-secondary mb-4">
                Create a sequence to start enrolling contacts.
              </p>
              <Button onClick={() => setIsCreatingSequence(true)}>
                <Plus className="h-4 w-4 mr-1.5" />
                Create Sequence
              </Button>
            </div>
          )}

          {/* Inline sequence creation form */}
          {!isAlreadyEnrolled && hasEmail && isCreatingSequence && (
            <div className="space-y-4">
              <div>
                <label className="text-sm font-medium text-primary">Sequence Name</label>
                <Input
                  value={sequenceName}
                  onChange={(e) => setSequenceName(e.target.value)}
                  placeholder="e.g., Initial Outreach"
                  className="mt-1"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-3">
                  <label className="text-sm font-medium text-primary">Steps</label>
                  <span className="text-xs text-muted">
                    {steps.length} step{steps.length !== 1 ? 's' : ''} · {totalDays} days total
                  </span>
                </div>

                <div className="space-y-2 max-h-48 overflow-y-auto">
                  {steps.map((step, index) => (
                    <div
                      key={index}
                      className="flex items-center gap-2 p-2 rounded-lg border border-border bg-surface"
                    >
                      <span className="w-5 h-5 rounded-full bg-accent/10 flex items-center justify-center text-xs font-medium text-accent shrink-0">
                        {index + 1}
                      </span>
                      <Input
                        value={step.description}
                        onChange={(e) => handleUpdateStep(index, 'description', e.target.value)}
                        placeholder="Step description..."
                        className="text-sm flex-1"
                      />
                      <div className="flex items-center gap-1 shrink-0">
                        <Input
                          type="number"
                          min={0}
                          value={step.delay_days}
                          onChange={(e) =>
                            handleUpdateStep(index, 'delay_days', parseInt(e.target.value) || 0)
                          }
                          className="w-14 text-sm text-center"
                        />
                        <span className="text-xs text-muted">days</span>
                      </div>
                      <button
                        onClick={() => handleRemoveStep(index)}
                        disabled={steps.length <= 1}
                        className="p-1 rounded hover:bg-elevated text-muted hover:text-error transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>

                {steps.length < MAX_STEPS && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleAddStep}
                    className="mt-2"
                  >
                    <Plus className="h-4 w-4 mr-1" />
                    Add Step
                  </Button>
                )}
              </div>

              {createError && (
                <p className="text-sm text-error">{createError}</p>
              )}

              <div className="flex justify-end gap-2 pt-4">
                <Button variant="ghost" onClick={() => setIsCreatingSequence(false)} disabled={isCreating}>
                  Back
                </Button>
                <Button onClick={handleCreateSequence} disabled={isCreating || !isCreateValid}>
                  {isCreating ? (
                    <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                  ) : null}
                  Create Sequence
                </Button>
              </div>
            </div>
          )}

          {/* Sequence found - show simple enrollment confirmation */}
          {!isAlreadyEnrolled && hasEmail && sequence && !isCreatingSequence && (
            <>
              <p className="text-sm text-secondary">
                Enroll this contact in the sequence. A personalized draft will be created automatically from your templates.
              </p>

              {/* Sequence info */}
              <div className="p-3 rounded-lg border border-accent/30 bg-accent/5">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-primary">{sequence.name}</span>
                  <span className="text-sm text-muted">{sequence.steps.length} steps</span>
                </div>
                <p className="text-xs text-secondary mt-1">
                  {sequence.steps.reduce((sum, s) => sum + s.delay_days, 0)} days total duration
                </p>
              </div>

              <p className="text-xs text-muted">
                Customize your default templates in Settings &gt; Templates.
              </p>

              <div className="flex justify-end gap-2 pt-4">
                <Button variant="ghost" onClick={onClose} disabled={isLoading}>
                  Cancel
                </Button>
                <Button
                  onClick={handleSubmit}
                  disabled={isLoading || !isValid}
                >
                  {isLoading ? (
                    <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                  ) : null}
                  Enroll Contact
                </Button>
              </div>
            </>
          )}

          {/* Footer for non-actionable states */}
          {(isAlreadyEnrolled || !hasEmail || sequenceError || (hasEmail && !sequence && !isCreatingSequence && !isSequenceLoading)) && (
            <div className="flex justify-end pt-4">
              <Button variant="ghost" onClick={onClose}>
                Close
              </Button>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
