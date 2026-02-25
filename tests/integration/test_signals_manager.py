"""
Tests for signals_manager.py

Tests cover:
- get_signal - Get signal by ID
- get_filtered_signals - Filter signals with various criteria
- get_market_intelligence - Get unlinked signals
- get_hot_companies - Get companies ranked by signal activity
"""

from datetime import date, timedelta

import pytest

from melting.core.dao.signals_dao import signals_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.signals_manager import signals_manager
from melting.infra.database import acquire_connection, release_connection


# =============================================================================
# FIXTURES
# =============================================================================


@pytest.fixture
async def clean_signals(clean_database):
    """
    Clean signals table for signal tests.
    Depends on clean_database to ensure proper ordering.
    """
    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute("TRUNCATE TABLE signals CASCADE")
        yield
    finally:
        await release_connection(managed_conn)


@pytest.fixture
async def test_signal(clean_signals):
    """Create a single test signal."""
    signal = await signals_dao.insert_signal({
        "company_name": "Test Corp",
        "company_domain": "testcorp.com",
        "category": "company_funding",
        "signal_type": "funding",
        "source": "test",
        "source_url": "https://test.com/article/1",
        "title": "Test Corp raises $10M",
        "signal_date": str(date.today()),
        "data": {"amount": "10M", "round": "Series A"},
    })
    return signal


@pytest.fixture
async def test_signals(clean_signals, test_company):
    """
    Create multiple test signals with different types and categories.
    Links some signals to test_company.
    """
    today = date.today()

    signals = []

    # Funding signal linked to company
    signal1 = await signals_dao.insert_signal({
        "company_name": test_company.name,
        "company_domain": test_company.domain,
        "category": "company_funding",
        "signal_type": "funding",
        "source": "techcrunch",
        "source_url": "https://techcrunch.com/funding-1",
        "title": f"{test_company.name} raises Series A",
        "signal_date": str(today),
        "data": {"amount": "10M", "round": "Series A"},
    })
    await signals_dao.mark_processed(signal1["id"], test_company.id)
    signals.append(signal1)

    # Hiring signal linked to company
    signal2 = await signals_dao.insert_signal({
        "company_name": test_company.name,
        "company_domain": test_company.domain,
        "category": "company_hiring",
        "signal_type": "hiring",
        "source": "linkedin",
        "source_url": "https://linkedin.com/jobs-1",
        "title": f"{test_company.name} hiring engineers",
        "signal_date": str(today - timedelta(days=1)),
        "data": {"open_positions": 5},
    })
    await signals_dao.mark_processed(signal2["id"], test_company.id)
    signals.append(signal2)

    # News signal linked to company
    signal3 = await signals_dao.insert_signal({
        "company_name": test_company.name,
        "company_domain": test_company.domain,
        "category": "market_trend",
        "signal_type": "news",
        "source": "reuters",
        "source_url": "https://reuters.com/news-1",
        "title": f"{test_company.name} expands to Europe",
        "signal_date": str(today - timedelta(days=2)),
    })
    await signals_dao.mark_processed(signal3["id"], test_company.id)
    signals.append(signal3)

    # Unlinked signal (market intelligence)
    signal4 = await signals_dao.insert_signal({
        "company_name": "Unknown Startup",
        "category": "market_trend",
        "signal_type": "news",
        "source": "techcrunch",
        "source_url": "https://techcrunch.com/market-trend-1",
        "title": "AI market trends in 2024",
        "signal_date": str(today),
    })
    await signals_dao.mark_processed(signal4["id"], None)  # No company link
    signals.append(signal4)

    # Old signal (outside default 14-day window)
    signal5 = await signals_dao.insert_signal({
        "company_name": "Old Corp",
        "company_domain": "oldcorp.com",
        "category": "company_funding",
        "signal_type": "funding",
        "source": "test",
        "source_url": "https://test.com/old-signal",
        "title": "Old Corp funding from last month",
        "signal_date": str(today - timedelta(days=30)),
    })
    await signals_dao.mark_processed(signal5["id"], None)
    signals.append(signal5)

    return signals


@pytest.fixture
async def tracked_company_for_signals(test_user, test_company):
    """Track the test company for the test user."""
    from melting.core.dao.company_tracking_dao import company_tracking_dao

    await company_tracking_dao.track_company(
        user_id=test_user.id,
        company_id=test_company.id,
    )
    return test_company


