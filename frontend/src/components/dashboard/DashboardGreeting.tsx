import { motion } from 'framer-motion';

interface DashboardGreetingProps {
  firstName?: string;
}

function getTimeOfDayGreeting(): { text: string; emoji: string } {
  const hour = new Date().getHours();
  if (hour < 12) return { text: 'Good morning', emoji: '☀️' };
  if (hour < 18) return { text: 'Good afternoon', emoji: '🌤️' };
  return { text: 'Good evening', emoji: '🌙' };
}

export function DashboardGreeting({ firstName }: DashboardGreetingProps) {
  const { text, emoji } = getTimeOfDayGreeting();
  const name = firstName ? `, ${firstName}` : '';

  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      className="mb-8"
    >
      <h1 className="text-2xl font-bold text-foreground">
        {text}{name} {emoji}
      </h1>
      <p className="text-sm text-muted-foreground mt-1">
        Here's what's happening in your job search today.
      </p>
    </motion.div>
  );
}
