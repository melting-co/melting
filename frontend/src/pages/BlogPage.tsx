import { Link } from 'react-router-dom';
import { getAllPosts } from '@/lib/blog';
import { ArrowLeft, Calendar, User } from 'lucide-react';
import { PublicLayout } from '@/components/layout';

export function BlogPage() {
  const posts = getAllPosts();

  return (
    <PublicLayout>
      <div className="max-w-4xl mx-auto px-6 py-12">
        <div className="mb-8">
          <Link
            to="/"
            className="inline-flex items-center gap-2 text-sm text-secondary hover:text-primary transition-colors mb-6"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Home
          </Link>
          <h1 className="text-3xl font-bold text-primary mb-2">Blog</h1>
          <p className="text-secondary">
            Thoughts on job searching, AI, and building Melting.
          </p>
        </div>

        {posts.length === 0 ? (
          <div className="text-center py-12 text-secondary">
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
                  <h2 className="text-xl font-semibold text-primary mb-2 hover:text-accent transition-colors">
                    {post.title}
                  </h2>
                  <p className="text-primary/80 mb-4">{post.description}</p>
                  <div className="flex items-center gap-4 text-sm text-muted">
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
      </div>
    </PublicLayout>
  );
}
