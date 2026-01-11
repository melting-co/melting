import { useState, useEffect, useRef, useMemo } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import {
  Search,
  Clock,
  Plus,
  Briefcase,
  Settings,
  Building2,
  ChevronRight,
  ExternalLink,
  X,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import { mockTrackedCompanies } from '@/mocks';
import { mockTrackedJobs } from '@/mocks/jobs';

type ResultItem = {
  id: string;
  type: 'company' | 'job' | 'contact' | 'action' | 'recent';
  title: string;
  subtitle?: string;
  icon: React.ReactNode;
  tracked?: boolean;
  shortcut?: string;
  action: () => void;
};

type CommandItem = {
  id: string;
  command: string;
  description: string;
  action: () => void;
};

export function CommandPalette() {
  const { isOpen, close } = useCommandPalette();
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  const isCommandMode = query.startsWith('>');
  const searchQuery = isCommandMode ? query.slice(1).trim() : query.trim();

  // Reset state when opening
  useEffect(() => {
    if (isOpen) {
      setQuery('');
      setSelectedIndex(0);
      setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [isOpen]);

  // Quick actions
  const quickActions: ResultItem[] = [
    {
      id: 'action-track',
      type: 'action',
      title: 'Track a company',
      icon: <Plus className="h-4 w-4" />,
      action: () => {
        close();
        // TODO: Open track company modal
      },
    },
    {
      id: 'action-search',
      type: 'action',
      title: 'Search companies',
      shortcut: '/',
      icon: <Search className="h-4 w-4" />,
      action: () => setQuery(''),
    },
    {
      id: 'action-pipeline',
      type: 'action',
      title: 'Go to Pipeline',
      shortcut: 'P',
      icon: <Briefcase className="h-4 w-4" />,
      action: () => {
        close();
        navigate('/pipeline');
      },
    },
    {
      id: 'action-settings',
      type: 'action',
      title: 'Go to Settings',
      shortcut: 'S',
      icon: <Settings className="h-4 w-4" />,
      action: () => {
        close();
        navigate('/settings');
      },
    },
  ];

  // Recent items
  const recentItems: ResultItem[] = [
    {
      id: 'recent-1',
      type: 'recent',
      title: 'Stripe',
      subtitle: 'Fintech · San Francisco',
      icon: <Clock className="h-4 w-4" />,
      action: () => {
        close();
        navigate('/companies/comp-1');
      },
    },
    {
      id: 'recent-2',
      type: 'recent',
      title: 'Notion',
      subtitle: 'Productivity · San Francisco',
      icon: <Clock className="h-4 w-4" />,
      action: () => {
        close();
        navigate('/companies/comp-2');
      },
    },
    {
      id: 'recent-3',
      type: 'recent',
      title: 'Senior Backend Engineer',
      subtitle: 'Stripe · San Francisco',
      icon: <Briefcase className="h-4 w-4" />,
      action: () => {
        close();
        navigate('/companies/comp-1?tab=jobs');
      },
    },
  ];

  // Commands for command mode
  const commands: CommandItem[] = [
    {
      id: 'cmd-research',
      command: 'research',
      description: 'Research a company - "research stripe"',
      action: () => {
        close();
      },
    },
    {
      id: 'cmd-find-jobs',
      command: 'find jobs',
      description: 'Find jobs at a company - "find jobs stripe"',
      action: () => {
        close();
      },
    },
    {
      id: 'cmd-find-contacts',
      command: 'find contacts',
      description: 'Find contacts at a company - "find contacts stripe"',
      action: () => {
        close();
      },
    },
  ];

  // Filter results based on query
  const results = useMemo(() => {
    if (!searchQuery) {
      return [];
    }

    const lowerQuery = searchQuery.toLowerCase();
    const items: ResultItem[] = [];

    // Search companies
    const matchingCompanies = mockTrackedCompanies.filter(
      (c) =>
        c.name.toLowerCase().includes(lowerQuery) ||
        c.domain.toLowerCase().includes(lowerQuery)
    );
    matchingCompanies.forEach((company) => {
      items.push({
        id: `company-${company.id}`,
        type: 'company',
        title: company.name,
        subtitle: `${company.industry} · ${company.location?.split(',')[0]}`,
        icon: <Building2 className="h-4 w-4" />,
        tracked: true,
        action: () => {
          close();
          navigate(`/companies/${company.id}`);
        },
      });
    });

    // Search jobs
    const matchingJobs = mockTrackedJobs.filter(
      (j) =>
        j.title.toLowerCase().includes(lowerQuery) ||
        j.company?.name.toLowerCase().includes(lowerQuery)
    );
    matchingJobs.forEach((job) => {
      items.push({
        id: `job-${job.id}`,
        type: 'job',
        title: job.title,
        subtitle: `${job.company?.name} · ${job.location}`,
        icon: <Briefcase className="h-4 w-4" />,
        tracked: !!job.tracking,
        action: () => {
          close();
          navigate(`/companies/${job.company_id}?tab=jobs`);
        },
      });
    });

    return items;
  }, [searchQuery, close, navigate]);

  // Filter commands in command mode
  const filteredCommands = useMemo(() => {
    if (!isCommandMode) return [];
    if (!searchQuery) return commands;

    const lowerQuery = searchQuery.toLowerCase();
    return commands.filter((c) => c.command.toLowerCase().includes(lowerQuery));
  }, [isCommandMode, searchQuery, commands]);

  // All selectable items
  const allItems = useMemo(() => {
    if (isCommandMode) {
      return filteredCommands.map((c) => ({
        id: c.id,
        action: c.action,
      }));
    }

    if (searchQuery) {
      return results.map((r) => ({
        id: r.id,
        action: r.action,
      }));
    }

    return [
      ...recentItems.map((r) => ({ id: r.id, action: r.action })),
      ...quickActions.map((a) => ({ id: a.id, action: a.action })),
    ];
  }, [isCommandMode, searchQuery, results, filteredCommands, recentItems, quickActions]);

  // Keyboard navigation
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        close();
        return;
      }

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        setSelectedIndex((i) => Math.min(i + 1, allItems.length - 1));
        return;
      }

      if (e.key === 'ArrowUp') {
        e.preventDefault();
        setSelectedIndex((i) => Math.max(i - 1, 0));
        return;
      }

      if (e.key === 'Enter' && allItems[selectedIndex]) {
        e.preventDefault();
        allItems[selectedIndex].action();
        return;
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, close, allItems, selectedIndex]);

  // Reset selected index when items change
  useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  if (!isOpen) return null;

  const content = (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh]" onClick={close}>
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" />

      {/* Modal */}
      <div
        className="relative w-full max-w-xl mx-4 bg-surface border border-border rounded-xl shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Search input */}
        <div className="flex items-center gap-4 px-5 py-4 border-b border-border">
          <Search className="h-5 w-5 text-muted shrink-0" />
          <input
            ref={inputRef}
            type="text"
            placeholder="Search companies, jobs, or type > for commands..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 bg-transparent text-primary text-base placeholder:text-muted outline-none border-none ring-0 focus:outline-none focus:ring-0 focus-visible:outline-none focus-visible:ring-0 focus-visible:!outline-none"
          />
          {query && (
            <button
              onClick={() => setQuery('')}
              className="p-1 rounded hover:bg-elevated text-muted hover:text-secondary transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Results */}
        <div className="max-h-[360px] overflow-y-auto">
          {/* Default state: recent + quick actions */}
          {!isCommandMode && !searchQuery && (
            <div className="py-2">
              {/* Recent */}
              {recentItems.length > 0 && (
                <div className="mb-2">
                  <div className="px-4 py-2 text-xs font-medium text-muted uppercase tracking-wider">
                    Recent
                  </div>
                  {recentItems.map((item, index) => (
                    <ResultRow
                      key={item.id}
                      item={item}
                      selected={selectedIndex === index}
                      onClick={item.action}
                    />
                  ))}
                </div>
              )}

              {/* Quick actions */}
              <div>
                <div className="px-4 py-2 text-xs font-medium text-muted uppercase tracking-wider">
                  Quick Actions
                </div>
                {quickActions.map((item, index) => (
                  <ResultRow
                    key={item.id}
                    item={item}
                    selected={selectedIndex === recentItems.length + index}
                    onClick={item.action}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Search results */}
          {!isCommandMode && searchQuery && (
            <div className="py-2">
              {results.length === 0 ? (
                <div className="px-4 py-12 text-center">
                  <p className="text-secondary text-sm">No results for "{searchQuery}"</p>
                  <p className="text-muted text-xs mt-1">Try a different search term</p>
                </div>
              ) : (
                <>
                  {(() => {
                    const companies = results.filter((r) => r.type === 'company');
                    const jobs = results.filter((r) => r.type === 'job');
                    let runningIndex = 0;

                    return (
                      <>
                        {companies.length > 0 && (
                          <div className="mb-2">
                            <div className="px-4 py-2 text-xs font-medium text-muted uppercase tracking-wider">
                              Companies
                            </div>
                            {companies.map((item) => {
                              const idx = runningIndex++;
                              return (
                                <ResultRow
                                  key={item.id}
                                  item={item}
                                  selected={selectedIndex === idx}
                                  onClick={item.action}
                                />
                              );
                            })}
                          </div>
                        )}

                        {jobs.length > 0 && (
                          <div>
                            <div className="px-4 py-2 text-xs font-medium text-muted uppercase tracking-wider">
                              Jobs
                            </div>
                            {jobs.map((item) => {
                              const idx = runningIndex++;
                              return (
                                <ResultRow
                                  key={item.id}
                                  item={item}
                                  selected={selectedIndex === idx}
                                  onClick={item.action}
                                />
                              );
                            })}
                          </div>
                        )}
                      </>
                    );
                  })()}
                </>
              )}
            </div>
          )}

          {/* Command mode */}
          {isCommandMode && (
            <div className="py-2">
              <div className="px-4 py-2 text-xs font-medium text-muted uppercase tracking-wider">
                Commands
              </div>
              {filteredCommands.length === 0 ? (
                <div className="px-4 py-12 text-center">
                  <p className="text-secondary text-sm">No commands found</p>
                </div>
              ) : (
                filteredCommands.map((cmd, index) => (
                  <div
                    key={cmd.id}
                    className={cn(
                      'flex items-center gap-3 px-4 py-2.5 cursor-pointer transition-colors',
                      selectedIndex === index
                        ? 'bg-elevated'
                        : 'hover:bg-elevated/50'
                    )}
                    onClick={cmd.action}
                  >
                    <ChevronRight className="h-4 w-4 text-accent" />
                    <div>
                      <div className="text-sm text-primary">{cmd.command}</div>
                      <div className="text-xs text-muted">{cmd.description}</div>
                    </div>
                  </div>
                ))
              )}

              {/* Claude command hint */}
              {searchQuery && !filteredCommands.some((c) => c.command === searchQuery) && (
                <div className="mx-4 mt-2 mb-2 p-4 bg-elevated/50 rounded-lg border border-border">
                  <div className="text-sm text-primary mb-1">Ask Claude</div>
                  <div className="text-xs text-muted mb-3">
                    This will open Claude Desktop with your query:
                  </div>
                  <div className="text-sm text-secondary italic mb-3">"{searchQuery}"</div>
                  <button className="flex items-center gap-2 text-sm text-accent hover:underline">
                    Open in Claude
                    <ExternalLink className="h-3 w-3" />
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between px-4 py-2.5 border-t border-border bg-background/50 text-xs text-muted">
          <div className="flex items-center gap-4">
            <span className="flex items-center gap-1.5">
              <kbd className="px-1.5 py-0.5 rounded bg-elevated text-secondary font-mono text-[10px]">↑↓</kbd>
              <span>Navigate</span>
            </span>
            <span className="flex items-center gap-1.5">
              <kbd className="px-1.5 py-0.5 rounded bg-elevated text-secondary font-mono text-[10px]">↵</kbd>
              <span>Select</span>
            </span>
            <span className="flex items-center gap-1.5">
              <kbd className="px-1.5 py-0.5 rounded bg-elevated text-secondary font-mono text-[10px]">esc</kbd>
              <span>Close</span>
            </span>
          </div>
          <span className="flex items-center gap-1.5">
            <kbd className="px-1.5 py-0.5 rounded bg-elevated text-secondary font-mono text-[10px]">&gt;</kbd>
            <span>Commands</span>
          </span>
        </div>
      </div>
    </div>
  );

  return createPortal(content, document.body);
}

function ResultRow({
  item,
  selected,
  onClick,
}: {
  item: ResultItem;
  selected: boolean;
  onClick: () => void;
}) {
  return (
    <div
      className={cn(
        'flex items-center gap-3 px-4 py-2.5 cursor-pointer transition-colors',
        selected ? 'bg-elevated' : 'hover:bg-elevated/50'
      )}
      onClick={onClick}
    >
      <span className={cn(
        'text-muted',
        (item.type === 'company' || item.type === 'job') && item.tracked && 'text-accent'
      )}>
        {item.icon}
      </span>
      <div className="flex-1 min-w-0">
        <div className="text-sm text-primary truncate">{item.title}</div>
        {item.subtitle && (
          <div className="text-xs text-muted truncate">{item.subtitle}</div>
        )}
      </div>
      {item.type === 'company' && item.tracked && (
        <span className="text-xs text-accent shrink-0">Tracked</span>
      )}
      {item.type === 'job' && item.tracked && (
        <span className="text-xs text-accent shrink-0">Saved</span>
      )}
      {item.shortcut && (
        <kbd className="px-1.5 py-0.5 rounded bg-elevated text-muted text-xs font-mono shrink-0">
          {item.shortcut}
        </kbd>
      )}
    </div>
  );
}
