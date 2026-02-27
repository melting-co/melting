/**
 * UploadResumeStep
 *
 * First step in the onboarding flow. Allows the user to upload their resume
 * (drag-and-drop or file picker). Displays upload progress, validates
 * file type/size, and enables Next button when upload is complete.
 * Handles existing resume with replace option.
 */

import { useRef, useCallback, useState } from 'react';
import { FileText, Upload, Download, Loader2, AlertCircle, CheckCircle2 } from 'lucide-react';
import { Button } from '@/components/ui';
import { useOnboardingContext } from '../context';

// File validation constants (match useResume)
const ACCEPTED_TYPES = [
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
];
const ACCEPTED_EXTENSIONS = ['.pdf', '.docx'];
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10MB

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(dateStr?: string): string {
  if (!dateStr) return '';
  const date = new Date(dateStr);
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function validateFile(file: File): string | null {
  const ext = '.' + (file.name.split('.').pop()?.toLowerCase() ?? '');
  const hasValidType = ACCEPTED_TYPES.includes(file.type) || ACCEPTED_EXTENSIONS.includes(ext);
  if (!hasValidType) {
    return 'Please upload a PDF or DOCX file.';
  }
  if (file.size > MAX_FILE_SIZE_BYTES) {
    return 'File size must be less than 10MB.';
  }
  return null;
}


export function UploadResumeStep() {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const {
    resume,
    uploadResume,
    isResumeUploading,
    saveError,
    clearError,
    data,
    updateData,
  } = useOnboardingContext();

  const [replaceMode, setReplaceMode] = useState(false);
  const hasResume = !!resume || !!data.resume?.uploaded;
  const showResumeCard = hasResume && !replaceMode;
  const validationError = data.resume?.validationError;

  const handleFileSelect = useCallback(
    async (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (!file) return;

      updateData({
        resume: {
          uploaded: data.resume?.uploaded ?? false,
          fileName: data.resume?.fileName,
          progress: data.resume?.progress,
          validationError: undefined,
        },
      });
      const err = validateFile(file);
      if (err) {
        updateData({
          resume: {
            uploaded: false,
            fileName: undefined,
            progress: undefined,
            validationError: err,
          },
        });
        if (fileInputRef.current) fileInputRef.current.value = '';
        return;
      }

      clearError();
      setReplaceMode(false);
      await uploadResume(file);
      // Resume uploaded successfully - Next button will be enabled automatically
      if (fileInputRef.current) fileInputRef.current.value = '';
    },
    [uploadResume, clearError, updateData, data.resume]
  );

  const handleDrop = useCallback(
    async (e: React.DragEvent) => {
      e.preventDefault();
      const file = e.dataTransfer.files?.[0];
      if (!file) return;

      updateData({
        resume: {
          uploaded: data.resume?.uploaded ?? false,
          fileName: data.resume?.fileName,
          progress: data.resume?.progress,
          validationError: undefined,
        },
      });
      const err = validateFile(file);
      if (err) {
        updateData({
          resume: {
            uploaded: false,
            fileName: undefined,
            progress: undefined,
            validationError: err,
          },
        });
        return;
      }

      clearError();
      setReplaceMode(false);
      await uploadResume(file);
      // Resume uploaded successfully - Next button will be enabled automatically
    },
    [uploadResume, clearError, updateData, data.resume]
  );

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
  }, []);

  const handleReplaceClick = useCallback(() => {
    setReplaceMode(true);
    updateData({
      resume: { uploaded: false, fileName: undefined, progress: undefined, validationError: undefined },
    });
    clearError();
    fileInputRef.current?.click();
  }, [updateData, clearError]);

  return (
    <div data-step="upload_resume" className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-foreground mb-1">Upload your resume</h2>
        <p className="text-sm text-muted-foreground">
          Upload your resume to get started. You can fill in your profile details in the next step. PDF or DOCX, max 10MB.
        </p>
      </div>

      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        onChange={handleFileSelect}
        className="hidden"
        aria-hidden
      />

      {/* Upload / API errors */}
      {saveError && saveError.step === 'upload_resume' && (
        <div
          role="alert"
          className="flex items-start gap-3 p-4 rounded-lg bg-error/10 border border-error/20"
        >
          <AlertCircle className="h-5 w-5 text-error shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-medium text-error">{saveError.message}</p>
            <p className="text-xs text-muted-foreground mt-1">
              Try a different file or check your connection.
            </p>
          </div>
        </div>
      )}

      {/* Validation errors (file type/size) */}
      {validationError && (
        <div
          role="alert"
          className="flex items-start gap-3 p-4 rounded-lg bg-error/10 border border-error/20"
        >
          <AlertCircle className="h-5 w-5 text-error shrink-0 mt-0.5" />
          <p className="text-sm font-medium text-error">{validationError}</p>
        </div>
      )}

      {showResumeCard ? (
        /* Existing resume or just uploaded */
        <div className="space-y-4">
          <div className="flex items-center justify-between p-4 rounded-lg bg-elevated border border-border">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-accent/10 flex items-center justify-center">
                <FileText className="h-5 w-5 text-accent" />
              </div>
              <div>
                <p className="text-sm font-medium text-foreground">
                  {resume?.file_name ?? data.resume?.fileName ?? 'Resume'}
                </p>
                <p className="text-xs text-muted-foreground">
                  {resume
                    ? `${formatFileSize(resume.size_bytes)} • Uploaded ${formatDate(resume.uploaded_at)}`
                    : 'Uploaded'}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={handleReplaceClick}
                disabled={isResumeUploading}
                className="gap-1.5"
              >
                {isResumeUploading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <>
                    <Upload className="h-4 w-4" />
                    Replace
                  </>
                )}
              </Button>
              {resume?.download_url && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => window.open(resume.download_url, '_blank')}
                  className="gap-1.5"
                >
                  <Download className="h-4 w-4" />
                  Download
                </Button>
              )}
            </div>
          </div>

          {data.resume?.uploaded && (
            <div className="flex items-center gap-2 p-3 rounded-lg bg-primary/5 border border-primary/20 text-sm text-muted-foreground">
              <CheckCircle2 className="h-4 w-4 text-primary shrink-0" />
              <span>Resume uploaded. Click Next to review your profile.</span>
            </div>
          )}
        </div>
      ) : (
        /* Drop zone (no resume or replace mode) */
        <div className="space-y-4">
          {replaceMode && hasResume && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setReplaceMode(false)}
              className="text-muted-foreground"
            >
              Keep current resume
            </Button>
          )}
        <div
          role="button"
          tabIndex={0}
          onClick={() => !isResumeUploading && fileInputRef.current?.click()}
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onKeyDown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !isResumeUploading) {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
          className={`
            border-2 border-dashed rounded-xl p-10 text-center transition-all cursor-pointer
            focus:outline-none focus:ring-2 focus:ring-primary focus:ring-offset-2
            ${isResumeUploading
              ? 'border-accent/50 bg-accent/5 cursor-wait'
              : 'border-border hover:border-accent/50 hover:bg-accent/5'
            }
          `}
          aria-label="Upload resume (PDF or DOCX, max 10MB)"
        >
          {isResumeUploading ? (
            <div className="flex flex-col items-center gap-3">
              <Loader2 className="h-10 w-10 animate-spin text-accent" aria-hidden />
              <div>
                <p className="text-sm font-medium text-foreground">Uploading resume…</p>
                <p className="text-xs text-muted-foreground mt-1">
                  This may take a moment.
                </p>
              </div>
            </div>
          ) : (
            <>
              <Upload className="h-10 w-10 text-muted-foreground mx-auto mb-3" aria-hidden />
              <p className="text-sm font-medium text-foreground mb-1">
                Drop your resume here or click to browse
              </p>
              <p className="text-xs text-muted-foreground">
                PDF or DOCX, max 10MB
              </p>
            </>
          )}
        </div>
        </div>
      )}
    </div>
  );
}
