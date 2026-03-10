import { motion } from 'framer-motion';
import { Briefcase, TrendingUp, Calendar, Target, XCircle } from 'lucide-react';
import type { PipelineSummary } from '@/types';

interface PipelineStatsProps {
  stats: PipelineSummary | null;
  isLoading: boolean;
}

const statConfig = [
  { key: 'total', label: 'Total Jobs', icon: Briefcase, color: 'text-accent', bgColor: 'bg-accent/20' },
  { key: 'active', label: 'Active', icon: TrendingUp, color: 'text-emerald-600', bgColor: 'bg-emerald-500/20' },
  { key: 'interviews', label: 'Interviews', icon: Calendar, color: 'text-amber-600', bgColor: 'bg-amber-500/20' },
  { key: 'offers', label: 'Offers', icon: Target, color: 'text-violet-600', bgColor: 'bg-violet-500/20' },
  { key: 'rejected', label: 'Rejected', icon: XCircle, color: 'text-red-600', bgColor: 'bg-red-500/20' },
] as const;

function computeStats(stats: PipelineSummary | null) {
  if (!stats) return { total: 0, active: 0, interviews: 0, offers: 0, rejected: 0 };

  const total = stats.saved + stats.applied + stats.interviewing + stats.offer + stats.rejected;
  const active = total - stats.rejected;

  return {
    total,
    active,
    interviews: stats.interviewing,
    offers: stats.offer,
    rejected: stats.rejected,
  };
}

export function PipelineStats({ stats, isLoading }: PipelineStatsProps) {
  const computed = computeStats(stats);

  if (isLoading) {
    return (
      <div className="grid grid-cols-5 gap-3 mb-6">
        {statConfig.map((_, i) => (
          <div
            key={i}
            className="glass-card p-3 flex items-center gap-3"
          >
            <div className="w-8 h-8 rounded-md bg-elevated animate-pulse" />
            <div className="flex-1 space-y-1.5">
              <div className="h-5 w-8 bg-elevated animate-pulse rounded" />
              <div className="h-3 w-14 bg-elevated animate-pulse rounded" />
            </div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-5 gap-3 mb-6">
      {statConfig.map((stat, index) => {
        const Icon = stat.icon;
        const value = computed[stat.key];

        return (
          <motion.div
            key={stat.key}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.1, duration: 0.3 }}
            className="glass-card p-3 flex items-center gap-3"
          >
            <div className={`w-8 h-8 rounded-md ${stat.bgColor} flex items-center justify-center`}>
              <Icon className={`w-4 h-4 ${stat.color}`} />
            </div>
            <div>
              <p className="text-lg font-bold text-foreground leading-none">{value}</p>
              <p className="text-xs text-muted-foreground">{stat.label}</p>
            </div>
          </motion.div>
        );
      })}
    </div>
  );
}
