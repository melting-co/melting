"""Unit tests for global rate limiter middleware (inbound request limiting)."""

import pytest
import re
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.infrastructure.rate_limiter import GlobalRateLimitMiddleware


class TestRateLimitRulesConfiguration:
    """Tests that rate limit rules are configured correctly for security-critical endpoints."""

    def setup_method(self):
        """Create middleware instance for testing."""
        self.middleware = GlobalRateLimitMiddleware(app=MagicMock())

    def test_login_endpoint_has_strict_limit(self):
        """Login endpoint should have strict rate limiting."""
        limit, pattern = self.middleware._get_limit("/api/auth/login", is_authenticated=False)

        # Unauthenticated login should be very limited
        assert limit <= 5, f"Login should have strict limit, got {limit}"
        assert "login" in pattern

    def test_register_endpoint_has_strict_limit(self):
        """Register endpoint should have strict rate limiting."""
        limit, pattern = self.middleware._get_limit("/api/auth/register", is_authenticated=False)

        # Unauthenticated register should be very limited
        assert limit <= 5, f"Register should have strict limit, got {limit}"
        assert "register" in pattern

    def test_forgot_password_endpoint_has_strict_limit(self):
        """Forgot password endpoint should have strict rate limiting to prevent email enumeration."""
        limit, pattern = self.middleware._get_limit("/api/auth/forgot-password", is_authenticated=False)

        # Should be strictly limited
        assert limit <= 5, f"Forgot-password should have strict limit, got {limit}"
        assert "forgot-password" in pattern

    def test_reset_password_endpoint_has_strict_limit(self):
        """Reset password endpoint should have strict rate limiting to prevent token brute-force."""
        limit, pattern = self.middleware._get_limit("/api/auth/reset-password", is_authenticated=False)

        # Should be strictly limited
        assert limit <= 5, f"Reset-password should have strict limit, got {limit}"
        assert "reset-password" in pattern

    def test_authenticated_users_get_higher_limits(self):
        """Authenticated users should get higher rate limits."""
        unauth_limit, _ = self.middleware._get_limit("/api/auth/login", is_authenticated=False)
        auth_limit, _ = self.middleware._get_limit("/api/auth/login", is_authenticated=True)

        assert auth_limit > unauth_limit, "Authenticated users should get higher limits"

    def test_health_endpoint_is_exempt(self):
        """Health endpoint should be exempt from rate limiting."""
        assert self.middleware._is_exempt("/health") is True

    def test_api_endpoints_are_not_exempt(self):
        """API endpoints should NOT be exempt from rate limiting."""
        assert self.middleware._is_exempt("/api/auth/login") is False
        assert self.middleware._is_exempt("/api/companies/123") is False

    def test_static_assets_are_exempt(self):
        """Static assets should be exempt from rate limiting."""
        assert self.middleware._is_exempt("/assets/app.js") is True
        assert self.middleware._is_exempt("/static/styles.css") is True