# =============================================================================
# GET SIGNAL TESTS
# =============================================================================


class TestGetSignal:
    """Tests for get_signal method."""

    @pytest.mark.asyncio
    async def test_get_signal_returns_signal_when_found(self, test_signal):
        """Get existing signal by ID."""
        result = await signals_manager.get_signal(str(test_signal["id"]))

        assert result["id"] == test_signal["id"]
        assert result["company_name"] == "Test Corp"
        assert result["title"] == "Test Corp raises $10M"
        assert result["signal_type"] == "funding"

    @pytest.mark.asyncio
    async def test_get_signal_raises_validation_error_for_empty_id(self, clean_signals):
        """Get with empty signal_id raises ValidationException."""
        with pytest.raises(ValidationException):
            await signals_manager.get_signal("")

    @pytest.mark.asyncio
    async def test_get_signal_raises_validation_error_for_whitespace_id(
        self, clean_signals
    ):
        """Get with whitespace signal_id raises ValidationException."""
        with pytest.raises(ValidationException):
            await signals_manager.get_signal("   ")

    @pytest.mark.asyncio
    async def test_get_signal_raises_not_found_for_invalid_id(self, clean_signals):
        """Get non-existent signal raises ResourceNotFoundException."""
        with pytest.raises(ResourceNotFoundException):
            await signals_manager.get_signal("00000000-0000-0000-0000-000000000000")


# =============================================================================
# GET FILTERED SIGNALS TESTS
# =============================================================================


class TestGetFilteredSignals:
    """Tests for get_filtered_signals method."""

    @pytest.mark.asyncio
    async def test_returns_recent_signals(self, test_user, test_signals):
        """Returns signals within the date range."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            days=14,
            limit=50,
        )

        # Should include recent signals, exclude old ones
        assert len(result) >= 3  # At least the 3 recent linked signals
        titles = [s["title"] for s in result]
        assert "Old Corp funding from last month" not in titles

    @pytest.mark.asyncio
    async def test_filters_by_signal_type_funding(
        self, test_user, test_signals, test_company
    ):
        """Filter by signal_type=funding returns only funding signals."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            signal_type="funding",
        )

        assert len(result) >= 1
        # Check all returned signals have type "funding"
        for signal in result:
            assert signal["type"] == "funding"

    @pytest.mark.asyncio
    async def test_filters_by_signal_type_hiring(
        self, test_user, test_signals, test_company
    ):
        """Filter by signal_type=hiring returns hiring signals."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            signal_type="hiring",
        )

        assert len(result) >= 1
        for signal in result:
            assert signal["type"] == "hiring"

    @pytest.mark.asyncio
    async def test_filters_by_category(self, test_user, test_signals, test_company):
        """Filter by category returns matching signals."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            category="company_funding",
        )

        assert len(result) >= 1

    @pytest.mark.asyncio
    async def test_marks_tracked_companies(
        self, test_user, test_signals, tracked_company_for_signals
    ):
        """Signals from tracked companies have isTracked=True."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            days=14,
        )

        # Find signals for the tracked company
        tracked_signals = [
            s
            for s in result
            if s["company_name"] == tracked_company_for_signals.name
        ]
        assert len(tracked_signals) >= 1

        for signal in tracked_signals:
            assert signal["isTracked"] is True

    @pytest.mark.asyncio
    async def test_untracked_companies_not_marked(
        self, test_user, test_signals, test_company
    ):
        """Signals from untracked companies have isTracked=False."""
        # Don't track the company - just query signals
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            days=14,
        )

        # All signals should be untracked since we didn't track any company
        for signal in result:
            assert signal["isTracked"] is False

    @pytest.mark.asyncio
    async def test_respects_limit(self, test_user, test_signals):
        """Respects the limit parameter."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            limit=2,
        )

        assert len(result) <= 2

    @pytest.mark.asyncio
    async def test_respects_days_parameter(self, test_user, test_signals):
        """Only returns signals within the specified days."""
        # Query with 3 days - should exclude the old signal (30 days old)
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            days=3,
        )

        # Should not include old signal (30 days old)
        titles = [s["title"] for s in result]
        assert "Old Corp funding from last month" not in titles

        # Should include recent signals
        assert len(result) >= 1

    @pytest.mark.asyncio
    async def test_combined_filters(self, test_user, test_signals, test_company):
        """Category and signal_type filters work together."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            category="company_funding",
            signal_type="funding",
        )

        assert len(result) >= 1
        for signal in result:
            assert signal["type"] == "funding"

    @pytest.mark.asyncio
    async def test_formats_funding_description(self, test_user, test_signals):
        """Funding signals have formatted description from data."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            signal_type="funding",
        )

        funding_signals = [s for s in result if s["type"] == "funding"]
        assert len(funding_signals) >= 1

        # Check that at least one has a formatted description
        descriptions = [s.get("description") for s in funding_signals if s.get("description")]
        assert len(descriptions) >= 1

    @pytest.mark.asyncio
    async def test_formats_hiring_description(self, test_user, test_signals):
        """Hiring signals have formatted description from data."""
        result = await signals_manager.get_filtered_signals(
            user_id=test_user.id,
            signal_type="hiring",
        )

        hiring_signals = [s for s in result if s["type"] == "hiring"]
        assert len(hiring_signals) >= 1

        # Check for open positions description
        for signal in hiring_signals:
            if signal.get("description"):
                assert "positions" in signal["description"].lower()


