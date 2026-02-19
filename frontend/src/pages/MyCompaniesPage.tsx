/**
 * Full-page view of all tracked companies.
 *
 * Shows all companies with:
 * - Search/filter functionality
 * - Sorting options (activity score, name)
 * - "Add Company" button opens CommandPalette
 * - Links to company detail pages
 */

import { useState, useMemo } from 'react';
import { motion } from 'framer-motion';
import { Search, Plus, Building2, Loader2, AlertCircle, ArrowUpDown } from 'lucide-react';
import { useTrackedCompanies, useAuthenticatedFetch } from '@/hooks';
import { useCommandPalette } from '@/contexts/CommandPaletteContext';
import { CompanyCard } from '@/components/dashboard';
import { API_ENDPOINTS } from '@/lib/constants';

type SortOption = 'activity' | 'name';

export function MyCompaniesPage() {
  const { companies, isLoading, error, refetch } = useTrackedCompanies();
  const { open: openCommandPalette } = useCommandPalette();
  const authenticatedFetch = useAuthenticatedFetch();

  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState<SortOption>('activity');

  const handleUntrackCompany = async (companyId: string) => {
    try {
      await authenticatedFetch(API_ENDPOINTS.TRACKING_COMPANIES.UNTRACK(companyId), {
        method: 'DELETE',
      });
      await refetch();
    } catch (err) {
      console.error('Failed to untrack company:', err);
    }
  };

  // Filter and sort companies
  const displayedCompanies = useMemo(() => {
    let result = [...companies];

    // Filter by search query
    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      result = result.filter(
        (company) =>
          company.name.toLowerCase().includes(query) ||
          company.industry?.toLowerCase().includes(query) ||
          company.domain.toLowerCase().includes(query)
      );
    }

    // Sort
    switch (sortBy) {
      case 'activity':
        result.sort((a, b) => b.activityScore - a.activityScore);
        break;
      case 'name':
        result.sort((a, b) => a.name.localeCompare(b.name));
        break;
    }

    return result;
  }, [companies, searchQuery, sortBy]);

  // Loading state
  if (isLoading) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-center gap-3 mb-6">
          <Building2 className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">My Companies</h1>
          <Loader2 className="w-5 h-5 animate-spin text-muted-foreground ml-auto" />
        </div>
        <div className="space-y-4">
          {[1, 2, 3, 4].map((i) => (
            <div
              key={i}
              className="glass-card p-4 h-24 animate-pulse bg-elevated/50"
            />
          ))}
        </div>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-center gap-3 mb-6">
          <Building2 className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">My Companies</h1>
        </div>
        <div className="flex flex-col items-center justify-center text-center p-12">
          <AlertCircle className="h-10 w-10 text-hot mb-4" />
          <p className="text-sm text-muted-foreground">{error}</p>
          <button
            onClick={() => refetch()}
            className="mt-4 px-4 py-2 text-sm text-accent hover:text-accent-hover transition-colors cursor-pointer"
          >
            Try again
          </button>
        </div>
      </div>
    );
  }

  // Empty state
  if (companies.length === 0) {
    return (
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-center gap-3 mb-6">
          <Building2 className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">My Companies</h1>
        </div>
        <div className="text-center p-12 rounded-lg border border-dashed border-border">
          <Building2 className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
          <p className="text-foreground font-medium">Start tracking companies</p>
          <p className="text-muted-foreground text-sm mt-2 max-w-sm mx-auto">
            Add companies you're interested in to see their hiring activity, funding news, and more.
          </p>
          <button
            onClick={() => openCommandPalette()}
            className="mt-6 px-4 py-2 bg-accent text-white rounded-md text-sm font-medium hover:bg-accent-hover transition-colors inline-flex items-center gap-2 cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            Add your first company
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center justify-between mb-6"
      >
        <div className="flex items-center gap-3">
          <Building2 className="w-5 h-5 text-muted-foreground" />
          <h1 className="text-xl font-semibold text-foreground">My Companies</h1>
          <span className="text-sm text-muted-foreground">
            {companies.length} tracked
          </span>
        </div>
        <button
          onClick={() => openCommandPalette()}
          className="px-3 py-1.5 bg-accent text-white rounded-md text-sm font-medium hover:bg-accent-hover transition-colors inline-flex items-center gap-2 cursor-pointer"
        >
          <Plus className="h-4 w-4" />
          Add Company
        </button>
      </motion.div>

      {/* Search and Sort */}
      <div className="flex gap-3 mb-6">
        {/* Search input */}
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <input
            type="text"
            placeholder="Search companies..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-4 py-2 rounded-md border border-border bg-surface text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent focus-visible:outline-none transition-colors"
          />
        </div>

        {/* Sort dropdown */}
        <div className="relative">
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortOption)}
            className="appearance-none pl-3 pr-8 py-2 rounded-md border border-border bg-surface text-sm text-foreground focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent cursor-pointer"
          >
            <option value="activity">Activity Score</option>
            <option value="name">Name</option>
          </select>
          <ArrowUpDown className="absolute right-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground pointer-events-none" />
        </div>
      </div>

      {/* Companies list */}
      {displayedCompanies.length === 0 ? (
        <div className="text-center py-12">
          <p className="text-muted-foreground text-sm">No companies match "{searchQuery}"</p>
        </div>
      ) : (
        <div className="space-y-4">
          {displayedCompanies.map((company, index) => (
            <motion.div
              key={company.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.03 }}
            >
              <CompanyCard company={company} onUntrack={handleUntrackCompany} />
            </motion.div>
          ))}
        </div>
      )}
    </div>
  );
}
