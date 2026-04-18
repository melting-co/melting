import { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui';
import { useAuth } from '@/contexts/AuthContext';
import { Shield, Check, X, Loader2, AlertCircle } from 'lucide-react';
import { useAuthenticatedFetch } from '@/hooks/useAuthenticatedFetch';

interface ConsentRequest {
  client_id: string;
  client_name: string;
  scopes: string[];
  scope_descriptions: string[];
}

export function OAuthConsentPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const authenticatedFetch = useAuthenticatedFetch();

  const [consentRequest, setConsentRequest] = useState<ConsentRequest | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isApproved, setIsApproved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const consentRequestId = searchParams.get('consent_request_id');

  // Redirect to login if not authenticated
  useEffect(() => {
    if (!authLoading && !isAuthenticated) {
      navigate(`/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`);
    }
  }, [isAuthenticated, authLoading, navigate]);

  // Fetch consent request details
  useEffect(() => {
    if (!consentRequestId || !isAuthenticated) return;

    const fetchConsentRequest = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const data = await authenticatedFetch<ConsentRequest>(
          `/api/mcp/consent-request/${consentRequestId}`
        );
        setConsentRequest(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load consent request');
      } finally {
        setIsLoading(false);
      }
    };

    fetchConsentRequest();
  }, [consentRequestId, isAuthenticated]);

  const handleApprove = async () => {
    if (!consentRequestId) return;

    setIsSubmitting(true);
    setError(null);

    try {
      const response = await authenticatedFetch<{ redirect_uri: string }>('/api/mcp/authorize', {
        method: 'POST',
        body: {
          consent_request_id: consentRequestId,
          approved: true,
        },
      });
      // Show success state, then redirect
      if (response.redirect_uri && /^https?:\/\//i.test(response.redirect_uri)) {
        setIsApproved(true);
        const redirectUrl = response.redirect_uri;
        setTimeout(() => { window.location.href = redirectUrl; }, 1500);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authorization failed');
      setIsSubmitting(false);
    }
  };

  const handleDeny = async () => {
    if (!consentRequestId) return;

    setIsSubmitting(true);
    setError(null);

    try {
      const response = await authenticatedFetch<{ redirect_uri: string }>('/api/mcp/authorize', {
        method: 'POST',
        body: {
          consent_request_id: consentRequestId,
          approved: false,
        },
      });
      // Redirect to client's redirect_uri with error
      if (response.redirect_uri && /^https?:\/\//i.test(response.redirect_uri)) {
        window.location.href = response.redirect_uri;
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed');
      setIsSubmitting(false);
    }
  };

  // Loading states
  if (authLoading || isLoading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  // Missing consent_request_id
  if (!consentRequestId) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-4">
        <div className="max-w-md w-full text-center">
          <AlertCircle className="h-12 w-12 text-destructive mx-auto mb-4" />
          <h1 className="text-xl font-semibold mb-2">Invalid Request</h1>
          <p className="text-muted-foreground">Missing consent request ID.</p>
        </div>
      </div>
    );
  }

  // Success state (after approval, while redirecting)
  if (isApproved) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-4">
        <div className="max-w-md w-full text-center">
          <div className="p-3 bg-success/20 rounded-full w-fit mx-auto mb-4">
            <Check className="h-8 w-8 text-success" />
          </div>
          <h1 className="text-xl font-semibold mb-2">Connected!</h1>
          <p className="text-muted-foreground">
            Redirecting you back to {consentRequest?.client_name || 'the application'}...
          </p>
          <p className="text-sm text-muted-foreground mt-4">
            You can close this tab if you are not redirected.
          </p>
        </div>
      </div>
    );
  }

  // Error state
  if (error && !consentRequest) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-4">
        <div className="max-w-md w-full text-center">
          <AlertCircle className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
          <h1 className="text-xl font-semibold mb-2">Authorization Request Expired</h1>
          <p className="text-muted-foreground">
            This authorization request has already been completed or has expired.
          </p>
          <p className="text-muted-foreground mt-2">
            Check your AI assistant to verify the connection, or visit Settings to manage your connections.
          </p>
          <div className="flex gap-3 mt-6">
            <Button variant="outline" onClick={() => navigate('/')} className="flex-1">
              Go Home
            </Button>
            <Button onClick={() => navigate('/settings')} className="flex-1">
              Settings
            </Button>
          </div>
        </div>
      </div>
    );
  }

  if (!consentRequest) {
    return null;
  }

  return (
    <div className="min-h-screen bg-background flex flex-col items-center justify-center px-4">
      <div className="w-full max-w-md">
        {/* Header */}
        <div className="flex flex-col items-center gap-4 mb-8">
          <div className="p-3 bg-primary/20 rounded-full">
            <Shield className="h-8 w-8 text-foreground" />
          </div>
          <h1 className="text-2xl font-semibold text-center">Authorization Request</h1>
        </div>

        {/* Client info card */}
        <div className="bg-surface border border-border rounded-lg p-6 mb-6">
          <div className="text-center mb-6">
            <p className="text-muted-foreground mb-1">
              <span className="font-medium text-foreground">{consentRequest.client_name}</span>
            </p>
            <p className="text-sm text-muted-foreground">wants to access your Melting account</p>
          </div>

          {/* Scopes */}
          <div className="space-y-3">
            <p className="text-sm font-medium text-muted-foreground uppercase tracking-wide">
              This will allow the application to:
            </p>
            <ul className="space-y-2">
              {consentRequest.scope_descriptions.map((description, index) => (
                <li key={index} className="flex items-start gap-3">
                  <Check className="h-5 w-5 text-success mt-0.5 flex-shrink-0" />
                  <span className="text-sm">{description}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Client ID (for transparency) */}
          <div className="mt-6 pt-4 border-t border-border">
            <p className="text-xs text-muted-foreground">
              Client ID: <code className="bg-muted/20 px-1 rounded">{consentRequest.client_id}</code>
            </p>
          </div>
        </div>

        {/* Error message */}
        {error && (
          <div className="mb-4 p-3 bg-destructive/10 border border-destructive/20 rounded-lg">
            <p className="text-sm text-destructive">{error}</p>
          </div>
        )}

        {/* Action buttons */}
        <div className="flex gap-3">
          <Button
            variant="outline"
            className="flex-1"
            onClick={handleDeny}
            disabled={isSubmitting}
          >
            <X className="h-4 w-4 mr-2" />
            Deny
          </Button>
          <Button
            className="flex-1"
            onClick={handleApprove}
            disabled={isSubmitting}
          >
            {isSubmitting ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Check className="h-4 w-4 mr-2" />
            )}
            Authorize
          </Button>
        </div>

        {/* Security notice */}
        <p className="text-xs text-muted-foreground text-center mt-6">
          Only authorize applications you trust. You can revoke access anytime in Settings.
        </p>
      </div>
    </div>
  );
}
