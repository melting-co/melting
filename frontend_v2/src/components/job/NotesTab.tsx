import { useState, useEffect } from 'react';
import { FileText, Loader2 } from 'lucide-react';
import { Button, Textarea } from '@/components/ui';

interface NotesTabProps {
  notes: string;
  onSave: (notes: string) => Promise<boolean>;
  isSaving: boolean;
}

export function NotesTab({ notes: initialNotes, onSave, isSaving }: NotesTabProps) {
  const [notes, setNotes] = useState(initialNotes);
  const [hasChanges, setHasChanges] = useState(false);

  // Sync with prop changes
  useEffect(() => {
    setNotes(initialNotes);
    setHasChanges(false);
  }, [initialNotes]);

  const handleChange = (value: string) => {
    setNotes(value);
    setHasChanges(value !== initialNotes);
  };

  const handleSave = async () => {
    const success = await onSave(notes);
    if (success) {
      setHasChanges(false);
    }
  };

  const handleCancel = () => {
    setNotes(initialNotes);
    setHasChanges(false);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-muted" />
          <h3 className="text-sm font-medium text-primary">Your Notes</h3>
        </div>
        {hasChanges && (
          <span className="text-xs text-muted">Unsaved changes</span>
        )}
      </div>

      <Textarea
        value={notes}
        onChange={(e) => handleChange(e.target.value)}
        placeholder="Add notes about this job application...

Examples:
- Key points from the job description
- Questions to ask in interviews
- Reasons you're interested in this role
- Follow-up reminders"
        rows={12}
        className="font-mono text-sm"
      />

      {hasChanges && (
        <div className="flex items-center justify-end gap-2">
          <Button variant="ghost" size="sm" onClick={handleCancel} disabled={isSaving}>
            Cancel
          </Button>
          <Button size="sm" onClick={handleSave} disabled={isSaving}>
            {isSaving ? (
              <>
                <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />
                Saving...
              </>
            ) : (
              'Save Notes'
            )}
          </Button>
        </div>
      )}

      {!notes && !hasChanges && (
        <p className="text-sm text-muted text-center py-4">
          No notes yet. Start typing above to add notes.
        </p>
      )}
    </div>
  );
}
