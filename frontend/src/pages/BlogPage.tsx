import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { getAllPosts, type BlogPostMeta } from '@/lib/blog';
import { ArrowLeft, Calendar, User, Loader2 } from 'lucide-react';
import { PublicLayout } from '@/components/layout';

export function BlogPage() {
  const [posts, setPosts] = useState<BlogPostMeta[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadPosts() {
      try {
        const data = await getAllPosts();
        setPosts(data);
      } catch (err) {
        console.error('Failed to load blog posts:', err);
        setError('Failed to load blog posts. Please try again later.');
      } finally {
        setIsLoading(false);
      }
    }
    loadPosts();
  }, []);

  return (
    <PublicLayout>
      <div className="max-w-4xl mx-auto px-6 py-12">
        <div className="mb-8">
          <Link
            to="/"
            className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors mb-6"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Home
          </Link>
          <h1 className="text-3xl font-bold text-foreground mb-2">Blog</h1>
          <p className="text-muted-foreground">
            Thoughts on job searching, AI, and building Melting.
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
        {!isLoading && !error && (
          <>
            {posts.length === 0 ? (
              <div className="text-center py-12 text-muted-foreground">
                No posts yet. Check back soon!
              </div>
            ) : (
              <div className="space-y-6">
                {posts.map((post) => (
                  <article
                    key={post.slug}
                    className="p-6 rounded-lg border border-border bg-surface hover:border-accent/50 transition-colors"
                  >
                    <Link to={`/blog/${post.slug}`}>
                      <h2 className="text-xl font-semibold text-foreground mb-2 hover:text-accent transition-colors">
                        {post.title}
                      </h2>
                      <p className="text-foreground/80 mb-4">{post.description}</p>
                      <div className="flex items-center gap-4 text-sm text-muted-foreground">
                        <span className="flex items-center gap-1.5">
                          <User className="h-4 w-4" />
                          {post.author}
                        </span>
                        <span className="flex items-center gap-1.5">
                          <Calendar className="h-4 w-4" />
                          {new Date(post.date).toLocaleDateString('en-US', {
                            year: 'numeric',
                            month: 'long',
                            day: 'numeric',
                          })}
                        </span>
                      </div>
                    </Link>
                  </article>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </PublicLayout>
  );
}
