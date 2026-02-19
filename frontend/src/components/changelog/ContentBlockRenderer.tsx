/**
 * Renders changelog content blocks (text, image, video, etc.)
 */

import type { ReactNode } from 'react';
import ReactMarkdown from 'react-markdown';
import { Lightbulb, Info, AlertTriangle, CheckCircle, Play } from 'lucide-react';
import { cn } from '@/lib/utils';
import type { ContentBlock } from '@/lib/content';
import { getContentAssetUrl } from '@/lib/content';

interface ContentBlockRendererProps {
  block: ContentBlock;
}

export function ContentBlockRenderer({ block }: ContentBlockRendererProps) {
  switch (block.type) {
    case 'text':
      return <TextBlockRenderer body={block.body} />;
    case 'image':
      return <ImageBlockRenderer src={block.src} alt={block.alt} caption={block.caption} />;
    case 'before-after':
      return <BeforeAfterBlockRenderer before={block.before} after={block.after} />;
    case 'video':
      return (
        <VideoBlockRenderer
          src={block.src}
          thumbnail={block.thumbnail}
          duration={block.duration}
        />
      );
    case 'tip':
      return <TipBlockRenderer body={block.body} />;
    case 'steps':
      return <StepsBlockRenderer title={block.title} items={block.items} />;
    case 'code':
      return <CodeBlockRenderer language={block.language} body={block.body} />;
    case 'callout':
      return <CalloutBlockRenderer body={block.body} variant={block.variant} />;
    default:
      return null;
  }
}

// =============================================================================
// Text Block
// =============================================================================

function TextBlockRenderer({ body }: { body: string }) {
  return (
    <div className="prose prose-invert max-w-none">
      <ReactMarkdown
        components={{
          p: ({ children }: { children?: ReactNode }) => (
            <p className="text-foreground/80 text-base mb-4 leading-relaxed">{children}</p>
          ),
          strong: ({ children }: { children?: ReactNode }) => (
            <strong className="font-semibold text-foreground">{children}</strong>
          ),
          em: ({ children }: { children?: ReactNode }) => <em className="italic">{children}</em>,
          a: ({ href, children }: { href?: string; children?: ReactNode }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent hover:underline"
            >
              {children}
            </a>
          ),
          ul: ({ children }: { children?: ReactNode }) => (
            <ul className="list-disc list-inside space-y-1 mb-4 text-foreground/80">{children}</ul>
          ),
          ol: ({ children }: { children?: ReactNode }) => (
            <ol className="list-decimal list-inside space-y-1 mb-4 text-foreground/80">{children}</ol>
          ),
          li: ({ children }: { children?: ReactNode }) => <li className="text-foreground/80">{children}</li>,
          code: ({ children }: { children?: ReactNode }) => (
            <code className="px-1.5 py-0.5 rounded bg-elevated text-accent text-sm font-mono">
              {children}
            </code>
          ),
        }}
      >
        {body}
      </ReactMarkdown>
    </div>
  );
}

// =============================================================================
// Image Block
// =============================================================================

function ImageBlockRenderer({
  src,
  alt,
  caption,
}: {
  src: string;
  alt: string;
  caption?: string;
}) {
  return (
    <figure className="my-4">
      <img
        src={getContentAssetUrl(src)}
        alt={alt}
        className="rounded-lg border border-border w-full"
      />
      {caption && (
        <figcaption className="mt-2 text-sm text-muted-foreground text-center">{caption}</figcaption>
      )}
    </figure>
  );
}

// =============================================================================
// Before/After Block
// =============================================================================

function BeforeAfterBlockRenderer({
  before,
  after,
}: {
  before: { src: string; label: string };
  after: { src: string; label: string };
}) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 my-4">
      <div>
        <p className="text-sm font-medium text-muted-foreground mb-2">{before.label}</p>
        <img
          src={getContentAssetUrl(before.src)}
          alt={before.label}
          className="rounded-lg border border-border w-full"
        />
      </div>
      <div>
        <p className="text-sm font-medium text-muted-foreground mb-2">{after.label}</p>
        <img
          src={getContentAssetUrl(after.src)}
          alt={after.label}
          className="rounded-lg border border-border w-full"
        />
      </div>
    </div>
  );
}

