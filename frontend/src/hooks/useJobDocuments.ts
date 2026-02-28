import { useState, useCallback, useRef, useEffect } from 'react';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import { API_ENDPOINTS } from '@/lib/constants';

interface DocumentInfo {
  url: string;
  filename: string;
}

function parseFilename(response: Response, fallback: string): string {
  const disposition = response.headers.get('Content-Disposition');
  if (disposition) {
    const match = disposition.match(/filename="?([^";\n]+)"?/);
    if (match?.[1]) return match[1];
  }
  return fallback;
}

/**
 * Fetches PDF documents for a job (tailored resume + cover letter).
 *
 * Uses raw fetch instead of useAuthenticatedFetch because PDF endpoints
 * return binary blobs, not JSON. Auth handling (401 logout, 429 toast)
 * is replicated here to stay consistent with the shared auth pattern.
 */
export function useJobDocuments(jobId: string | undefined) {
  const [resume, setResume] = useState<DocumentInfo | null>(null);
  const [coverLetter, setCoverLetter] = useState<DocumentInfo | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { logout } = useAuth();
  const { toast } = useToast();
  const blobUrlsRef = useRef<string[]>([]);

  const revokeBlobUrls = useCallback(() => {
    for (const url of blobUrlsRef.current) {
      URL.revokeObjectURL(url);
    }
    blobUrlsRef.current = [];
  }, []);

  useEffect(() => {
    return revokeBlobUrls;
  }, [revokeBlobUrls]);

  const fetchPdfBlob = useCallback(async (url: string, fallbackFilename: string): Promise<DocumentInfo | null> => {
    const response = await fetch(url, { credentials: 'include' });

    if (response.status === 401) {
      await logout();
      return null;
    }

    if (response.status === 429) {
      toast({ title: 'Too many requests', description: 'Please wait a moment before trying again.', variant: 'error' });
      return null;
    }

    if (!response.ok) return null;

    const blob = await response.blob();
    const blobUrl = URL.createObjectURL(blob);
    blobUrlsRef.current.push(blobUrl);

    const filename = parseFilename(response, fallbackFilename);
    return { url: blobUrl, filename };
  }, [logout, toast]);

  const fetchDocuments = useCallback(async () => {
    if (!jobId) return;

    revokeBlobUrls();
    setIsLoading(true);
    setError(null);

    const [resumeResult, coverLetterResult] = await Promise.allSettled([
      fetchPdfBlob(API_ENDPOINTS.TRACKING_JOBS.DOCUMENT_RESUME(jobId), 'Resume.pdf'),
      fetchPdfBlob(API_ENDPOINTS.TRACKING_JOBS.DOCUMENT_COVER_LETTER(jobId), 'Cover_Letter.pdf'),
    ]);

    const resumeDoc = resumeResult.status === 'fulfilled' ? resumeResult.value : null;
    const coverLetterDoc = coverLetterResult.status === 'fulfilled' ? coverLetterResult.value : null;

    setResume(resumeDoc);
    setCoverLetter(coverLetterDoc);

    if (resumeResult.status === 'rejected' || coverLetterResult.status === 'rejected') {
      setError('Failed to load one or more documents');
    }

    setIsLoading(false);
  }, [jobId, fetchPdfBlob, revokeBlobUrls]);

  return { resume, coverLetter, isLoading, error, fetch: fetchDocuments };
}
