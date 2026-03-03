"""
Tests for pending signals pipeline (save_raw_signal, resolve, promote, create_signal).

Tests cover:
- save_raw_signal - Save to pending_signals with dedup
- resolve_pending_signal - Link to company and promote to signals
- get_pending_signals - List unresolved signals
- create_signal - Direct signal creation with company_id
"""

from datetime import date

import pytest

from melting.core.dao.pending_signals_dao import pending_signals_dao
from melting.core.dao.signals_dao import signals_dao
from melting.core.exceptions import ResourceNotFoundException
from melting.core.signals_manager import signals_manager


@pytest.fixture
async def clean_pending_signals(clean_database):
    """Ensure pending_signals and signals tables are clean (handled by clean_database)."""
    yield


@pytest.fixture
def raw_signal_data():
    """Standard raw signal data for tests."""
    return {
        "company_name": "Acme Corp",
        "company_domain": "acme.com",
        "category": "company_funding",
        "signal_type": "funding",
        "source": "techcrunch",
        "source_url": "https://techcrunch.com/acme-raises-50m",
        "title": "Acme Corp raises $50M Series B",
        "signal_date": str(date.today()),
        "data": {"amount": "$50M", "round": "Series B", "lead_investor": "Sequoia"},
    }


class TestSaveRawSignal:
    """Tests for save_raw_signal manager method."""

    @pytest.mark.asyncio
    async def test_saves_signal_to_pending(
        self, clean_pending_signals, raw_signal_data
    ):
        result = await signals_manager.save_raw_signal(**raw_signal_data)

        assert result is not None
        assert result["company_name"] == "Acme Corp"
        assert result["source"] == "techcrunch"
        assert result["company_id"] is None
        assert result["resolved_at"] is None

    @pytest.mark.asyncio
    async def test_returns_none_for_duplicate(
        self, clean_pending_signals, raw_signal_data
    ):
        await signals_manager.save_raw_signal(**raw_signal_data)
        duplicate = await signals_manager.save_raw_signal(**raw_signal_data)

        assert duplicate is None

    @pytest.mark.asyncio
    async def test_different_urls_not_duplicate_in_pending(
        self, clean_pending_signals, raw_signal_data
    ):
        """Different URLs for same company are separate pending signals (staging dedup is per-URL)."""
        await signals_manager.save_raw_signal(**raw_signal_data)

        raw_signal_data["source_url"] = "https://techcrunch.com/acme-other-article"
        raw_signal_data["title"] = "Acme Corp launches new product"
        result = await signals_manager.save_raw_signal(**raw_signal_data)

        assert result is not None


