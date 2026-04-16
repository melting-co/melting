import { motion, type Variants } from 'framer-motion';
import { CanvasCard } from './CanvasCard';

interface CardGridProps {
  cardIds: string[];
  sessionId: string;
}

const containerVariants: Variants = {
  hidden: {},
  show: {
    transition: {
      staggerChildren: 0.06,
    },
  },
};

const cardVariants: Variants = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { duration: 0.2, ease: [0.25, 0.1, 0.25, 1] } },
};

export function CardGrid({ cardIds, sessionId }: CardGridProps) {
  if (cardIds.length === 0) return null;

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="show"
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))',
        gap: '1rem',
      }}
    >
      {cardIds.map((cardId) => (
        <motion.div key={cardId} variants={cardVariants}>
          <CanvasCard cardId={cardId} sessionId={sessionId} />
        </motion.div>
      ))}
    </motion.div>
  );
}
