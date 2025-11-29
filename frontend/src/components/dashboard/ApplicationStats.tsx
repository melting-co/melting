import { useState } from 'react';
import { Building2, Briefcase, Users, Mail, ChevronDown, ChevronUp } from 'lucide-react';
import { Card } from '@/components/ui/card';
import type { StatsByStatus } from '@/types/dashboard';

interface StatCardProps {
  title: string;
  icon: React.ReactNode;
  stats: StatsByStatus;
  colorClass: string;
}

function StatCard({ title, icon, stats, colorClass }: StatCardProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const hasBreakdown = Object.keys(stats.by_status).length > 0;

  return (
    <Card className="p-4">
      <button
        className="w-full text-left"
        onClick={() => hasBreakdown && setIsExpanded(!isExpanded)}
        disabled={!hasBreakdown}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className={`p-2 rounded-lg ${colorClass}`}>
              {icon}
            </div>
            <div>
              <p className="text-sm text-secondary">{title}</p>
              <p className="text-2xl font-semibold text-primary">{stats.total}</p>
            </div>
          </div>
          {hasBreakdown && (
            <div className="text-secondary">
              {isExpanded ? (
                <ChevronUp className="w-4 h-4" />
              ) : (
                <ChevronDown className="w-4 h-4" />
              )}
            </div>
          )}
        </div>
      </button>

      {isExpanded && hasBreakdown && (
        <div className="mt-4 pt-4 border-t border-border space-y-2">
          {Object.entries(stats.by_status).map(([status, count]) => (
            <div key={status} className="flex items-center justify-between text-sm">
              <span className="text-secondary capitalize">{status.replace(/_/g, ' ')}</span>
              <span className="text-primary font-medium">{count}</span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

interface ApplicationStatsProps {
  companies: StatsByStatus;
  jobs: StatsByStatus;
  contacts: StatsByStatus;
  messages: StatsByStatus;
}

export function ApplicationStats({ companies, jobs, contacts, messages }: ApplicationStatsProps) {
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <StatCard
        title="Companies"
        icon={<Building2 className="w-5 h-5 text-blue-500" />}
        stats={companies}
        colorClass="bg-blue-500/10"
      />
      <StatCard
        title="Jobs"
        icon={<Briefcase className="w-5 h-5 text-green-500" />}
        stats={jobs}
        colorClass="bg-green-500/10"
      />
      <StatCard
        title="Contacts"
        icon={<Users className="w-5 h-5 text-purple-500" />}
        stats={contacts}
        colorClass="bg-purple-500/10"
      />
      <StatCard
        title="Messages"
        icon={<Mail className="w-5 h-5 text-orange-500" />}
        stats={messages}
        colorClass="bg-orange-500/10"
      />
    </div>
  );
}
