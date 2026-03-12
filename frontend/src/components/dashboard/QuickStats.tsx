import { motion } from 'framer-motion';
import { Briefcase, Users, FileEdit, TrendingUp, LucideIcon } from 'lucide-react';

interface QuickStatsProps {
  activeJobs: number;
  contacts: number;
  draftsReady: number;
  signalsToday: number;
}

interface StatConfig {
  key: keyof QuickStatsProps;
  icon: LucideIcon;
  label: string;
  color: string;
  bgColor: string;
}

const statConfigs: StatConfig[] = [
  { key: 'activeJobs', icon: Briefcase, label: 'Active Jobs', color: 'text-accent', bgColor: 'bg-accent/20' },
  { key: 'contacts', icon: Users, label: 'Contacts', color: 'text-emerald-600', bgColor: 'bg-emerald-500/20' },
  { key: 'draftsReady', icon: FileEdit, label: 'Drafts Ready', color: 'text-amber-600', bgColor: 'bg-amber-500/20' },
  { key: 'signalsToday', icon: TrendingUp, label: 'News Today', color: 'text-violet-600', bgColor: 'bg-violet-500/20' },
];

export function QuickStats(props: QuickStatsProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.05 }}
      className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6"
    >
      {statConfigs.map((stat, index) => {
        const Icon = stat.icon;
        const value = props[stat.key];

        return (
          <motion.div
            key={stat.key}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.05 + index * 0.03 }}
            className="glass-card p-4 flex items-center gap-3 hover:border-accent/20 transition-colors"
          >
            <div className={`w-9 h-9 rounded-lg ${stat.bgColor} flex items-center justify-center`}>
              <Icon className={`w-4 h-4 ${stat.color}`} />
            </div>
            <div>
              <p className="text-xl font-bold text-foreground">{value}</p>
              <p className="text-xs text-muted-foreground">{stat.label}</p>
            </div>
          </motion.div>
        );
      })}
    </motion.div>
  );
}
