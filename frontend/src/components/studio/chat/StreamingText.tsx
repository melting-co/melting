import { useEffect, useRef } from 'react';
import { useAgentSession } from '@/contexts/AgentSessionContext';

interface StreamingTextProps {
  sessionId: string;
}

export function StreamingText({ sessionId }: StreamingTextProps) {
  const { streamingTextRef } = useAgentSession();
  const spanRef = useRef<HTMLSpanElement>(null);
  const rafRef = useRef<number | null>(null);
  const lastTextRef = useRef<string>('');

  useEffect(() => {
    const update = () => {
      const text = streamingTextRef.current[sessionId] ?? '';
      if (text !== lastTextRef.current && spanRef.current) {
        spanRef.current.textContent = text;
        lastTextRef.current = text;
      }
      rafRef.current = requestAnimationFrame(update);
    };

    rafRef.current = requestAnimationFrame(update);

    return () => {
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
      }
    };
  }, [sessionId, streamingTextRef]);

  return (
    <span className="whitespace-pre-wrap break-words">
      <span ref={spanRef} />
      <span className="ml-0.5 inline-block h-[1em] w-0.5 animate-pulse bg-foreground align-middle" />
    </span>
  );
}
