/**
 * Blog utilities - now fetches from GCS at runtime.
 *
 * This module provides backwards-compatible type exports while using the new
 * GCS-based content fetching under the hood.
 */

import { fetchBlogIndex, fetchBlogPost } from './content';
import type { BlogPostMeta, BlogPost } from './content';

// Re-export types for backwards compatibility
export type { BlogPostMeta, BlogPost };

/**
 * Fetch all blog posts metadata.
 * Returns posts sorted by date descending (newest first).
 */
export async function getAllPosts(): Promise<BlogPostMeta[]> {
  const index = await fetchBlogIndex();
  return index.posts;
}

/**
 * Fetch a single blog post by slug.
 * Returns null if not found.
 */
export async function getPostBySlug(slug: string): Promise<BlogPost | null> {
  return fetchBlogPost(slug);
}
