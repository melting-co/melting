import { useEffect } from 'react';
import { Download, FileText, ChevronDown, ChevronUp, Loader2 } from 'lucide-react';
import { useState } from 'react';
import { Dialog, DialogHeader, DialogTitle, DialogDescription, DialogContent } from '@/components/ui/dialog';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useApplicationSnapshot } from '@/hooks';
import { COLUMN_COLORS, COLUMN_LABELS } from './KanbanComponents';
import type { JobTrackingStatus } from '@/types';

interface ApplicationSnapshotModalProps {
  jobId: string;
  open: boolean;
  onClose: () => void;
}

export function ApplicationSnapshotModal({ jobId, open, onClose }: ApplicationSnapshotModalProps) {
  const { snapshot, isLoading, error, fetch: fetchSnapshot } = useApplicationSnapshot(jobId);
  const [coverLetterExpanded, setCoverLetterExpanded] = useState(false);

  useEffect(() => {
    if (open && jobId) {
      fetchSnapshot();
    }
  }, [open, jobId, fetchSnapshot]);

  return (
    <Dialog open={open} onClose={onClose} position="right">
      <DialogHeader onClose={onClose}>
        <DialogTitle>Application Snapshot</DialogTitle>
        {snapshot && (
          <DialogDescription>
            {snapshot.job_title} at {snapshot.company_name}
          </DialogDescription>
        )}
      </DialogHeader>

      <DialogContent>
        {isLoading && (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="w-5 h-5 animate-spin text-muted-foreground" />
          </div>
        )}

        {error && (
          <div className="rounded-lg bg-destructive/10 border border-destructive/20 p-4">
            <p className="text-sm text-destructive">{error}</p>
          </div>
        )}

        {snapshot && !isLoading && (
          <div className="space-y-6">
            <div className="flex items-center gap-3">
              <Badge className={COLUMN_COLORS[snapshot.status as JobTrackingStatus]}>
                {COLUMN_LABELS[snapshot.status as JobTrackingStatus] ?? snapshot.status}
              </Badge>
              {snapshot.submitted_at && (
                <span className="text-xs text-muted-foreground">
                  Submitted {new Date(snapshot.submitted_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
                </span>
              )}
            </div>

            <DocumentsSection snapshot={snapshot} coverLetterExpanded={coverLetterExpanded} onToggleCoverLetter={() => setCoverLetterExpanded(!coverLetterExpanded)} />

            <FieldsSection fields={snapshot.fields} />
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function DocumentsSection({ snapshot, coverLetterExpanded, onToggleCoverLetter }: {
  snapshot: NonNullable<ReturnType<typeof useApplicationSnapshot>['snapshot']>;
  coverLetterExpanded: boolean;
  onToggleCoverLetter: () => void;
}) {
  const { resume, cover_letter } = snapshot.documents;
  if (!resume && !cover_letter) return null;

  return (
    <div>
      <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-3">Documents</h4>
      <div className="space-y-2">
        {resume && (
          <a href={resume.download_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-3 p-3 rounded-lg bg-secondary/50 hover:bg-secondary transition-colors">
            <FileText className="w-4 h-4 text-primary shrink-0" />
            <span className="text-sm text-foreground flex-1 truncate">{resume.file_name}</span>
            <Download className="w-3.5 h-3.5 text-muted-foreground" />
          </a>
        )}
        {cover_letter && (
          <div className="rounded-lg bg-secondary/50">
            <div className="flex items-center gap-3 p-3">
              <FileText className="w-4 h-4 text-primary shrink-0" />
              <span className="text-sm text-foreground flex-1 truncate">{cover_letter.file_name ?? 'Cover Letter'}</span>
              <div className="flex items-center gap-1">
                {cover_letter.download_url && (
                  <a href={cover_letter.download_url} target="_blank" rel="noopener noreferrer">
                    <Button size="sm" variant="ghost" className="h-7 w-7 p-0">
                      <Download className="w-3.5 h-3.5" />
                    </Button>
                  </a>
                )}
                {cover_letter.text && (
                  <Button size="sm" variant="ghost" className="h-7 w-7 p-0" onClick={onToggleCoverLetter}>
                    {coverLetterExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </Button>
                )}
              </div>
            </div>
            {coverLetterExpanded && cover_letter.text && (
              <div className="px-3 pb-3 border-t border-border/50 pt-3">
                <div className="text-sm text-secondary-foreground leading-relaxed whitespace-pre-wrap max-h-64 overflow-y-auto">
                  {cover_letter.text}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function FieldsSection({ fields }: { fields: { label: string | null; value: string | null; type: string | null; file_key: string | null }[] }) {
  const displayFields = fields.filter(f => f.label && f.value && !f.file_key);
  if (displayFields.length === 0) return null;

  return (
    <div>
      <h4 className="text-[10px] font-semibold tracking-widest text-muted-foreground uppercase mb-3">Form Answers</h4>
      <div className="space-y-3">
        {displayFields.map((field, i) => (
          <div key={i}>
            <p className="text-xs text-muted-foreground mb-0.5">{field.label}</p>
            <p className="text-sm text-foreground">{field.value}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