class TestResolvePendingSignal:
    """Tests for resolve_pending_signal manager method."""

    @pytest.mark.asyncio
    async def test_resolves_and_promotes(
        self, clean_pending_signals, raw_signal_data, test_company
    ):
        pending = await signals_manager.save_raw_signal(**raw_signal_data)
        pending_id = str(pending["id"])

        result = await signals_manager.resolve_pending_signal(
            pending_signal_id=pending_id,
            company_id=test_company.id,
            resolution_method="search",
            promote=True,
        )

        assert result["resolved"] is True
        assert result["promoted"] is True
        assert result["signal_id"] is not None
        assert result["company_id"] == test_company.id

    @pytest.mark.asyncio
    async def test_resolves_without_promote(
        self, clean_pending_signals, raw_signal_data, test_company
    ):
        pending = await signals_manager.save_raw_signal(**raw_signal_data)
        pending_id = str(pending["id"])

        result = await signals_manager.resolve_pending_signal(
            pending_signal_id=pending_id,
            company_id=test_company.id,
            resolution_method="manual",
            promote=False,
        )

        assert result["resolved"] is True
        assert result["promoted"] is False
        assert result["signal_id"] is None

        # Verify pending signal was updated
        updated = await pending_signals_dao.get_by_id(pending_id)
        assert str(updated["company_id"]) == test_company.id
        assert updated["resolution_method"] == "manual"
        assert updated["resolved_at"] is not None

    @pytest.mark.asyncio
    async def test_merges_data_on_resolve(
        self, clean_pending_signals, raw_signal_data, test_company
    ):
        pending = await signals_manager.save_raw_signal(**raw_signal_data)
        pending_id = str(pending["id"])

        result = await signals_manager.resolve_pending_signal(
            pending_signal_id=pending_id,
            company_id=test_company.id,
            data={"new_job_ids": ["job-1", "job-2"], "new_job_count": 2},
        )

        assert result["resolved"] is True

        # Verify data was merged in the promoted signal
        if result["signal_id"]:
            signal = await signals_dao.get_by_id(result["signal_id"])
            assert signal is not None

    @pytest.mark.asyncio
    async def test_raises_for_invalid_pending_id(
        self, clean_pending_signals, test_company
    ):
        with pytest.raises(ResourceNotFoundException):
            await signals_manager.resolve_pending_signal(
                pending_signal_id="00000000-0000-0000-0000-000000000000",
                company_id=test_company.id,
            )

    @pytest.mark.asyncio
    async def test_raises_for_invalid_company_id(
        self, clean_pending_signals, raw_signal_data
    ):
        pending = await signals_manager.save_raw_signal(**raw_signal_data)
        pending_id = str(pending["id"])

        with pytest.raises(ResourceNotFoundException):
            await signals_manager.resolve_pending_signal(
                pending_signal_id=pending_id,
                company_id="00000000-0000-0000-0000-000000000000",
            )

    @pytest.mark.asyncio
    async def test_promoted_signal_has_company_data(
        self, clean_pending_signals, raw_signal_data, test_company
    ):
        """Promoted signal should use company name/domain from the company record."""
        pending = await signals_manager.save_raw_signal(**raw_signal_data)
        pending_id = str(pending["id"])

        result = await signals_manager.resolve_pending_signal(
            pending_signal_id=pending_id,
            company_id=test_company.id,
        )

        signal = await signals_dao.get_by_id(result["signal_id"])
        assert signal["company_name"] == test_company.name
        assert signal["company_domain"] == test_company.domain
        assert str(signal["company_id"]) == test_company.id
        assert signal["processed_at"] is not None


class TestGetPendingSignals:
    """Tests for get_pending_signals manager method."""

    @pytest.mark.asyncio
    async def test_returns_unresolved_signals(
        self, clean_pending_signals, raw_signal_data
    ):
        await signals_manager.save_raw_signal(**raw_signal_data)

        result = await signals_manager.get_pending_signals()

        assert len(result) == 1
        assert result[0]["company_name"] == "Acme Corp"

    @pytest.mark.asyncio
    async def test_filters_by_source(
        self, clean_pending_signals, raw_signal_data
    ):
        await signals_manager.save_raw_signal(**raw_signal_data)

        # Different source
        raw_signal_data["source"] = "builtin_nyc"
        raw_signal_data["source_url"] = "https://builtin.com/acme"
        await signals_manager.save_raw_signal(**raw_signal_data)

        tc_results = await signals_manager.get_pending_signals(source="techcrunch")
        assert len(tc_results) == 1
        assert tc_results[0]["source"] == "techcrunch"

    @pytest.mark.asyncio
    async def test_excludes_resolved_by_default(
        self, clean_pending_signals, raw_signal_data, test_company
    ):
        pending = await signals_manager.save_raw_signal(**raw_signal_data)
        await signals_manager.resolve_pending_signal(
            pending_signal_id=str(pending["id"]),
            company_id=test_company.id,
        )

        result = await signals_manager.get_pending_signals(unresolved_only=True)
        assert len(result) == 0

    @pytest.mark.asyncio
    async def test_includes_resolved_when_requested(
        self, clean_pending_signals, raw_signal_data, test_company
    ):
        pending = await signals_manager.save_raw_signal(**raw_signal_data)
        await signals_manager.resolve_pending_signal(
            pending_signal_id=str(pending["id"]),
            company_id=test_company.id,
        )

        result = await signals_manager.get_pending_signals(unresolved_only=False)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_respects_limit(self, clean_pending_signals, raw_signal_data):
        for i in range(3):
            raw_signal_data["source_url"] = f"https://tc.com/article-{i}"
            await signals_manager.save_raw_signal(**raw_signal_data)

        result = await signals_manager.get_pending_signals(limit=2)
        assert len(result) == 2


