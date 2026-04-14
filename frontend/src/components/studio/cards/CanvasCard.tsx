import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { useAgentSession } from '@/contexts/AgentSessionContext';
import { getToolConfig } from '@/components/studio/toolRegistry';
import type { CanvasCardData } from '@/types/studio';
import { JobResultCard } from './JobResultCard';
import { CompanyResultCard } from './CompanyResultCard';
import { ContactResultCard } from './ContactResultCard';
import { SignalResultCard } from './SignalResultCard';
import { TaskResultCard } from './TaskResultCard';

// =============================================================================
// Data parsing
// =============================================================================

function parseItems(raw: unknown): unknown[] {
  if (Array.isArray(raw)) return raw;
  if (raw && typeof raw === 'object') {
    const obj = raw as Record<string, unknown>;
    if (Array.isArray(obj.items)) return obj.items;
    if (Array.isArray(obj.results)) return obj.results;
    if (Array.isArray(obj.data)) return obj.data;
  }
  return [];
}

// =============================================================================
// Card renderer
// =============================================================================

function renderCardContent(cardData: CanvasCardData) {
  const config = getToolConfig(cardData.toolName);
  const component = config?.component;
  const label = cardData.label;
  const items = parseItems(cardData.data);

  switch (component) {
    case 'JobResultCard':
      return <JobResultCard label={label} items={items as Parameters<typeof JobResultCard>[0]['items']} />;
    case 'CompanyResultCard':
      return <CompanyResultCard label={label} items={items as Parameters<typeof CompanyResultCard>[0]['items']} />;
    case 'ContactResultCard':
      return <ContactResultCard label={label} items={items as Parameters<typeof ContactResultCard>[0]['items']} />;
    case 'SignalResultCard':
      return <SignalResultCard label={label} items={items as Parameters<typeof SignalResultCard>[0]['items']} />;
    case 'TaskResultCard':
      return <TaskResultCard label={label} items={items as Parameters<typeof TaskResultCard>[0]['items']} />;
    default:
      return null;
  }
}

// =============================================================================
// Loading skeleton
// =============================================================================

function LoadingSkeleton({ label }: { label?: string }) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center gap-2 p-4">
        <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
        <span className="text-sm font-medium text-muted-foreground">
          {label ?? 'Loading...'}
        </span>
      </CardHeader>
      <CardContent className="px-4 pb-4 pt-0 space-y-2">
        <div className="h-3 rounded bg-elevated/50 animate-pulse w-3/4" />
        <div className="h-3 rounded bg-elevated/50 animate-pulse w-1/2" />
        <div className="h-3 rounded bg-elevated/50 animate-pulse w-2/3" />
      </CardContent>
    </Card>
  );
}

// =============================================================================
// CanvasCard
// =============================================================================

interface CanvasCardProps {
  cardId: string;
  sessionId: string;
}

export function CanvasCard({ cardId }: CanvasCardProps) {
  const { cardDataCallbacksRef } = useAgentSession();
  const [cardData, setCardData] = useState<CanvasCardData | null>(null);

  useEffect(() => {
    cardDataCallbacksRef.current[cardId] = (data: CanvasCardData) => {
      setCardData(data);
    };

    return () => {
      delete cardDataCallbacksRef.current[cardId];
    };
  }, [cardId, cardDataCallbacksRef]);

  if (!cardData || cardData.isLoading) {
    return <LoadingSkeleton label={cardData?.label} />;
  }

  const content = renderCardContent(cardData);
  if (!content) {
    return null;
  }

  return content;
}