// =============================================================================
// Video Block
// =============================================================================

function VideoBlockRenderer({
  src,
  thumbnail,
  duration,
}: {
  src: string;
  thumbnail: string;
  duration: string;
}) {
  return (
    <div className="my-4 relative group">
      <div className="relative rounded-lg overflow-hidden border border-border">
        <video
          src={getContentAssetUrl(src)}
          poster={getContentAssetUrl(thumbnail)}
          controls
          className="w-full"
        >
          Your browser does not support the video tag.
        </video>
        <div className="absolute bottom-2 right-2 bg-background/80 px-2 py-1 rounded text-xs text-muted-foreground flex items-center gap-1">
          <Play className="h-3 w-3" />
          {duration}
        </div>
      </div>
    </div>
  );
}

// =============================================================================
// Tip Block
// =============================================================================

function TipBlockRenderer({ body }: { body: string }) {
  return (
    <div className="my-4 flex gap-3 p-4 rounded-lg bg-accent/10 border border-accent/20">
      <Lightbulb className="h-5 w-5 text-accent flex-shrink-0 mt-0.5" />
      <div className="text-sm text-foreground/90">
        <ReactMarkdown
          components={{
            p: ({ children }: { children?: ReactNode }) => <p className="mb-0">{children}</p>,
            code: ({ children }: { children?: ReactNode }) => (
              <code className="px-1 py-0.5 rounded bg-elevated text-accent text-xs font-mono">
                {children}
              </code>
            ),
          }}
        >
          {body}
        </ReactMarkdown>
      </div>
    </div>
  );
}

// =============================================================================
// Steps Block
// =============================================================================

function StepsBlockRenderer({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="my-4 p-4 rounded-lg bg-elevated border border-border">
      <h4 className="text-sm font-semibold text-foreground mb-3">{title}</h4>
      <ol className="space-y-2">
        {items.map((item, index) => (
          <li key={index} className="flex gap-3">
            <span className="flex-shrink-0 w-6 h-6 rounded-full bg-accent/20 text-accent text-xs font-medium flex items-center justify-center">
              {index + 1}
            </span>
            <span className="text-sm text-foreground/80 pt-0.5">{item}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

// =============================================================================
// Code Block
// =============================================================================

function CodeBlockRenderer({ language, body }: { language: string; body: string }) {
  return (
    <div className="my-4">
      <div className="flex items-center justify-between px-4 py-2 bg-elevated rounded-t-lg border border-border border-b-0">
        <span className="text-xs text-muted-foreground font-mono">{language}</span>
      </div>
      <pre className="p-4 bg-background rounded-b-lg border border-border overflow-x-auto">
        <code className="text-sm font-mono text-foreground/90">{body}</code>
      </pre>
    </div>
  );
}

// =============================================================================
// Callout Block
// =============================================================================

function CalloutBlockRenderer({
  body,
  variant,
}: {
  body: string;
  variant: 'info' | 'warning' | 'success';
}) {
  const variantStyles = {
    info: {
      bg: 'bg-blue-500/10',
      border: 'border-blue-500/20',
      icon: <Info className="h-5 w-5 text-blue-400" />,
    },
    warning: {
      bg: 'bg-warning/10',
      border: 'border-warning/20',
      icon: <AlertTriangle className="h-5 w-5 text-warning" />,
    },
    success: {
      bg: 'bg-success/10',
      border: 'border-success/20',
      icon: <CheckCircle className="h-5 w-5 text-success" />,
    },
  };

  const styles = variantStyles[variant];

  return (
    <div className={cn('my-4 flex gap-3 p-4 rounded-lg border', styles.bg, styles.border)}>
      <div className="flex-shrink-0 mt-0.5">{styles.icon}</div>
      <div className="text-sm text-foreground/90">
        <ReactMarkdown
          components={{
            p: ({ children }: { children?: ReactNode }) => <p className="mb-0">{children}</p>,
          }}
        >
          {body}
        </ReactMarkdown>
      </div>
    </div>
  );
}