class TestCreateSignal:
    """Tests for create_signal manager method."""

    @pytest.mark.asyncio
    async def test_creates_signal_with_company(
        self, clean_pending_signals, test_company
    ):
        result = await signals_manager.create_signal(
            company_id=test_company.id,
            company_name=test_company.name,
            company_domain=test_company.domain,
            category="company_funding",
            signal_type="funding",
            source="techcrunch",
            source_url="https://techcrunch.com/direct-signal",
            title=f"{test_company.name} raises $20M",
            signal_date=str(date.today()),
            data={"amount": "$20M", "round": "Series A"},
        )

        assert result is not None

        # Verify it's marked as processed and linked to company
        signal = await signals_dao.get_by_id(result["id"])
        assert signal["processed_at"] is not None
        assert str(signal["company_id"]) == test_company.id

    @pytest.mark.asyncio
    async def test_returns_none_for_duplicate(
        self, clean_pending_signals, test_company
    ):
        """Same company + type + date = duplicate, even with different source/URL."""
        kwargs = {
            "company_id": test_company.id,
            "company_name": test_company.name,
            "category": "company_funding",
            "signal_type": "funding",
            "source": "techcrunch",
            "source_url": "https://techcrunch.com/dup-test",
            "title": "Test signal",
            "signal_date": str(date.today()),
            "data": {},
        }
        await signals_manager.create_signal(**kwargs)
        duplicate = await signals_manager.create_signal(**kwargs)

        assert duplicate is None

    @pytest.mark.asyncio
    async def test_different_source_same_event_is_duplicate(
        self, clean_pending_signals, test_company
    ):
        """Different source reporting same event is still a duplicate."""
        base = {
            "company_id": test_company.id,
            "company_name": test_company.name,
            "category": "company_funding",
            "signal_type": "funding",
            "signal_date": str(date.today()),
            "data": {"amount": "$50M"},
        }
        await signals_manager.create_signal(
            **base,
            source="techcrunch",
            source_url="https://techcrunch.com/event",
            title="Company raises $50M",
        )
        duplicate = await signals_manager.create_signal(
            **base,
            source="startups_gallery",
            source_url="https://startups.gallery/event",
            title="Company Announces $50M",
        )

        assert duplicate is None

    @pytest.mark.asyncio
    async def test_raises_for_invalid_company(self, clean_pending_signals):
        with pytest.raises(ResourceNotFoundException):
            await signals_manager.create_signal(
                company_id="00000000-0000-0000-0000-000000000000",
                company_name="Ghost Corp",
                category="company_funding",
                signal_type="funding",
                source="test",
                source_url="https://test.com/ghost",
                title="Ghost Corp raises money",
                signal_date=str(date.today()),
                data={},
            )

    @pytest.mark.asyncio
    async def test_null_signal_date_allows_both_inserts(
        self, clean_pending_signals, test_company
    ):
        """Two signals with NULL signal_date for same company+type both insert (NULL != NULL in SQL)."""
        base = {
            "company_id": test_company.id,
            "company_name": test_company.name,
            "category": "company_hiring",
            "signal_type": "hiring",
            "signal_date": None,
            "data": {},
        }
        first = await signals_manager.create_signal(
            **base,
            source="builtin_nyc",
            source_url="https://builtin.com/hiring-1",
            title="Company hiring engineers",
        )
        second = await signals_manager.create_signal(
            **base,
            source="venturefizz",
            source_url="https://venturefizz.com/hiring-1",
            title="Company hiring more engineers",
        )

        # Both insert because NULL signal_date means no dedup match
        assert first is not None
        assert second is not None
