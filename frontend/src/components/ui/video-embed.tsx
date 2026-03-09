/**
 * Descript video embed component
 */

import { cn } from '@/lib/utils';

interface VideoEmbedProps {
  /** Descript video ID (from share URL) */
  videoId: string;
  /** Optional title for accessibility */
  title?: string;
  /** Aspect ratio - default 16:9 */
  aspectRatio?: '16:9' | '4:3';
  /** Additional className */
  className?: string;
}

export function VideoEmbed({
  videoId,
  title = 'Video',
  aspectRatio = '16:9',
  className,
}: VideoEmbedProps) {
  const aspectClasses = {
    '16:9': 'aspect-video',
    '4:3': 'aspect-[4/3]',
  };

  return (
    <div
      className={cn(
        'relative w-full overflow-hidden rounded-xl border border-border bg-card/40',
        aspectClasses[aspectRatio],
        className
      )}
    >
      <iframe
        src={`https://share.descript.com/embed/${videoId}`}
        title={title}
        className="absolute inset-0 w-full h-full"
        frameBorder="0"
        allowFullScreen
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
      />
    </div>
  );
}
