import { useState } from 'react';
import { FileText, Plus, Edit3, Trash2, Loader2 } from 'lucide-react';
import { Button, Textarea } from '@/components/ui';
import type { ContactNote } from '@/types';

interface NotesTabProps {
  notes: ContactNote[];
  onAddNote?: (content: string) => Promise<boolean>;
  onUpdateNote?: (noteId: string, content: string) => Promise<boolean>;
  onDeleteNote?: (noteId: string) => Promise<boolean>;
  isSaving?: boolean;
}

function formatDate(dateStr: string): string {
  const date = new Date(dateStr);
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function NotesTab({
  notes,
  onAddNote,
  onUpdateNote,
  onDeleteNote,
  isSaving,
}: NotesTabProps) {
  const [isAdding, setIsAdding] = useState(false);
  const [newNoteContent, setNewNoteContent] = useState('');
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [editContent, setEditContent] = useState('');

  const handleAddNote = async () => {
    if (!onAddNote || !newNoteContent.trim()) return;
    const success = await onAddNote(newNoteContent);
    if (success) {
      setNewNoteContent('');
      setIsAdding(false);
    }
  };

  const handleUpdateNote = async (noteId: string) => {
    if (!onUpdateNote || !editContent.trim()) return;
    const success = await onUpdateNote(noteId, editContent);
    if (success) {
      setEditingNoteId(null);
      setEditContent('');
    }
  };

  const startEditing = (note: ContactNote) => {
    setEditingNoteId(note.id);
    setEditContent(note.content);
  };

  if (notes.length === 0 && !isAdding) {
    return (
      <div className="text-center py-12">
        <FileText className="h-12 w-12 text-muted mx-auto mb-4" />
        <h3 className="text-lg font-medium text-primary mb-2">No notes yet</h3>
        <p className="text-secondary text-sm mb-4">
          Add notes to keep track of important information about this contact.
        </p>
        {onAddNote && (
          <Button onClick={() => setIsAdding(true)}>
            <Plus className="h-4 w-4 mr-1" />
            Add Note
          </Button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-primary">Notes</h3>
        {onAddNote && !isAdding && (
          <Button size="sm" variant="ghost" onClick={() => setIsAdding(true)}>
            <Plus className="h-4 w-4 mr-1" />
            Add Note
          </Button>
        )}
      </div>

      {/* Add Note Form */}
      {isAdding && (
        <div className="bg-surface rounded-lg border border-accent/50 p-4">
          <Textarea
            value={newNoteContent}
            onChange={(e) => setNewNoteContent(e.target.value)}
            placeholder="Write your note..."
            rows={4}
            autoFocus
          />
          <div className="flex items-center justify-end gap-2 mt-3">
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setIsAdding(false);
                setNewNoteContent('');
              }}
              disabled={isSaving}
            >
              Cancel
            </Button>
            <Button
              size="sm"
              onClick={handleAddNote}
              disabled={isSaving || !newNoteContent.trim()}
            >
              {isSaving ? (
                <Loader2 className="h-4 w-4 mr-1 animate-spin" />
              ) : null}
              Save Note
            </Button>
          </div>
        </div>
      )}

      {/* Notes List */}
      <div className="space-y-3">
        {notes.map((note) => (
          <div
            key={note.id}
            className="bg-surface rounded-lg border border-border"
          >
            <div className="flex items-center justify-between p-4 pb-2">
              <span className="text-xs text-muted">{formatDate(note.created_at)}</span>
              {(onUpdateNote || onDeleteNote) && editingNoteId !== note.id && (
                <div className="flex items-center gap-1">
                  {onUpdateNote && (
                    <button
                      onClick={() => startEditing(note)}
                      className="p-1 rounded hover:bg-elevated text-muted hover:text-secondary transition-colors"
                    >
                      <Edit3 className="h-4 w-4" />
                    </button>
                  )}
                  {onDeleteNote && (
                    <button
                      onClick={() => onDeleteNote(note.id)}
                      className="p-1 rounded hover:bg-elevated text-muted hover:text-error transition-colors"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              )}
            </div>

            {editingNoteId === note.id ? (
              <div className="px-4 pb-4">
                <Textarea
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                  rows={4}
                  autoFocus
                />
                <div className="flex items-center justify-end gap-2 mt-3">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      setEditingNoteId(null);
                      setEditContent('');
                    }}
                    disabled={isSaving}
                  >
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => handleUpdateNote(note.id)}
                    disabled={isSaving || !editContent.trim()}
                  >
                    {isSaving ? (
                      <Loader2 className="h-4 w-4 mr-1 animate-spin" />
                    ) : null}
                    Save
                  </Button>
                </div>
              </div>
            ) : (
              <div className="px-4 pb-4">
                <p className="text-sm text-primary whitespace-pre-wrap">{note.content}</p>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
