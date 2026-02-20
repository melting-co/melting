"""Tests for ATS registry functions."""

from unittest.mock import AsyncMock, patch

import pytest

from ats import ashby, dover, greenhouse, lever, yc
from ats.registry import close_all, detect, detect_on_page, get_by_type


class TestGetByType:
    def test_known_types(self):
        assert get_by_type("ashby") is ashby
        assert get_by_type("greenhouse") is greenhouse
        assert get_by_type("lever") is lever
        assert get_by_type("yc") is yc
        assert get_by_type("dover") is dover

    def test_unknown_type(self):
        assert get_by_type("unknown") is None


class TestDetectOnPage:
    @pytest.mark.asyncio
    async def test_detects_ats_in_iframe(self):
        page = AsyncMock()
        page.eval_on_selector_all = AsyncMock(side_effect=[
            ["https://jobs.ashbyhq.com/company"],  # iframes
        ])

        match = await detect_on_page(page)
        assert match is not None
        assert match.ats_type == "ashby"
        assert match.slug == "company"

    @pytest.mark.asyncio
    async def test_detects_ats_in_links(self):
        page = AsyncMock()
        page.eval_on_selector_all = AsyncMock(side_effect=[
            [],  # iframes - empty
            ["https://example.com", "https://jobs.lever.co/mycompany"],  # links
        ])

        match = await detect_on_page(page)
        assert match is not None
        assert match.ats_type == "lever"
        assert match.slug == "mycompany"

    @pytest.mark.asyncio
    async def test_no_ats_found(self):
        page = AsyncMock()
        page.eval_on_selector_all = AsyncMock(side_effect=[
            [],  # iframes
            ["https://example.com/careers"],  # links - no ATS
        ])

        match = await detect_on_page(page)
        assert match is None

    @pytest.mark.asyncio
    async def test_iframe_checked_before_links(self):
        page = AsyncMock()
        page.eval_on_selector_all = AsyncMock(side_effect=[
            ["https://jobs.ashbyhq.com/company"],  # iframes - match found
            # links should NOT be called
        ])

        match = await detect_on_page(page)
        assert match.ats_type == "ashby"
        # Only iframe selector was queried
        assert page.eval_on_selector_all.call_count == 1


class TestCloseAll:
    @pytest.mark.asyncio
    async def test_closes_all_clients(self):
        with patch.object(ashby.client, "close", new_callable=AsyncMock) as ashby_close, \
             patch.object(greenhouse.client, "close", new_callable=AsyncMock) as greenhouse_close, \
             patch.object(lever.client, "close", new_callable=AsyncMock) as lever_close, \
             patch.object(yc.client, "close", new_callable=AsyncMock) as yc_close, \
             patch.object(dover.client, "close", new_callable=AsyncMock) as dover_close:
            await close_all()

            ashby_close.assert_called_once()
            greenhouse_close.assert_called_once()
            lever_close.assert_called_once()
            yc_close.assert_called_once()
            dover_close.assert_called_once()
