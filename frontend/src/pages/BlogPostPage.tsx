import { useState, useEffect, type ReactNode } from 'react';
import { useParams, Link, Navigate } from 'react-router-dom';
import { getPostBySlug, type BlogPost } from '@/lib/blog';
import { ArrowLeft, Calendar, User, Loader2 } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { PublicLayout } from '@/components/layout';

export function BlogPostPage() {
  const { slug } = useParams<{ slug: string }>();
  const [post, setPost] = useState<BlogPost | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    async function loadPost() {
      if (!slug) {
        setNotFound(true);
        setIsLoading(false);
        return;
      }

      try {
        const data = await getPostBySlug(slug);
        if (data) {
          setPost(data);
        } else {
          setNotFound(true);
        }
      } catch (err) {
        console.error('Failed to load blog post:', err);
        setNotFound(true);
      } finally {
        setIsLoading(false);
      }
    }
    loadPost();
  }, [slug]);

  if (isLoading) {
    return (
      <PublicLayout>
        <div className="flex items-center justify-center py-20">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      </PublicLayout>
    );
  }

  if (notFound || !post) {
    return <Navigate to="/blog" replace />;
  }

  return (
    <PublicLayout>
      <div className="max-w-3xl mx-auto px-6 py-12">
        <Link
          to="/blog"
          className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors mb-8"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Blog
        </Link>

        <article>
          <header className="mb-8">
            <h1 className="text-3xl md:text-4xl font-bold text-foreground mb-4">
              {post.title}
            </h1>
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
          </header>

          <div className="prose prose-invert max-w-none">
            <ReactMarkdown
              components={{
                h2: ({ children }: { children?: ReactNode }) => (
                  <h2 className="text-2xl font-semibold text-foreground mt-8 mb-4">{children}</h2>
                ),
                h3: ({ children }: { children?: ReactNode }) => (
                  <h3 className="text-xl font-semibold text-foreground mt-6 mb-3">{children}</h3>
                ),
                p: ({ children }: { children?: ReactNode }) => (
                  <p className="text-foreground/80 text-base mb-4 leading-relaxed">{children}</p>
                ),
                ul: ({ children }: { children?: ReactNode }) => (
                  <ul className="list-disc list-inside space-y-2 mb-4 text-foreground/80">{children}</ul>
                ),
                ol: ({ children }: { children?: ReactNode }) => (
                  <ol className="list-decimal list-inside space-y-2 mb-4 text-foreground/80">{children}</ol>
                ),
                li: ({ children }: { children?: ReactNode }) => (
                  <li className="text-foreground/80">{children}</li>
                ),
                strong: ({ children }: { children?: ReactNode }) => (
                  <strong className="font-semibold text-foreground">{children}</strong>
                ),
                em: ({ children }: { children?: ReactNode }) => (
                  <em className="italic">{children}</em>
                ),
                a: ({ href, children }: { href?: string; children?: ReactNode }) => (
                  <a
                    href={href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-accent hover:underline"
                  >
                    {children}
                  </a>
                ),
                hr: () => <hr className="border-border my-8" />,
                blockquote: ({ children }: { children?: ReactNode }) => (
                  <blockquote className="border-l-4 border-accent pl-4 italic text-foreground/85 my-4">
                    {children}
                  </blockquote>
                ),
              }}
            >
              {post.content}
            </ReactMarkdown>
          </div>
        </article>
      </div>
    </PublicLayout>
  );
}
