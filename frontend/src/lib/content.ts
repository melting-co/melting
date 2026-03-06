/**
 * Content fetching library for changelog and blog.
 *
 * Fetches content from GCS at runtime (no redeployment needed for updates).
 * Includes in-memory caching with TTL to avoid repeated fetches.
 */

// =============================================================================
// Configuration
// =============================================================================

// GCS bucket URL for public content
// Separate bucket for public content (melting-io-content)
const CONTENT_BASE_URL =
  import.meta.env.VITE_CONTENT_URL ||
  'https://storage.googleapis.com/melting-io-content';

// Cache TTL in milliseconds (5 minutes)
const CACHE_TTL_MS = 5 * 60 * 1000;

// =============================================================================
// Types - Content Blocks
// =============================================================================

export interface TextBlock {
  type: 'text';
  body: string; // Supports markdown
}

export interface ImageBlock {
  type: 'image';
  src: string;
  alt: string;
  caption?: string;
}

export interface BeforeAfterBlock {
  type: 'before-after';
  before: {
    src: string;
    label: string;
  };
  after: {
    src: string;
    label: string;
  };
}

export interface VideoBlock {
  type: 'video';
  src: string;
  thumbnail: string;
  duration: string;
}

export interface TipBlock {
  type: 'tip';
  body: string;
}

export interface StepsBlock {
  type: 'steps';
  title: string;
  items: string[];
}

export interface CodeBlock {
  type: 'code';
  language: string;
  body: string;
}

export interface CalloutBlock {
  type: 'callout';
  body: string;
  variant: 'info' | 'warning' | 'success';
}

export type ContentBlock =
  | TextBlock
  | ImageBlock
  | BeforeAfterBlock
  | VideoBlock
  | TipBlock
  | StepsBlock
  | CodeBlock
  | CalloutBlock;

// =============================================================================
// Types - Changelog
// =============================================================================

export type ChangelogEntryType = 'feature' | 'improvement' | 'fix' | 'announcement';

export interface ChangelogCTA {
  label: string;
  route: string;
}

export interface ChangelogEntry {
  id: string;
  date: string; // YYYY-MM-DD
  version?: string;
  title: string;
  subtitle?: string;
  type: ChangelogEntryType;
  tags?: string[];
  summary: string;
  highlights?: string[];
  content?: ContentBlock[];
  cta?: ChangelogCTA;
  relatedFeatures?: string[];
}

export interface ChangelogData {
  entries: ChangelogEntry[];
}

// =============================================================================
// Types - Blog
// =============================================================================

export interface BlogPostMeta {
  slug: string;
  title: string;
  date: string; // YYYY-MM-DD
  author: string;
  description: string;
  tags?: string[];
}

export interface BlogPost extends BlogPostMeta {
  content: string; // Markdown content
}

export interface BlogIndexData {
  posts: BlogPostMeta[];
}

// =============================================================================
// Cache Implementation
// =============================================================================

interface CacheEntry<T> {
  data: T;
  timestamp: number;
}

const cache = new Map<string, CacheEntry<unknown>>();

function getCached<T>(key: string): T | null {
  const entry = cache.get(key);
  if (!entry) return null;

  const isExpired = Date.now() - entry.timestamp > CACHE_TTL_MS;
  if (isExpired) {
    cache.delete(key);
    return null;
  }

  return entry.data as T;
}

function setCache<T>(key: string, data: T): void {
  cache.set(key, { data, timestamp: Date.now() });
}

/**
 * Clear all cached content. Useful for forcing a refresh.
 */
export function clearContentCache(): void {
  cache.clear();
}

// =============================================================================
// Fetch Utilities
// =============================================================================

/**
 * Fetch changelog entries from GCS.
 * Returns cached data if available and not expired.
 */
export async function fetchChangelog(): Promise<ChangelogData> {
  const cacheKey = 'changelog';
  const cached = getCached<ChangelogData>(cacheKey);
  if (cached) return cached;

  // Add cache-busting parameter to bypass GCS/CDN cache
  const url = `${CONTENT_BASE_URL}/changelog.json?t=${Date.now()}`;
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error(`Failed to fetch changelog: ${response.status} ${response.statusText}`);
  }

  const data: ChangelogData = await response.json();

  // Sort entries by date descending (newest first)
  data.entries.sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());

  setCache(cacheKey, data);
  return data;
}

/**
 * Fetch blog index (list of posts with metadata) from GCS.
 * Returns cached data if available and not expired.
 */
export async function fetchBlogIndex(): Promise<BlogIndexData> {
  const cacheKey = 'blog-index';
  const cached = getCached<BlogIndexData>(cacheKey);
  if (cached) return cached;

  // Add cache-busting parameter to bypass GCS/CDN cache
  const url = `${CONTENT_BASE_URL}/blog/index.json?t=${Date.now()}`;
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error(`Failed to fetch blog index: ${response.status} ${response.statusText}`);
  }

  const data: BlogIndexData = await response.json();

  // Sort posts by date descending (newest first)
  data.posts.sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());

  setCache(cacheKey, data);
  return data;
}

/**
 * Fetch a single blog post's markdown content from GCS.
 * Returns cached data if available and not expired.
 */
export async function fetchBlogPost(slug: string): Promise<BlogPost | null> {
  const cacheKey = `blog-post-${slug}`;
  const cached = getCached<BlogPost>(cacheKey);
  if (cached) return cached;

  // First, get the metadata from the index
  const index = await fetchBlogIndex();
  const meta = index.posts.find((p) => p.slug === slug);
  if (!meta) return null;

  // Fetch the markdown content
  const url = `${CONTENT_BASE_URL}/blog/posts/${slug}.md`;
  const response = await fetch(url);

  if (!response.ok) {
    if (response.status === 404) return null;
    throw new Error(`Failed to fetch blog post: ${response.status} ${response.statusText}`);
  }

  const content = await response.text();
  const post: BlogPost = { ...meta, content };

  setCache(cacheKey, post);
  return post;
}

// =============================================================================
// Changelog Utilities
// =============================================================================

/**
 * Get the latest changelog entry date.
 * Used for "What's New" badge unread detection.
 */
export function getLatestChangelogDate(changelog: ChangelogData): string | null {
  const firstEntry = changelog.entries[0];
  if (!firstEntry) return null;
  return firstEntry.date;
}

/**
 * Check if there are unread changelog entries since the last viewed date.
 */
export function hasUnreadChangelog(changelog: ChangelogData, lastViewedDate: string | null): boolean {
  if (!lastViewedDate) return changelog.entries.length > 0;
  const latestDate = getLatestChangelogDate(changelog);
  if (!latestDate) return false;
  return new Date(latestDate) > new Date(lastViewedDate);
}

/**
 * Count unread changelog entries since the last viewed date.
 */
export function countUnreadChangelog(changelog: ChangelogData, lastViewedDate: string | null): number {
  if (!lastViewedDate) return changelog.entries.length;
  return changelog.entries.filter((entry) => new Date(entry.date) > new Date(lastViewedDate)).length;
}

// =============================================================================
// Content URL Helpers
// =============================================================================

/**
 * Get full URL for a content asset (image, video, etc.)
 * Handles both relative paths (from changelog content) and absolute URLs.
 */
export function getContentAssetUrl(path: string): string {
  if (path.startsWith('http://') || path.startsWith('https://')) {
    return path;
  }
  return `${CONTENT_BASE_URL}/${path}`;
}
