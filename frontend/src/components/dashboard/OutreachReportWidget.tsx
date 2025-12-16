import { useState } from 'react';
import { MessageCircle, Clock, UserX, ChevronDown, ChevronUp, Calendar, Inbox } from 'lucide-react';
import { Card } from '@/components/ui/card';
import type { DailyOutreachReport, ContactReportItem } from '@/types/outreach';

interface OutreachStatCardProps {
  title: string;
  count: number;
  icon: React.ReactNode;
  colorClass: string;
  items: ContactReportItem[];
  isExpanded: boolean;
  onToggle: () => void;
  onContactClick?: (companyId: string, contactId: string) => void;
}

function OutreachStatCard({
  title,
  count,
  icon,
  colorClass,
  items,
  isExpanded,
  onToggle,
  onContactClick,
}: OutreachStatCardProps) {
  return (
    <Card className="p-4">
      <button
        className="w-full text-left"
        onClick={onToggle}
        disabled={count === 0}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className={`p-2 rounded-lg ${colorClass}`}>
              {icon}
            </div>
            <div>
              <p className="text-sm text-secondary">{title}</p>
              <p className="text-2xl font-semibold text-primary">{count}</p>
            </div>
          </div>
          {count > 0 && (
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

      {isExpanded && count > 0 && (
        <div className="mt-4 pt-4 border-t border-border space-y-2">
          {items.map((item) => (
            <button
              key={item.contact_id}
              className="w-full flex items-center justify-between text-sm py-1.5 px-2 rounded hover:bg-elevated/50 transition-colors text-left"
              onClick={() => onContactClick?.(item.company_id, item.contact_id)}
            >
              <div className="min-w-0 flex-1">
                <p className="text-primary font-medium truncate">{item.contact_name}</p>
                <p className="text-xs text-muted truncate">{item.company_name}</p>
              </div>
              {item.message_preview && (
                <p className="text-xs text-secondary ml-2 truncate max-w-[120px]">
                  "{item.message_preview}"
                </p>
              )}
              {item.days_since_contact && (
                <span className="text-xs text-muted ml-2">{item.days_since_contact}d</span>
              )}
            </button>
          ))}
        </div>
      )}
    </Card>
  );
}

function formatReportDate(dateString: string): string {
  const date = new Date(dateString);
  const today = new Date();
  const yesterday = new Date(today);
  yesterday.setDate(yesterday.getDate() - 1);

  if (date.toDateString() === today.toDateString()) {
    return 'Today';
  }
  if (date.toDateString() === yesterday.toDateString()) {
    return 'Yesterday';
  }
  return date.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
}

interface OutreachReportWidgetProps {
  reports: DailyOutreachReport[];
  isLoading?: boolean;
  onContactClick?: (companyId: string, contactId: string) => void;
}

export function OutreachReportWidget({ reports, isLoading, onContactClick }: OutreachReportWidgetProps) {
  const [expandedSection, setExpandedSection] = useState<'respondents' | 'follow_ups' | 'dead_leads' | null>(null);
  const [selectedReportIndex, setSelectedReportIndex] = useState(0);

  if (isLoading) {
    return (
      <Card className="p-6">
        <div className="animate-pulse">
          <div className="h-5 bg-elevated rounded w-1/3 mb-4" />
          <div className="grid grid-cols-3 gap-4">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-24 bg-elevated rounded" />
            ))}
          </div>
        </div>
      </Card>
    );
  }

  if (!reports || reports.length === 0) {
    return (
      <Card className="p-6">
        <div className="flex items-center gap-2 mb-4">
          <Inbox className="w-5 h-5 text-secondary" />
          <h3 className="text-sm font-medium text-secondary">Outreach Report</h3>
        </div>
        <p className="text-sm text-muted text-center py-4">
          No outreach reports yet. Reports are generated daily when you have active outreach.
        </p>
      </Card>
    );
  }

  const currentReport = reports[selectedReportIndex];
  if (!currentReport) {
    return null;
  }
  const metadata = currentReport.metadata;

  const toggleSection = (section: 'respondents' | 'follow_ups' | 'dead_leads') => {
    setExpandedSection(expandedSection === section ? null : section);
  };

  return (
    <Card className="p-6">
      {/* Header with date selector */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Inbox className="w-5 h-5 text-secondary" />
          <h3 className="text-sm font-medium text-secondary">Outreach Report</h3>
        </div>
        {reports.length > 1 && (
          <div className="flex items-center gap-1">
            <Calendar className="w-4 h-4 text-muted" />
            <select
              value={selectedReportIndex}
              onChange={(e) => {
                setSelectedReportIndex(Number(e.target.value));
                setExpandedSection(null);
              }}
              className="text-sm bg-transparent text-secondary border-none focus:ring-0 cursor-pointer"
            >
              {reports.map((report, index) => (
                <option key={report.id} value={index}>
                  {formatReportDate(report.created_at)}
                </option>
              ))}
            </select>
          </div>
        )}
        {reports.length === 1 && (
          <span className="text-xs text-muted flex items-center gap-1">
            <Calendar className="w-3 h-3" />
            {formatReportDate(currentReport.created_at)}
          </span>
        )}
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <OutreachStatCard
          title="Responses"
          count={metadata.respondents?.length || 0}
          icon={<MessageCircle className="w-5 h-5 text-green-500" />}
          colorClass="bg-green-500/10"
          items={metadata.respondents || []}
          isExpanded={expandedSection === 'respondents'}
          onToggle={() => toggleSection('respondents')}
          onContactClick={onContactClick}
        />
        <OutreachStatCard
          title="Need Follow-up"
          count={metadata.need_follow_ups?.length || 0}
          icon={<Clock className="w-5 h-5 text-amber-500" />}
          colorClass="bg-amber-500/10"
          items={metadata.need_follow_ups || []}
          isExpanded={expandedSection === 'follow_ups'}
          onToggle={() => toggleSection('follow_ups')}
          onContactClick={onContactClick}
        />
        <OutreachStatCard
          title="Dead Leads"
          count={metadata.dead_leads?.length || 0}
          icon={<UserX className="w-5 h-5 text-red-500" />}
          colorClass="bg-red-500/10"
          items={metadata.dead_leads || []}
          isExpanded={expandedSection === 'dead_leads'}
          onToggle={() => toggleSection('dead_leads')}
          onContactClick={onContactClick}
        />
      </div>
    </Card>
  );
}
