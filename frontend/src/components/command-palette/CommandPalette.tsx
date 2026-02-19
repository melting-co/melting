import { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import {
  Search,
  Briefcase,
  Settings,
  Building2,
  ChevronRight,
  ExternalLink,
  X,
  Loader2,
  Globe,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import { useSearchCompanies, useCreateCompany, useTrackCompany, useTrackedCompanies } from '@/hooks';

type ResultItem = {
  id: string;
  type: 'company' | 'job' | 'contact' | 'action' | 'recent';
  title: string;
  subtitle?: string;
  icon: React.ReactNode;
  logoUrl?: string | null;
  tracked?: boolean;
  isLocal?: boolean; // true if from local DB (vs Apollo)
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
  const { isOpen, initialQuery, close } = useCommandPalette();
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [apolloSearchedQuery, setApolloSearchedQuery] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  // API hooks
  const { results: searchResults, isSearching, search, clearResults } = useSearchCompanies();
  const { createCompany, isCreating } = useCreateCompany();
  const { trackCompany } = useTrackCompany();
  const { companies: trackedCompanies, refetch: refetchTracked } = useTrackedCompanies();

  // Set of tracked company IDs for quick lookup
  const trackedCompanyIds = useMemo(
    () => new Set(trackedCompanies.map((c) => c.id)),
    [trackedCompanies]
  );

  const isCommandMode = query.startsWith('>');
  const searchQuery = isCommandMode ? query.slice(1).trim() : query.trim();

  // Check if we've already searched Apollo for current query
  const hasSearchedApollo = apolloSearchedQuery === searchQuery;

  // Reset state when opening
  useEffect(() => {
    if (isOpen) {
      setQuery(initialQuery);
      setSelectedIndex(0);
      setApolloSearchedQuery(null);
      clearResults();
      refetchTracked(); // Refresh tracked companies to get latest status
      setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [isOpen, initialQuery, clearResults, refetchTracked]);

  // Trigger search when query changes (local DB only for typeahead)
  useEffect(() => {
    if (!isCommandMode && searchQuery) {
      // Only do local search if query changed (not after Apollo search)
      if (apolloSearchedQuery !== searchQuery) {
        search(searchQuery, false);
      }
    } else {
      clearResults();
      setApolloSearchedQuery(null);
    }
  }, [searchQuery, isCommandMode, search, clearResults, apolloSearchedQuery]);

  // Search Apollo (explicit action)
  const searchWithApollo = useCallback(() => {
    if (searchQuery) {
      setApolloSearchedQuery(searchQuery);
      search(searchQuery, true);
    }
  }, [searchQuery, search]);

  // Handle adding company by domain
  const handleAddByDomain = async (domain: string) => {
    const company = await createCompany(domain);
    if (company) {
      // Track the company and navigate to it
      await trackCompany({ companyId: company.id });
      close();
      navigate(`/companies/${company.id}`);
    }
  };

  // Quick actions
  const quickActions: ResultItem[] = [
    {
      id: 'action-search',
      type: 'action',
      title: 'Search companies',
      subtitle: 'Type to search for companies',
      icon: <Search className="h-4 w-4" />,
      action: () => setQuery(''),
    },
    {
      id: 'action-pipeline',
      type: 'action',
      title: 'Go to Applications',
      shortcut: 'P',
      icon: <Briefcase className="h-4 w-4" />,
      action: () => {
        close();
        navigate('/applications');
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

  // Transform API search results to ResultItems
  const results = useMemo((): ResultItem[] => {
    return searchResults.map((company) => ({
      id: `company-${company.id}`,
      type: 'company' as const,
      title: company.name,
      subtitle: [company.industry, company.location?.split(',')[0]].filter(Boolean).join(' · ') || company.domain || '',
      icon: <Building2 className="h-4 w-4" />,
      logoUrl: company.logo_url,
      tracked: trackedCompanyIds.has(company.id),
      isLocal: company.source === 'local',
      action: async () => {
        if (company.source === 'apollo' && company.domain) {
          // For Apollo results, create the company first then navigate
          await handleAddByDomain(company.domain);
        } else {
          // For local results, navigate directly and track
          await trackCompany({ companyId: company.id });
          close();
          navigate(`/companies/${company.id}`);
        }
      },
    }));
  }, [searchResults, close, navigate, trackCompany, handleAddByDomain, trackedCompanyIds]);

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

    return quickActions.map((a) => ({ id: a.id, action: a.action }));
  }, [isCommandMode, searchQuery, results, filteredCommands, quickActions]);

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

      if (e.key === 'Enter') {
        e.preventDefault();

        // If there's a selected item, execute its action
        if (allItems[selectedIndex]) {
          allItems[selectedIndex].action();
          return;
        }

        // If no results and we have a search query, trigger Apollo search
        if (!isCommandMode && searchQuery && !hasSearchedApollo) {
          searchWithApollo();
          return;
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, close, allItems, selectedIndex, isCommandMode, searchQuery, hasSearchedApollo, searchWithApollo]);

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
          <Search className="h-5 w-5 text-muted-foreground shrink-0" />
          <input
            ref={inputRef}
            type="text"
            placeholder="Search companies, jobs, or type > for commands..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 bg-transparent text-foreground text-base placeholder:text-muted-foreground outline-none border-none ring-0 focus:outline-none focus:ring-0 focus-visible:outline-none focus-visible:ring-0 focus-visible:!outline-none"
          />
          {query && (
            <button
              onClick={() => setQuery('')}
              className="p-1 rounded hover:bg-elevated text-muted-foreground hover:text-muted-foreground transition-colors cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Results */}
        <div className="max-h-[360px] overflow-y-auto">
          {/* Default state: quick actions */}
          {!isCommandMode && !searchQuery && (
            <div className="py-2">
              {/* Quick actions */}
              <div>
                <div className="px-4 py-2 text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Quick Actions
                </div>
                {quickActions.map((item, index) => (
                  <ResultRow
                    key={item.id}
                    item={item}
                    selected={selectedIndex === index}
                    onClick={item.action}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Search results */}
          {!isCommandMode && searchQuery && (
            <div className="py-2">
              {isSearching ? (
                <div className="px-4 py-12 flex items-center justify-center">
                  <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
                </div>
              ) : results.length === 0 ? (
                <div className="px-4 py-8 text-center">
                  <p className="text-muted-foreground text-sm mb-3">
                    {hasSearchedApollo
                      ? `No companies found for "${searchQuery}"`
                      : `No local matches for "${searchQuery}"`}
                  </p>
                  {/* If haven't searched Apollo yet, show search button */}
                  {!hasSearchedApollo && (
                    <button
                      onClick={searchWithApollo}
                      className="inline-flex items-center gap-2 px-4 py-2 bg-accent text-white text-sm rounded-lg hover:bg-accent-hover transition-colors mb-3"
                    >
                      <Search className="h-4 w-4" />
                      Search online
                      <kbd className="ml-2 px-1.5 py-0.5 rounded bg-white/20 text-[10px] font-mono">↵</kbd>
                    </button>
                  )}
                  {/* Show option to add by domain if query looks like a domain */}
                  {hasSearchedApollo && searchQuery.includes('.') && (
                    <button
                      onClick={() => handleAddByDomain(searchQuery)}
                      disabled={isCreating}
                      className="inline-flex items-center gap-2 px-4 py-2 bg-accent text-white text-sm rounded-lg hover:bg-accent-hover transition-colors disabled:opacity-50"
                    >
                      {isCreating ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Globe className="h-4 w-4" />
                      )}
                      Add {searchQuery}
                    </button>
                  )}
                  {hasSearchedApollo && !searchQuery.includes('.') && (
                    <p className="text-muted-foreground text-xs">Try entering a company domain (e.g., stripe.com)</p>
                  )}
                </div>
              ) : (
                <>
                  <div className="px-4 py-2 text-xs font-medium text-muted-foreground uppercase tracking-wider">
                    Companies
                  </div>
                  {results.map((item, index) => (
                    <ResultRow
                      key={item.id}
                      item={item}
                      selected={selectedIndex === index}
                      onClick={item.action}
                    />
                  ))}

                  {/* Option to search Apollo if only local results and haven't searched yet */}
                  {!hasSearchedApollo && results.every(r => r.isLocal) && (
                    <div className="px-4 py-3 border-t border-border mt-2">
                      <button
                        onClick={searchWithApollo}
                        className="text-sm text-accent hover:underline flex items-center gap-2"
                      >
                        Search more companies online...
                        <kbd className="px-1.5 py-0.5 rounded bg-elevated text-muted-foreground text-[10px] font-mono">↵</kbd>
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* Command mode */}
          {isCommandMode && (
            <div className="py-2">
              <div className="px-4 py-2 text-xs font-medium text-muted-foreground uppercase tracking-wider">
                Commands
              </div>
              {filteredCommands.length === 0 ? (
                <div className="px-4 py-12 text-center">
                  <p className="text-muted-foreground text-sm">No commands found</p>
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
                      <div className="text-sm text-foreground">{cmd.command}</div>
                      <div className="text-xs text-muted-foreground">{cmd.description}</div>
                    </div>
                  </div>
                ))
              )}

              {/* Claude command hint */}
              {searchQuery && !filteredCommands.some((c) => c.command === searchQuery) && (
                <div className="mx-4 mt-2 mb-2 p-4 bg-elevated/50 rounded-lg border border-border">
                  <div className="text-sm text-foreground mb-1">Ask your AI Assistant</div>
                  <div className="text-xs text-muted-foreground mb-3">
                    Copy this query to your AI assistant:
                  </div>
                  <div className="text-sm text-muted-foreground italic mb-3">"{searchQuery}"</div>
                  <button className="flex items-center gap-2 text-sm text-accent hover:underline">
                    Copy to clipboard
                    <ExternalLink className="h-3 w-3" />
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between px-4 py-2.5 border-t border-border bg-background/50 text-xs text-muted-foreground">
          <div className="flex items-center gap-4">
            <span className="flex items-center gap-1.5">
              <kbd className="px-1.5 py-0.5 rounded bg-elevated text-muted-foreground font-mono text-[10px]">↑↓</kbd>
              <span>Navigate</span>
            </span>
            <span className="flex items-center gap-1.5">
              <kbd className="px-1.5 py-0.5 rounded bg-elevated text-muted-foreground font-mono text-[10px]">↵</kbd>
              <span>Select</span>
            </span>
            <span className="flex items-center gap-1.5">
              <kbd className="px-1.5 py-0.5 rounded bg-elevated text-muted-foreground font-mono text-[10px]">esc</kbd>
              <span>Close</span>
            </span>
          </div>
          <span className="flex items-center gap-1.5">
            <kbd className="px-1.5 py-0.5 rounded bg-elevated text-muted-foreground font-mono text-[10px]">&gt;</kbd>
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
      {/* Logo or icon */}
      <div className={cn(
        'flex-shrink-0 w-8 h-8 rounded-md flex items-center justify-center',
        item.logoUrl ? 'bg-white' : 'bg-elevated'
      )}>
        {item.logoUrl ? (
          <img
            src={item.logoUrl}
            alt={item.title}
            className="w-6 h-6 rounded object-contain"
          />
        ) : (
          <span className={cn(
            'text-muted-foreground',
            (item.type === 'company' || item.type === 'job') && item.tracked && 'text-accent'
          )}>
            {item.icon}
          </span>
        )}
      </div>
      <div className="flex-1 min-w-0">
        <div className="text-sm text-foreground truncate">{item.title}</div>
        {item.subtitle && (
          <div className="text-xs text-muted-foreground truncate">{item.subtitle}</div>
        )}
      </div>
      {item.type === 'company' && item.tracked && (
        <span className="text-xs text-accent shrink-0">Tracked</span>
      )}
      {item.type === 'job' && item.tracked && (
        <span className="text-xs text-accent shrink-0">Saved</span>
      )}
      {item.shortcut && (
        <kbd className="px-1.5 py-0.5 rounded bg-elevated text-muted-foreground text-xs font-mono shrink-0">
          {item.shortcut}
        </kbd>
      )}
    </div>
  );
}
