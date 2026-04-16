import { type ReactNode, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { ChevronDown, ChevronUp, type LucideIcon } from 'lucide-react';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { cn } from '@/lib/utils';

interface EntityListCardProps<T> {
  label: string;
  items: T[];
  icon: LucideIcon;
  renderCompact: (item: T) => string;
  renderExpanded: (item: T, index: number) => ReactNode;
}

export function EntityListCard<T>({
  label,
  items,
  icon: Icon,
  renderCompact,
  renderExpanded,
}: EntityListCardProps<T>) {
  const [isExpanded, setIsExpanded] = useState(false);

  const compactItems = items.slice(0, 3);

  return (
    <Card className="overflow-hidden">
      <CardHeader
        className="flex flex-row items-center justify-between p-4 cursor-pointer select-none hover:bg-elevated/30 transition-colors"
        onClick={() => setIsExpanded((prev) => !prev)}
      >
        <div className="flex items-center gap-2">
          <Icon className="h-4 w-4 text-muted-foreground shrink-0" />
          <span className="text-sm font-medium">{label}</span>
          <span className="inline-flex items-center rounded-full bg-elevated px-2 py-0.5 text-xs text-muted-foreground">
            {items.length}
          </span>
        </div>
        {isExpanded ? (
          <ChevronUp className="h-4 w-4 text-muted-foreground" />
        ) : (
          <ChevronDown className="h-4 w-4 text-muted-foreground" />
        )}
      </CardHeader>

      <AnimatePresence initial={false}>
        {!isExpanded ? (
          <motion.div
            key="compact"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
          >
            <CardContent className="px-4 pb-4 pt-0">
              <ul className="space-y-1">
                {compactItems.map((item, i) => (
                  <li key={i} className="text-sm text-muted-foreground truncate">
                    {renderCompact(item)}
                  </li>
                ))}
                {items.length > 3 && (
                  <li className="text-xs text-muted-foreground/60">
                    +{items.length - 3} more
                  </li>
                )}
              </ul>
            </CardContent>
          </motion.div>
        ) : (
          <motion.div
            key="expanded"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: 'easeInOut' }}
            className="overflow-hidden"
          >
            <CardContent className="px-4 pb-4 pt-0">
              <ul className="space-y-3">
                {items.map((item, i) => (
                  <li key={i} className={cn(i > 0 && 'border-t border-border pt-3')}>
                    {renderExpanded(item, i)}
                  </li>
                ))}
              </ul>
            </CardContent>
          </motion.div>
        )}
      </AnimatePresence>
    </Card>
  );
}
