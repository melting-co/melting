// Blog post types and utilities

export interface BlogPostMeta {
  title: string;
  slug: string;
  date: string;
  author: string;
  description: string;
}

export interface BlogPost extends BlogPostMeta {
  content: string;
}

// Import all markdown files from the blog content directory
const blogModules = import.meta.glob('/src/content/blog/*.md', {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>;

function parseFrontmatter(content: string): { meta: BlogPostMeta; body: string } {
  const frontmatterRegex = /^---\n([\s\S]*?)\n---\n([\s\S]*)$/;
  const match = content.match(frontmatterRegex);

  if (!match || !match[1] || !match[2]) {
    throw new Error('Invalid frontmatter format');
  }

  const frontmatter = match[1];
  const body = match[2].trim();

  const meta: Record<string, string> = {};
  frontmatter.split('\n').forEach((line) => {
    const colonIndex = line.indexOf(':');
    if (colonIndex > 0) {
      const key = line.slice(0, colonIndex).trim();
      let value = line.slice(colonIndex + 1).trim();
      // Remove quotes if present
      if ((value.startsWith('"') && value.endsWith('"')) || (value.startsWith("'") && value.endsWith("'"))) {
        value = value.slice(1, -1);
      }
      meta[key] = value;
    }
  });

  return {
    meta: meta as unknown as BlogPostMeta,
    body,
  };
}

export function getAllPosts(): BlogPost[] {
  const posts: BlogPost[] = [];

  for (const [path, content] of Object.entries(blogModules)) {
    try {
      const { meta, body } = parseFrontmatter(content);
      posts.push({
        ...meta,
        content: body,
      });
    } catch (error) {
      console.error(`Error parsing blog post ${path}:`, error);
    }
  }

  // Sort by date descending (newest first)
  return posts.sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());
}

export function getPostBySlug(slug: string): BlogPost | null {
  const posts = getAllPosts();
  return posts.find((post) => post.slug === slug) || null;
}
