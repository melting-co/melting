/**
 * Changelog page - displays all changelog entries.
 * Uses PublicLayout (works for both authenticated and non-authenticated users).
 */

import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Filter, Loader2 } from 'lucide-react';
import { PublicLayout } from '@/components/layout';
import { ChangelogEntryCard } from '@/components/changelog';
import { fetchChangelog, type ChangelogData, type ChangelogEntryType } from '@/lib/content';

const LAST_VIEWED_KEY = 'melting_changelog_last_viewed';

const typeFilters: { value: ChangelogEntryType | 'all'; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'feature', label: 'Features' },
  { value: 'improvement', label: 'Improvements' },
  { value: 'fix', label: 'Bug Fixes' },
  { value: 'announcement', label: 'Announcements' },
];

export function ChangelogPage() {
  const [changelog, setChangelog] = useState<ChangelogData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [typeFilter, setTypeFilter] = useState<ChangelogEntryType | 'all'>('all');

  useEffect(() => {
    async function loadChangelog() {
      try {
        const data = await fetchChangelog();
        setChangelog(data);

        // Mark as viewed - store the latest entry date
        const firstEntry = data.entries[0];
        if (firstEntry) {
          localStorage.setItem(LAST_VIEWED_KEY, firstEntry.date);
        }
      } catch (err) {
        console.error('Failed to load changelog:', err);
        setError('Failed to load changelog. Please try again later.');
      } finally {
        setIsLoading(false);
      }
    }

    loadChangelog();
  }, []);

  const filteredEntries =
    changelog?.entries.filter((entry) => typeFilter === 'all' || entry.type === typeFilter) ?? [];

  return (
    <PublicLayout>
      <div className="max-w-4xl mx-auto px-6 py-12">
        {/* Header */}
        <div className="mb-8">
          <Link
            to="/"
            className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors mb-6"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Home
          </Link>
          <h1 className="text-3xl font-bold text-foreground mb-2">Changelog</h1>
          <p className="text-muted-foreground">
            Stay up to date with the latest features, improvements, and bug fixes.
          </p>
        </div>

        {/* Loading state */}
        {isLoading && (
          <div className="flex items-center justify-center py-20">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        )}

        {/* Error state */}
        {error && (
          <div className="text-center py-12">
            <p className="text-error mb-4">{error}</p>
            <button
              onClick={() => window.location.reload()}
              className="text-accent hover:underline"
            >
              Try again
            </button>
          </div>
        )}

        {/* Content */}
        {!isLoading && !error && changelog && (
          <>
            {/* Filters */}
            <div className="flex items-center gap-2 mb-6 overflow-x-auto pb-2">
              <Filter className="h-4 w-4 text-muted-foreground flex-shrink-0" />
              {typeFilters.map((filter) => (
                <button
                  key={filter.value}
                  onClick={() => setTypeFilter(filter.value)}
                  className={`px-3 py-1.5 rounded-md text-sm font-medium transition-colors whitespace-nowrap ${
                    typeFilter === filter.value
                      ? 'bg-accent text-white'
                      : 'bg-elevated text-muted-foreground hover:text-foreground'
                  }`}
                >
                  {filter.label}
                </button>
              ))}
            </div>

            {/* Entries */}
            {filteredEntries.length === 0 ? (
              <div className="text-center py-12 text-muted-foreground">
                {typeFilter === 'all'
                  ? 'No changelog entries yet. Check back soon!'
                  : `No ${typeFilter} entries found.`}
              </div>
            ) : (
              <div className="space-y-6">
                {filteredEntries.map((entry, index) => (
                  <ChangelogEntryCard
                    key={entry.id}
                    entry={entry}
                    defaultExpanded={index === 0} // Expand the latest entry by default
                  />
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </PublicLayout>
  );
}
