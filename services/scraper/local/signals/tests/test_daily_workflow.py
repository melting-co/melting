"""Tests for DailyWorkflow orchestrator."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from local.signals.company_resolver import CompanyResolver, ResolveResult
from local.signals.daily_workflow import DAILY_SOURCES, DailyWorkflow, SourceResult, WorkflowResult
from local.signals.state_manager import StateManager
from local.signals.upload import UploadError, UploadResult


def _make_signal(url: str, company: str = "Acme", domain: str = "acme.com") -> dict:
    return {
        "company_name": company,
        "company_domain": domain,
        "source_url": url,
        "category": "company_funding",
        "signal_type": "funding",
        "title": f"{company} raises",
        "source": "test",
    }


def _make_uploader(inserted: int = 2, duplicates: int = 0) -> MagicMock:
    uploader = MagicMock()
    uploader.upload = AsyncMock(
        return_value=UploadResult(status="success", inserted=inserted, duplicates_skipped=duplicates)
    )
    return uploader


def _make_resolver(company_id: str = "uuid-123") -> MagicMock:
    resolver = MagicMock(spec=CompanyResolver)
    resolver.resolve_batch = AsyncMock(
        side_effect=lambda signals: [
            {**s, "company_id": company_id} for s in signals
        ]
    )
    return resolver


def _make_workflow(
    state_dir: Path,
    uploader=None,
    resolver=None,
    dry_run: bool = False,
) -> DailyWorkflow:
    return DailyWorkflow(
        state_manager=StateManager(state_dir=state_dir),
        company_resolver=resolver or _make_resolver(),
        uploader=uploader or _make_uploader(),
        dry_run=dry_run,
        days=7,
        headless=True,
    )


class TestDailySourcesList:
    def test_contains_expected_sources(self) -> None:
        assert "techcrunch" in DAILY_SOURCES
        assert "a16z" in DAILY_SOURCES
        assert "startups_gallery" in DAILY_SOURCES
        assert len([s for s in DAILY_SOURCES if s.startswith("builtin_")]) == 8

    def test_excludes_unreliable_sources(self) -> None:
        assert "wellfound" not in DAILY_SOURCES
        assert "venturefizz" not in DAILY_SOURCES


class TestWorkflowResult:
    def test_exit_code_zero_when_all_succeed(self) -> None:
        result = WorkflowResult(
            source_results=[SourceResult(source="tc"), SourceResult(source="a16z")]
        )
        assert result.exit_code == 0

    def test_exit_code_one_when_partial_failure(self) -> None:
        result = WorkflowResult(
            source_results=[
                SourceResult(source="tc"),
                SourceResult(source="a16z", error="boom"),
            ]
        )
        assert result.exit_code == 1

    def test_exit_code_two_when_all_fail(self) -> None:
        result = WorkflowResult(
            source_results=[
                SourceResult(source="tc", error="boom"),
                SourceResult(source="a16z", error="boom"),
            ]
        )
        assert result.exit_code == 2

    def test_exit_code_zero_when_no_sources(self) -> None:
        result = WorkflowResult()
        assert result.exit_code == 0


class TestRunSource:
    @pytest.mark.asyncio
    async def test_unknown_source_returns_error(self, tmp_path: Path) -> None:
        workflow = _make_workflow(tmp_path)
        result = await workflow.run_source("nonexistent_source")

        assert not result.succeeded
        assert "Unknown source" in result.error

    @pytest.mark.asyncio
    async def test_scraper_failure_returns_error(self, tmp_path: Path) -> None:
        workflow = _make_workflow(tmp_path)

        with patch("local.signals.daily_workflow.run_scraper", new=AsyncMock(side_effect=Exception("network error"))):
            result = await workflow.run_source("techcrunch")

        assert not result.succeeded
        assert "Scrape failed" in result.error

    @pytest.mark.asyncio
    async def test_upload_failure_returns_error_without_updating_state(
        self, tmp_path: Path
    ) -> None:
        uploader = MagicMock()
        uploader.upload = AsyncMock(side_effect=UploadError("connection refused"))
        workflow = _make_workflow(tmp_path, uploader=uploader)

        signals = [_make_signal("https://tc.com/1"), _make_signal("https://tc.com/2")]
        with patch("local.signals.daily_workflow.run_scraper", new=AsyncMock(return_value=signals)):
            result = await workflow.run_source("techcrunch")

        assert not result.succeeded
        assert workflow.state_manager.load_state("techcrunch").seen_urls == {}

    @pytest.mark.asyncio
    async def test_filters_seen_signals(self, tmp_path: Path) -> None:
        workflow = _make_workflow(tmp_path)
        workflow.state_manager.mark_seen("techcrunch", [_make_signal("https://tc.com/old")])

        signals = [_make_signal("https://tc.com/old"), _make_signal("https://tc.com/new")]
        with patch("local.signals.daily_workflow.run_scraper", new=AsyncMock(return_value=signals)):
            result = await workflow.run_source("techcrunch")

        assert result.scraped == 2
        assert result.new_signals == 1

    @pytest.mark.asyncio
    async def test_resolves_companies(self, tmp_path: Path) -> None:
        resolver = _make_resolver(company_id="uuid-abc")
        workflow = _make_workflow(tmp_path, resolver=resolver)

        signals = [_make_signal("https://tc.com/1"), _make_signal("https://tc.com/2")]
        with patch("local.signals.daily_workflow.run_scraper", new=AsyncMock(return_value=signals)):
            result = await workflow.run_source("techcrunch")

        resolver.resolve_batch.assert_called_once()
        assert result.resolved == 2

    @pytest.mark.asyncio
    async def test_updates_state_after_upload(self, tmp_path: Path) -> None:
        workflow = _make_workflow(tmp_path)
        signals = [_make_signal("https://tc.com/1"), _make_signal("https://tc.com/2")]

        with patch("local.signals.daily_workflow.run_scraper", new=AsyncMock(return_value=signals)):
            await workflow.run_source("techcrunch")

        seen = workflow.state_manager.load_state("techcrunch").seen_urls
        assert "https://tc.com/1" in seen
        assert "https://tc.com/2" in seen

    @pytest.mark.asyncio
    async def test_no_new_signals_skips_upload(self, tmp_path: Path) -> None:
        uploader = _make_uploader()
        workflow = _make_workflow(tmp_path, uploader=uploader)
        workflow.state_manager.mark_seen("techcrunch", [_make_signal("https://tc.com/1")])

        with patch("local.signals.daily_workflow.run_scraper", new=AsyncMock(return_value=[_make_signal("https://tc.com/1")])):
            result = await workflow.run_source("techcrunch")

        uploader.upload.assert_not_called()
        assert result.new_signals == 0
        assert result.succeeded


class TestDryRun:
    @pytest.mark.asyncio
    async def test_dry_run_does_not_update_state(self, tmp_path: Path) -> None:
        workflow = _make_workflow(tmp_path, dry_run=True)
        signals = [_make_signal("https://tc.com/1")]

        with patch("local.signals.daily_workflow.run_scraper", new=AsyncMock(return_value=signals)):
            await workflow.run_source("techcrunch")

        assert workflow.state_manager.load_state("techcrunch").seen_urls == {}

    @pytest.mark.asyncio
    async def test_dry_run_passes_flag_to_uploader(self, tmp_path: Path) -> None:
        uploader = _make_uploader()
        workflow = _make_workflow(tmp_path, uploader=uploader, dry_run=True)
        signals = [_make_signal("https://tc.com/1")]

        with patch("local.signals.daily_workflow.run_scraper", new=AsyncMock(return_value=signals)):
            await workflow.run_source("techcrunch")

        _, kwargs = uploader.upload.call_args
        assert kwargs.get("dry_run") is True


class TestRun:
    @pytest.mark.asyncio
    async def test_source_failure_does_not_stop_other_sources(self, tmp_path: Path) -> None:
        workflow = _make_workflow(tmp_path)

        call_order = []

        async def mock_run_scraper(source, config, days, headless):
            call_order.append(source)
            if source == "techcrunch":
                raise Exception("network error")
            return [_make_signal(f"https://{source}.com/1")]

        with patch("local.signals.daily_workflow.run_scraper", new=mock_run_scraper):
            result = await workflow.run(sources=["techcrunch", "a16z"])

        assert "techcrunch" in result.failed_sources
        assert "a16z" not in result.failed_sources
        assert len(call_order) == 2

    @pytest.mark.asyncio
    async def test_run_uses_daily_sources_by_default(self, tmp_path: Path) -> None:
        workflow = _make_workflow(tmp_path)
        scraped_sources = []

        async def mock_run_scraper(source, config, days, headless):
            scraped_sources.append(source)
            return []

        with patch("local.signals.daily_workflow.run_scraper", new=mock_run_scraper):
            with patch.dict("os.environ", {"YC_EMAIL": "x", "YC_PASSWORD": "y"}):
                await workflow.run()

        assert set(scraped_sources) == set(DAILY_SOURCES)

    @pytest.mark.asyncio
    async def test_run_respects_source_filter(self, tmp_path: Path) -> None:
        workflow = _make_workflow(tmp_path)
        scraped_sources = []

        async def mock_run_scraper(source, config, days, headless):
            scraped_sources.append(source)
            return []

        with patch("local.signals.daily_workflow.run_scraper", new=mock_run_scraper):
            await workflow.run(sources=["techcrunch", "a16z"])

        assert scraped_sources == ["techcrunch", "a16z"]