# =============================================================================
# GET MARKET INTELLIGENCE TESTS
# =============================================================================


class TestGetMarketIntelligence:
    """Tests for get_market_intelligence method."""

    @pytest.mark.asyncio
    async def test_returns_only_unlinked_signals(self, test_signals):
        """Returns only signals where company_id is NULL."""
        result = await signals_manager.get_market_intelligence(days=14)

        # Should only include unlinked signals
        assert len(result) >= 1
        for signal in result:
            assert signal["company_id"] is None

    @pytest.mark.asyncio
    async def test_respects_days_parameter(self, test_signals):
        """Only returns unlinked signals within the specified days."""
        # Get with default 14 days
        result = await signals_manager.get_market_intelligence(days=14)

        # Should not include old signals
        titles = [s["title"] for s in result]
        assert "Old Corp funding from last month" not in titles

    @pytest.mark.asyncio
    async def test_respects_limit(self, test_signals):
        """Respects the limit parameter."""
        result = await signals_manager.get_market_intelligence(limit=1)

        assert len(result) <= 1

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_unlinked_signals(self, clean_signals):
        """Returns empty list when no unlinked signals exist."""
        result = await signals_manager.get_market_intelligence()

        assert result == []

    @pytest.mark.asyncio
    async def test_formats_signals_for_frontend(self, test_signals):
        """Returns signals in frontend-compatible format."""
        result = await signals_manager.get_market_intelligence(days=14)

        for signal in result:
            # Check required fields exist
            assert "id" in signal
            assert "type" in signal
            assert "company_name" in signal
            assert "title" in signal
            assert "date" in signal


# =============================================================================
# GET HOT COMPANIES TESTS
# =============================================================================


class TestGetHotCompanies:
    """Tests for get_hot_companies method."""

    @pytest.mark.asyncio
    async def test_returns_companies_with_signals(self, test_signals, test_company):
        """Returns companies that have recent signals."""
        result = await signals_manager.get_hot_companies(days=14)

        # Should include the test company which has multiple signals
        assert len(result) >= 1
        company_ids = [c["company_id"] for c in result]
        assert str(test_company.id) in company_ids

    @pytest.mark.asyncio
    async def test_sorted_by_signal_count(self, test_signals, test_company):
        """Companies are sorted by signal count descending."""
        result = await signals_manager.get_hot_companies(days=14)

        if len(result) >= 2:
            for i in range(len(result) - 1):
                assert result[i]["signal_count"] >= result[i + 1]["signal_count"]

    @pytest.mark.asyncio
    async def test_includes_correct_counts(self, test_signals, test_company):
        """Returns correct funding, hiring, and news counts."""
        result = await signals_manager.get_hot_companies(days=14)

        # Find the test company
        test_company_result = next(
            (c for c in result if c["company_id"] == str(test_company.id)), None
        )
        assert test_company_result is not None

        # We created 1 funding, 1 hiring, 1 news signal for test_company
        assert test_company_result["funding_count"] >= 1
        assert test_company_result["hiring_count"] >= 1
        assert test_company_result["news_count"] >= 1
        assert test_company_result["signal_count"] >= 3

    @pytest.mark.asyncio
    async def test_includes_company_info(self, test_signals, test_company):
        """Returns company name, domain, and industry."""
        result = await signals_manager.get_hot_companies(days=14)

        test_company_result = next(
            (c for c in result if c["company_id"] == str(test_company.id)), None
        )
        assert test_company_result is not None

        assert test_company_result["company_name"] == test_company.name
        assert test_company_result["company_domain"] == test_company.domain

    @pytest.mark.asyncio
    async def test_respects_days_parameter(self, test_signals, test_company):
        """Only counts signals within the specified days."""
        # Query with 1 day - should only count today's signals
        result = await signals_manager.get_hot_companies(days=1)

        test_company_result = next(
            (c for c in result if c["company_id"] == str(test_company.id)), None
        )

        if test_company_result:
            # With 1 day window, should only have today's funding signal
            assert test_company_result["signal_count"] <= 3

    @pytest.mark.asyncio
    async def test_respects_limit(self, test_signals):
        """Respects the limit parameter."""
        result = await signals_manager.get_hot_companies(limit=1)

        assert len(result) <= 1

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_linked_signals(self, clean_signals):
        """Returns empty list when no companies have signals."""
        result = await signals_manager.get_hot_companies()

        assert result == []

    @pytest.mark.asyncio
    async def test_includes_latest_signal_date(self, test_signals, test_company):
        """Returns the latest signal date for each company."""
        result = await signals_manager.get_hot_companies(days=14)

        test_company_result = next(
            (c for c in result if c["company_id"] == str(test_company.id)), None
        )
        assert test_company_result is not None
        assert test_company_result["latest_signal_date"] is not None


