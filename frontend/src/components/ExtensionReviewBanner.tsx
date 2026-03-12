import { useState, useEffect } from 'react';
import { AlertTriangle, X, Download } from 'lucide-react';

const STATUS_URL = 'https://storage.googleapis.com/melting-io-content/extension/status.json';
const EXTENSION_ZIP_URL = 'https://storage.googleapis.com/melting-io-content/extension/melting-extension-latest.zip';

interface ExtensionStatus {
  is_active: boolean;
  version: string | null;
}

export function ExtensionReviewBanner() {
  const [status, setStatus] = useState<ExtensionStatus | null>(null);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    fetch(`${STATUS_URL}?t=${Date.now()}`)
      .then((r) => r.json())
      .then((data: ExtensionStatus) => setStatus(data))
      .catch(() => {});
  }, []);

  if (!status?.is_active || dismissed) return null;

  return (
    <div className="bg-warning/20 border-b border-warning/30 px-4 py-2.5 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <AlertTriangle className="w-4 h-4 text-warning flex-shrink-0" />
        <p className="text-sm text-foreground truncate">
          Extension <strong>{status.version}</strong> is pending Web Store review.{' '}
          <a
            href={EXTENSION_ZIP_URL}
            className="text-primary hover:underline inline-flex items-center gap-1"
          >
            <Download className="w-3.5 h-3.5" /> Download latest
          </a>
        </p>
      </div>
      <button
        onClick={() => setDismissed(true)}
        className="text-muted-foreground hover:text-foreground flex-shrink-0"
      >
        <X className="w-4 h-4" />
      </button>
    </div>
  );
}
