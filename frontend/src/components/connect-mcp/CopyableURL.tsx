/**
 * CopyableURL
 *
 * Displays a URL with a copy-to-clipboard button. Used in ConnectMCPPage
 * and ConnectMCPStep for the MCP server URL.
 */

import { useState } from 'react';
import { Copy, Check } from 'lucide-react';

export interface CopyableURLProps {
  url: string;
  /** Heading label above the row (default: 'Your MCP Server URL') */
  label?: string;
  /** When provided, renders the label as an inline prefix inside the row — no heading above */
  inlineLabel?: string;
  /** Optional hint text below the heading */
  hint?: string;
  /** Optional className for the container */
  className?: string;
}

export function CopyableURL({ url, label, inlineLabel, hint, className }: CopyableURLProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      const el = document.createElement('textarea');
      el.value = url;
      document.body.appendChild(el);
      el.select();
      document.execCommand('copy');
      document.body.removeChild(el);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const copyButton = (
    <button
      type="button"
      onClick={handleCopy}
      className="flex-shrink-0 flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors px-2 py-1 rounded-md hover:bg-surface"
    >
      {copied ? (
        <>
          <Check className="h-3.5 w-3.5 text-success" />
          <span className="text-success">Copied</span>
        </>
      ) : (
        <>
          <Copy className="h-3.5 w-3.5" />
          <span>Copy</span>
        </>
      )}
    </button>
  );

  // Inline mode: label prefix inside the row, no heading above
  if (inlineLabel) {
    return (
      <div className={className}>
        <div className="flex items-center gap-2 px-4 py-3">
          <span className="text-xs text-muted-foreground w-8 shrink-0">{inlineLabel}</span>
          <code className="flex-1 text-sm text-foreground font-mono truncate">{url}</code>
          {copyButton}
        </div>
      </div>
    );
  }

  return (
    <div className={className}>
      <p className="text-sm font-medium text-foreground mb-1">
        {label ?? 'Your MCP Server URL'}
      </p>
      {hint && (
        <p className="text-xs text-muted-foreground mb-3">
          {hint}
        </p>
      )}
      <div className="flex items-center gap-2 bg-elevated border border-border rounded-lg px-4 py-3">
        <code className="flex-1 text-sm text-foreground font-mono truncate">{url}</code>
        {copyButton}
      </div>
    </div>
  );
}