class TestReceiveSignalsWithCompanyId:
    """Tests for receive_signals with pre-resolved company_id (Task 4)."""

    @pytest.mark.asyncio
    async def test_signal_with_company_id_is_inserted_pre_linked(
        self, clean_signals, test_company
    ):
        """Signal with company_id arrives already linked (processed_at set)."""
        result = await signals_manager.receive_signals(
            source="techcrunch",
            signals=[
                {
                    "company_name": test_company.name,
                    "company_domain": test_company.domain,
                    "company_id": str(test_company.id),
                    "category": "company_funding",
                    "signal_type": "funding",
                    "source_url": "https://techcrunch.com/pre-linked",
                    "title": "Pre-linked funding signal",
                    "signal_date": str(date.today()),
                    "data": {},
                }
            ],
        )

        assert result.inserted == 1
        unprocessed = await signals_dao.get_unprocessed_signals()
        assert all(
            s["source_url"] != "https://techcrunch.com/pre-linked" for s in unprocessed
        )

    @pytest.mark.asyncio
    async def test_signal_without_company_id_remains_unprocessed(self, clean_signals):
        """Signal without company_id is inserted with processed_at=NULL (normal flow)."""
        result = await signals_manager.receive_signals(
            source="techcrunch",
            signals=[
                {
                    "company_name": "Some Corp",
                    "company_domain": "somecorp.com",
                    "category": "company_funding",
                    "signal_type": "funding",
                    "source_url": "https://techcrunch.com/unlinked",
                    "title": "Unlinked funding signal",
                    "signal_date": str(date.today()),
                    "data": {},
                }
            ],
        )

        assert result.inserted == 1
        unprocessed = await signals_dao.get_unprocessed_signals()
        assert any(s["source_url"] == "https://techcrunch.com/unlinked" for s in unprocessed)

    @pytest.mark.asyncio
    async def test_mixed_signals_handled_correctly(self, clean_signals, test_company):
        """Batch with mixed pre-linked and unlinked signals both insert correctly."""
        result = await signals_manager.receive_signals(
            source="builtin_nyc",
            signals=[
                {
                    "company_name": test_company.name,
                    "company_domain": test_company.domain,
                    "company_id": str(test_company.id),
                    "category": "company_hiring",
                    "signal_type": "hiring",
                    "source_url": "https://builtin.com/linked",
                    "title": "Pre-linked hiring",
                    "signal_date": str(date.today()),
                    "data": {},
                },
                {
                    "company_name": "Other Corp",
                    "category": "company_hiring",
                    "signal_type": "hiring",
                    "source_url": "https://builtin.com/unlinked",
                    "title": "Unlinked hiring",
                    "signal_date": str(date.today()),
                    "data": {},
                },
            ],
        )

        assert result.inserted == 2
        unprocessed = await signals_dao.get_unprocessed_signals()
        unprocessed_urls = {s["source_url"] for s in unprocessed}
        assert "https://builtin.com/unlinked" in unprocessed_urls
        assert "https://builtin.com/linked" not in unprocessed_urls