class TestRateLimitEnforcement:
    """Tests that rate limiting is actually enforced."""

    def setup_method(self):
        """Create middleware instance for testing."""
        self.middleware = GlobalRateLimitMiddleware(app=MagicMock())

    def test_allows_requests_under_limit(self):
        """Requests under the limit should be allowed."""
        identifier = "test:user1"
        path = "/api/auth/login"
        limit = 3
        pattern = "^/api/auth/login$"

        # First 3 requests should be allowed
        for i in range(3):
            is_allowed, retry_after = self.middleware._check_rate_limit(
                identifier, path, limit, pattern
            )
            assert is_allowed is True, f"Request {i+1} should be allowed"
            assert retry_after == 0

    def test_blocks_requests_at_limit(self):
        """Requests at the limit should be blocked."""
        identifier = "test:user2"
        path = "/api/auth/login"
        limit = 3
        pattern = "^/api/auth/login$"

        # Make 3 requests (at limit)
        for _ in range(3):
            self.middleware._check_rate_limit(identifier, path, limit, pattern)

        # 4th request should be blocked
        is_allowed, retry_after = self.middleware._check_rate_limit(
            identifier, path, limit, pattern
        )
        assert is_allowed is False, "Request at limit should be blocked"
        assert retry_after > 0, "Should return retry_after time"

    def test_separate_limits_per_identifier(self):
        """Each identifier should have independent rate limits."""
        path = "/api/auth/login"
        limit = 2
        pattern = "^/api/auth/login$"

        # User A makes 2 requests
        self.middleware._check_rate_limit("user:A", path, limit, pattern)
        self.middleware._check_rate_limit("user:A", path, limit, pattern)

        # User A should be blocked
        is_allowed_a, _ = self.middleware._check_rate_limit("user:A", path, limit, pattern)
        assert is_allowed_a is False

        # User B should still be allowed
        is_allowed_b, _ = self.middleware._check_rate_limit("user:B", path, limit, pattern)
        assert is_allowed_b is True

    def test_separate_limits_per_pattern(self):
        """Each pattern should have independent rate limits."""
        identifier = "test:user3"

        # Hit limit on login
        for _ in range(3):
            self.middleware._check_rate_limit(identifier, "/api/auth/login", 3, "login")

        # Login should be blocked
        is_allowed_login, _ = self.middleware._check_rate_limit(
            identifier, "/api/auth/login", 3, "login"
        )
        assert is_allowed_login is False

        # But register should still be allowed (different pattern)
        is_allowed_register, _ = self.middleware._check_rate_limit(
            identifier, "/api/auth/register", 3, "register"
        )
        assert is_allowed_register is True


class TestIdentifierExtraction:
    """Tests for identifier extraction from requests."""

    def setup_method(self):
        """Create middleware instance for testing."""
        self.middleware = GlobalRateLimitMiddleware(app=MagicMock())

    def test_extracts_user_id_from_request_state(self):
        """Should extract user_id from request.state if available."""
        request = MagicMock()
        request.state.user_id = "user-123"
        request.headers = {}

        identifier, is_authenticated = self.middleware._get_identifier(request)

        assert identifier == "user:user-123"
        assert is_authenticated is True

    def test_falls_back_to_ip_address(self):
        """Should fall back to IP address for unauthenticated requests."""
        request = MagicMock()
        request.state = MagicMock(spec=[])  # No user_id attribute
        request.headers = {}
        request.client.host = "192.168.1.1"

        identifier, is_authenticated = self.middleware._get_identifier(request)

        assert identifier == "ip:192.168.1.1"
        assert is_authenticated is False

    def test_uses_x_forwarded_for_header(self):
        """Should use X-Forwarded-For header for proxied requests."""
        request = MagicMock()
        request.state = MagicMock(spec=[])  # No user_id attribute
        request.headers = {"X-Forwarded-For": "10.0.0.1, 192.168.1.1"}
        request.client.host = "192.168.1.1"

        identifier, is_authenticated = self.middleware._get_identifier(request)

        # Should use first IP in X-Forwarded-For chain
        assert identifier == "ip:10.0.0.1"
        assert is_authenticated is False

    def test_sanitizes_identifier_for_cache_key(self):
        """Should sanitize identifiers to prevent cache key injection."""
        # Test length limiting
        long_value = "a" * 500
        sanitized = self.middleware._sanitize_for_cache_key(long_value)
        assert len(sanitized) <= 200

        # Test non-printable character removal
        malicious = "user\x00\x01\x02"
        sanitized = self.middleware._sanitize_for_cache_key(malicious)
        assert "\x00" not in sanitized


class TestCacheCleanup:
    """Tests for cache cleanup to prevent memory bloat."""

    def setup_method(self):
        """Create middleware instance for testing."""
        self.middleware = GlobalRateLimitMiddleware(app=MagicMock())

    def test_cleanup_removes_empty_patterns(self):
        """Cleanup should remove empty pattern entries."""
        # Add an entry
        self.middleware._cache["user:test"] = {"pattern1": []}

        self.middleware._cleanup_old_entries()

        # Empty pattern should be removed - check if identifier still exists first
        if "user:test" in self.middleware._cache:
            assert "pattern1" not in self.middleware._cache["user:test"]

    def test_cleanup_removes_empty_identifiers(self):
        """Cleanup should remove identifiers with no patterns."""
        # Add an empty identifier
        self.middleware._cache["user:empty"] = {}

        self.middleware._cleanup_old_entries()

        # Empty identifier should be removed
        assert "user:empty" not in self.middleware._cache
