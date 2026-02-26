"""Tests for CompanyResolver."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import respx

from local.signals.company_resolver import CompanyResolver, ResolveResult

API_BASE = "http://localhost:8000"
API_TOKEN = "test-secret"

RESOLVE_URL = f"{API_BASE}/api/internal/companies/resolve"

STRIPE_RESPONSE = {
    "company_id": "uuid-stripe-123",
    "created": False,
    "company": {"id": "uuid-stripe-123", "name": "Stripe", "domain": "stripe.com"},
}

NEW_CO_RESPONSE = {
    "company_id": "uuid-new-456",
    "created": True,
    "company": {"id": "uuid-new-456", "name": "NewStartup", "domain": "newstartup.io"},
}


def make_resolver() -> CompanyResolver:
    return CompanyResolver(api_base_url=API_BASE, api_token=API_TOKEN)


class TestResolve:
    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_existing_company(self) -> None:
        respx.post(RESOLVE_URL).mock(return_value=httpx.Response(200, json=STRIPE_RESPONSE))

        resolver = make_resolver()
        result = await resolver.resolve(domain="stripe.com", name="Stripe")

        assert result is not None
        assert result.company_id == "uuid-stripe-123"
        assert result.created is False
        assert result.company_data["name"] == "Stripe"

    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_creates_new_company(self) -> None:
        respx.post(RESOLVE_URL).mock(return_value=httpx.Response(200, json=NEW_CO_RESPONSE))

        resolver = make_resolver()
        result = await resolver.resolve(domain="newstartup.io", name="NewStartup")

        assert result is not None
        assert result.company_id == "uuid-new-456"
        assert result.created is True

    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_400_returns_none(self) -> None:
        respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(400, json={"detail": "Cannot create without domain"})
        )

        resolver = make_resolver()
        result = await resolver.resolve(domain=None, name="Unknown Corp")

        assert result is None

    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_400_with_non_json_body_returns_none(self) -> None:
        """Non-JSON 400 (e.g. proxy HTML page) must not raise — was crashing via JSONDecodeError."""
        respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(400, text="<html>Bad Request</html>")
        )

        resolver = make_resolver()
        result = await resolver.resolve(domain=None, name="Unknown Corp")

        assert result is None

    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_http_error_returns_none(self) -> None:
        respx.post(RESOLVE_URL).mock(return_value=httpx.Response(500, text="Server error"))

        resolver = make_resolver()
        result = await resolver.resolve(domain="broken.com", name="Broken Co")

        assert result is None

    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_network_error_returns_none(self) -> None:
        respx.post(RESOLVE_URL).mock(side_effect=httpx.ConnectError("refused"))

        resolver = make_resolver()
        result = await resolver.resolve(domain="offline.com", name="Offline Co")

        assert result is None

    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_sends_correct_headers(self) -> None:
        route = respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(200, json=STRIPE_RESPONSE)
        )

        resolver = make_resolver()
        await resolver.resolve(domain="stripe.com", name="Stripe")

        request = route.calls.last.request
        assert request.headers["Authorization"] == f"Bearer {API_TOKEN}"

    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_omits_domain_from_payload_when_none(self) -> None:
        import json

        route = respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(200, json=STRIPE_RESPONSE)
        )

        resolver = make_resolver()
        await resolver.resolve(domain=None, name="Stripe")

        body = json.loads(route.calls.last.request.content)
        assert "domain" not in body
        assert body["name"] == "Stripe"


class TestResolveCache:
    @pytest.mark.asyncio
    @respx.mock
    async def test_caches_result_by_domain(self) -> None:
        route = respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(200, json=STRIPE_RESPONSE)
        )

        resolver = make_resolver()
        result1 = await resolver.resolve(domain="stripe.com", name="Stripe")
        result2 = await resolver.resolve(domain="stripe.com", name="Stripe Inc")

        assert route.call_count == 1
        assert result1.company_id == result2.company_id

    @pytest.mark.asyncio
    @respx.mock
    async def test_cache_key_is_domain_normalised(self) -> None:
        route = respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(200, json=STRIPE_RESPONSE)
        )

        resolver = make_resolver()
        await resolver.resolve(domain="STRIPE.COM", name="Stripe")
        await resolver.resolve(domain="stripe.com", name="Stripe")

        assert route.call_count == 1

    @pytest.mark.asyncio
    @respx.mock
    async def test_cache_key_falls_back_to_name_when_no_domain(self) -> None:
        route = respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(200, json=STRIPE_RESPONSE)
        )

        resolver = make_resolver()
        await resolver.resolve(domain=None, name="Stripe")
        await resolver.resolve(domain=None, name="Stripe")

        assert route.call_count == 1

    @pytest.mark.asyncio
    @respx.mock
    async def test_failed_resolution_not_cached(self) -> None:
        respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(400, json={"detail": "Cannot create"})
        )

        resolver = make_resolver()
        result1 = await resolver.resolve(domain=None, name="Unknown")
        result2 = await resolver.resolve(domain=None, name="Unknown")

        assert result1 is None
        assert result2 is None

    @pytest.mark.asyncio
    @respx.mock
    async def test_sleep_only_fires_on_cache_miss_not_cache_hit(self) -> None:
        """Sleep should throttle real API calls only, not cache hits."""
        respx.post(RESOLVE_URL).mock(return_value=httpx.Response(200, json=STRIPE_RESPONSE))

        sleep_calls = []

        async def fake_sleep(seconds: float) -> None:
            sleep_calls.append(seconds)

        resolver = make_resolver()
        with patch("local.signals.company_resolver.asyncio.sleep", fake_sleep):
            await resolver.resolve(domain="stripe.com", name="Stripe")   # cache miss → sleeps
            await resolver.resolve(domain="stripe.com", name="Stripe Inc")  # cache hit → no sleep

        assert len(sleep_calls) == 1


class TestResolveBatch:
    @pytest.mark.asyncio
    @respx.mock
    async def test_attaches_company_id_to_resolved_signals(self) -> None:
        respx.post(RESOLVE_URL).mock(return_value=httpx.Response(200, json=STRIPE_RESPONSE))

        resolver = make_resolver()
        signals = [
            {
                "company_name": "Stripe",
                "company_domain": "stripe.com",
                "source_url": "https://tc.com/1",
                "title": "Stripe raises",
            }
        ]
        result = await resolver.resolve_batch(signals)

        assert result[0]["company_id"] == "uuid-stripe-123"

    @pytest.mark.asyncio
    @respx.mock
    async def test_signals_without_resolution_pass_through(self) -> None:
        respx.post(RESOLVE_URL).mock(
            return_value=httpx.Response(400, json={"detail": "Cannot create"})
        )

        resolver = make_resolver()
        signals = [
            {
                "company_name": "Unknown Corp",
                "source_url": "https://tc.com/1",
                "title": "Some news",
            }
        ]
        result = await resolver.resolve_batch(signals)

        assert "company_id" not in result[0]

    @pytest.mark.asyncio
    @respx.mock
    async def test_signals_without_company_name_pass_through(self) -> None:
        resolver = make_resolver()
        signals = [{"source_url": "https://tc.com/1", "title": "Some news"}]
        result = await resolver.resolve_batch(signals)

        assert result == signals

    @pytest.mark.asyncio
    @respx.mock
    async def test_resolve_batch_does_not_mutate_original(self) -> None:
        respx.post(RESOLVE_URL).mock(return_value=httpx.Response(200, json=STRIPE_RESPONSE))

        resolver = make_resolver()
        original = {"company_name": "Stripe", "company_domain": "stripe.com", "source_url": "x"}
        signals = [original]
        result = await resolver.resolve_batch(signals)

        assert "company_id" not in original
        assert "company_id" in result[0]
