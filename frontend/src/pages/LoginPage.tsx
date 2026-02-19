import { useState, useEffect } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { Button, Input } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';

export function LoginPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { login, isAuthenticated, isLoading: authLoading } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Get redirect URL from query params (for OAuth flow, etc.)
  const nextUrl = searchParams.get('next');

  // Redirect if already authenticated
  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      // Redirect to next URL if present and safe, otherwise to checklist
      if (nextUrl && (nextUrl.startsWith('/') || nextUrl.startsWith(window.location.origin))) {
        window.location.href = nextUrl;
      } else {
        navigate('/checklist');
      }
    }
  }, [isAuthenticated, authLoading, navigate, nextUrl]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!email || !password) {
      setError('Please enter both email and password');
      return;
    }

    setIsSubmitting(true);

    try {
      await login(email, password);
      // Redirect to next URL if present and safe, otherwise to checklist
      if (nextUrl && (nextUrl.startsWith('/') || nextUrl.startsWith(window.location.origin))) {
        window.location.href = nextUrl;
      } else {
        navigate('/checklist');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  // Show nothing while checking auth status
  if (authLoading) {
    return null;
  }

  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center px-4">
      <div className="w-full max-w-sm">
        {/* Logo */}
        <div className="flex flex-col items-center gap-2 mb-12">
          <Link to="/" className="flex items-center">
            <img src="/melting-logo.svg" alt="Melting" className="h-12 w-12" />
            <h1 className="text-2xl font-semibold text-foreground -ml-0.5">elting</h1>
          </Link>
        </div>

        {/* Login Form */}
        <form onSubmit={handleSubmit} className="space-y-6">
          <Input
            type="email"
            label="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            autoComplete="email"
            autoFocus
          />

          <Input
            type="password"
            label="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Enter your password"
            autoComplete="current-password"
            error={error}
          />

          <Button
            type="submit"
            className="w-full"
            disabled={isSubmitting}
          >
            {isSubmitting ? 'Signing in...' : 'Continue'}
          </Button>
        </form>

        {/* Forgot password link */}
        <div className="mt-6 text-center">
          <Link
            to="/forgot-password"
            className="text-sm text-muted-foreground hover:text-muted-foreground transition-colors"
          >
            Forgot password?
          </Link>
        </div>

        {/* Back to home link */}
        <div className="mt-4 text-center">
          <Link
            to="/"
            className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-muted-foreground transition-colors"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Home
          </Link>
        </div>
      </div>
    </div>
  );
}
