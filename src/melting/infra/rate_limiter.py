"""
Global Rate Limiting Middleware

In-memory rate limiting for FastAPI with path-based rules.
"""
import os
import random
import re
import time
from typing import Dict, List, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from melting.infra.logging import app_logger


class GlobalRateLimitMiddleware(BaseHTTPMiddleware):
    """
    Global rate limiting middleware with path-based rules.

    Features:
    - Path-based regex rules for different endpoint categories
    - User ID tracking (authenticated) vs IP tracking (unauthenticated)
    - 2x rate limit multiplier for authenticated users
    - Automatic cleanup of old cache entries
    - Exempt paths (health checks, static assets)
    - Proper HTTP 429 responses with retry headers
    """

    def __init__(self, app):
        super().__init__(app)

        # In-memory cache: {identifier: {pattern: [timestamps]}}
        self._cache: Dict[str, Dict[str, List[float]]] = {}

        # Rate limit rules: (regex_pattern, unauth_limit, auth_limit)
        # Limits are per minute
        self._rate_limit_rules: List[Tuple[re.Pattern, int, int]] = [
            # Authentication endpoints - strictest (prevent brute force)
            (re.compile(r'^/api/auth/login$'), 3, 5),
            (re.compile(r'^/api/auth/register$'), 3, 5),
            (re.compile(r'^/api/auth/forgot-password$'), 3, 5),  # Prevent email enumeration
            (re.compile(r'^/api/auth/reset-password$'), 3, 5),   # Prevent token brute-force
            (re.compile(r'^/api/auth/logout$'), 10, 20),
            (re.compile(r'^/api/auth/session$'), 120, 240),  # High for UI polling

            # Application submission - strict for unauthenticated (spam prevention)
            # but permissive for authenticated (admin viewing/managing applications)
            (re.compile(r'^/api/admin/applications$'), 3, 60),

            # Apollo/Contact endpoints - expensive operations (uses API credits)
            (re.compile(r'^/api/contacts/search$'), 5, 10),
            (re.compile(r'^/api/contacts/enrich'), 3, 5),

            # Scraping endpoints - expensive operations
            (re.compile(r'^/api/companies/\w+/scrape$'), 3, 5),
            (re.compile(r'^/api/companies/discover'), 5, 10),

            # Job board scraping - expensive operations (external API calls)
            (re.compile(r'^/api/companies/.*/find-jobs$'), 5, 10),
            (re.compile(r'^/api/companies/.*/find-contacts$'), 5, 10),

            # Job search - moderate usage
            (re.compile(r'^/api/jobs/search$'), 30, 60),
            (re.compile(r'^/api/jobs/.*'), 60, 120),

            # Company operations (general catch-all - must be after specific rules)
            (re.compile(r'^/api/companies/.*'), 60, 120),

            # Chat - send message (triggers Anthropic API call, most expensive)
            (re.compile(r'^/api/chat/sessions/.+/messages$'), 5, 10),
            # Chat - create session
            (re.compile(r'^/api/chat/sessions$'), 5, 10),
            # Chat - general operations (list, get, update, delete)
            (re.compile(r'^/api/chat/.*'), 30, 60),

            # Agent - SSE stream reconnection limiting
            (re.compile(r'^/api/agents/stream$'), 5, 10),
            # Agent - cancel run
            (re.compile(r'^/api/agents/runs/.+/cancel$'), 10, 20),
            # Agent - general operations
            (re.compile(r'^/api/agents/.*'), 30, 60),

            # Default API catch-all
            (re.compile(r'^/api/.*'), 100, 200),
        ]

        # Exempt paths (no rate limiting)
        self._exempt_patterns = [
            re.compile(r'^/health$'),
            re.compile(r'^/$'),
            re.compile(r'^/assets/.*'),
            re.compile(r'^/static/.*'),
            re.compile(r'^/docs.*'),
            re.compile(r'^/openapi\.json$'),
        ]

    def _sanitize_for_cache_key(self, value: str) -> str:
        """Sanitize value for use as cache key (security)"""
        sanitized = str(value)[:200]  # Limit length
        sanitized = ''.join(c for c in sanitized if c.isprintable() or c.isspace())
        return sanitized.strip()

    def _is_exempt(self, path: str) -> bool:
        """Check if path is exempt from rate limiting"""
        return any(pattern.match(path) for pattern in self._exempt_patterns)

    def _get_identifier(self, request: Request) -> Tuple[str, bool]:
        """
        Get unique identifier for rate limiting.

        Returns:
            Tuple of (identifier, is_authenticated)
            - For authenticated users: "user:user_id"
            - For unauthenticated: "ip:client_ip"
        """
        # Try to get user ID from session/auth
        user_id = None

        # Check if user_id is in request state (set by auth middleware)
        if hasattr(request.state, 'user_id') and request.state.user_id:
            user_id = request.state.user_id

        if user_id:
            user_id_safe = self._sanitize_for_cache_key(str(user_id))
            return f"user:{user_id_safe}", True

        # Fall back to IP address
        # Check X-Forwarded-For header first (for proxies/load balancers)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "unknown"

        client_ip_safe = self._sanitize_for_cache_key(client_ip)
        return f"ip:{client_ip_safe}", False

    def _get_limit(self, path: str, is_authenticated: bool) -> Tuple[int, str]:
        """
        Get rate limit for path based on rules.

        Returns:
            Tuple of (limit_per_minute, pattern_str)
        """
        for pattern, unauth_limit, auth_limit in self._rate_limit_rules:
            if pattern.match(path):
                limit = auth_limit if is_authenticated else unauth_limit
                return limit, pattern.pattern

        # Default: no rate limit matched (shouldn't happen if catch-all exists)
        return 100 if not is_authenticated else 200, "default"

    def _check_rate_limit(
        self,
        identifier: str,
        path: str,
        limit: int,
        pattern: str
    ) -> Tuple[bool, int]:
        """
        Check if request exceeds rate limit and update cache.

        Returns:
            Tuple of (is_allowed, retry_after_seconds)
        """
        now = time.time()
        one_minute_ago = now - 60

        # Initialize cache for identifier if needed
        if identifier not in self._cache:
            self._cache[identifier] = {}

        # Initialize cache for pattern if needed
        if pattern not in self._cache[identifier]:
            self._cache[identifier][pattern] = []

        # Remove timestamps older than 1 minute
        self._cache[identifier][pattern] = [
            ts for ts in self._cache[identifier][pattern]
            if ts > one_minute_ago
        ]

        # Check if limit exceeded
        current_count = len(self._cache[identifier][pattern])

        if current_count >= limit:
            # Calculate retry after (seconds until oldest request expires)
            oldest_timestamp = self._cache[identifier][pattern][0]
            retry_after = int(60 - (now - oldest_timestamp)) + 1
            return False, retry_after

        # Allow request and record timestamp
        self._cache[identifier][pattern].append(now)
        return True, 0

    def _cleanup_old_entries(self):
        """
        Periodic cleanup of old cache entries to prevent memory bloat.
        Removes entries older than 5 minutes.
        """
        now = time.time()
        five_minutes_ago = now - 300

        # Clean up old timestamps
        for identifier in list(self._cache.keys()):
            for pattern in list(self._cache[identifier].keys()):
                # Remove old timestamps
                self._cache[identifier][pattern] = [
                    ts for ts in self._cache[identifier][pattern]
                    if ts > five_minutes_ago
                ]

                # Remove empty patterns
                if not self._cache[identifier][pattern]:
                    del self._cache[identifier][pattern]

            # Remove empty identifiers
            if not self._cache[identifier]:
                del self._cache[identifier]

    async def dispatch(self, request: Request, call_next):
        """Main middleware handler"""

        # Allow disabling rate limiting for tests
        if os.getenv("DISABLE_RATE_LIMIT") == "true":
            return await call_next(request)

        path = request.url.path

        # Skip exempt paths
        if self._is_exempt(path):
            return await call_next(request)

        # Get identifier and limits
        identifier, is_authenticated = self._get_identifier(request)
        limit, pattern = self._get_limit(path, is_authenticated)

        # Check rate limit
        is_allowed, retry_after = self._check_rate_limit(
            identifier, path, limit, pattern
        )

        # Periodic cleanup (1% probability per request)
        if random.random() < 0.01:  # noqa: S311  # Not security-sensitive, just cleanup scheduling
            self._cleanup_old_entries()

        now = time.time()

        if not is_allowed:
            # Rate limit exceeded
            app_logger.warning(
                f"Rate limit exceeded for {identifier} on {path} "
                f"(limit: {limit}/minute, pattern: {pattern})"
            )

            return JSONResponse(
                status_code=429,
                content={
                    "detail": {
                        "error": f"Rate limit exceeded: {limit} requests per minute allowed",
                        "code": "RATE_LIMIT_EXCEEDED",
                        "retry_after": retry_after
                    }
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(now + 60)),
                }
            )

        # Calculate remaining requests
        current_count = len(self._cache[identifier].get(pattern, []))  # noqa: ignore principle linter  # cache lookup, not config
        remaining = limit - current_count

        # Process request
        response = await call_next(request)

        # Add rate limit headers to response
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(int(now + 60))

        return response
