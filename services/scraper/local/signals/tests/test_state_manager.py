"""Tests for StateManager."""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from local.signals.state_manager import SourceState, StateManager


@pytest.fixture
def state_dir(tmp_path: Path) -> Path:
    return tmp_path / "state"


@pytest.fixture
def manager(state_dir: Path) -> StateManager:
    return StateManager(state_dir=state_dir)


def _make_signal(url: str, company: str = "Acme") -> dict:
    return {
        "source_url": url,
        "company_name": company,
        "title": f"Signal from {company}",
    }


class TestLoadSave:
    def test_load_missing_returns_empty_state(self, manager: StateManager) -> None:
        state = manager.load_state("techcrunch")
        assert state.source == "techcrunch"
        assert state.seen_urls == {}
        assert state.last_run_at is None

    def test_roundtrip(self, manager: StateManager) -> None:
        state = SourceState(
            source="a16z",
            last_run_at="2026-02-24T08:00:00Z",
            seen_urls={"https://a16z.com/1": "2026-02-20"},
        )
        manager.save_state("a16z", state)
        loaded = manager.load_state("a16z")

        assert loaded.source == "a16z"
        assert loaded.last_run_at == "2026-02-24T08:00:00Z"
        assert loaded.seen_urls == {"https://a16z.com/1": "2026-02-20"}

    def test_load_corrupted_file_returns_empty_state(
        self, manager: StateManager, state_dir: Path
    ) -> None:
        state_dir.mkdir(parents=True, exist_ok=True)
        (state_dir / "techcrunch.json").write_text("not valid json{{{")
        state = manager.load_state("techcrunch")
        assert state.source == "techcrunch"
        assert state.seen_urls == {}

    def test_save_is_atomic(self, manager: StateManager) -> None:
        """State file should be written atomically — no .tmp file left behind."""
        state = SourceState(source="yc", seen_urls={"https://yc.com/1": "2026-02-24"})
        manager.save_state("yc", state)

        tmp_files = list(manager.state_dir.glob("*.tmp"))
        assert tmp_files == [], f"Unexpected temp files: {tmp_files}"


class TestGetNewSignals:
    def test_all_new_when_no_state(self, manager: StateManager) -> None:
        signals = [_make_signal("https://tc.com/1"), _make_signal("https://tc.com/2")]
        new = manager.get_new_signals("techcrunch", signals)
        assert len(new) == 2

    def test_filters_seen_urls(self, manager: StateManager) -> None:
        state = SourceState(
            source="techcrunch",
            seen_urls={"https://tc.com/1": "2026-02-20"},
        )
        manager.save_state("techcrunch", state)

        signals = [_make_signal("https://tc.com/1"), _make_signal("https://tc.com/2")]
        new = manager.get_new_signals("techcrunch", signals)
        assert len(new) == 1
        assert new[0]["source_url"] == "https://tc.com/2"

    def test_signal_without_url_is_always_new(self, manager: StateManager) -> None:
        state = SourceState(source="builtin_nyc", seen_urls={})
        manager.save_state("builtin_nyc", state)

        signals = [{"company_name": "Acme", "title": "Hiring"}]  # no source_url
        new = manager.get_new_signals("builtin_nyc", signals)
        assert len(new) == 1

    def test_empty_signals_returns_empty(self, manager: StateManager) -> None:
        new = manager.get_new_signals("techcrunch", [])
        assert new == []


class TestMarkSeen:
    def test_adds_urls_with_today(self, manager: StateManager) -> None:
        signals = [_make_signal("https://tc.com/1"), _make_signal("https://tc.com/2")]
        manager.mark_seen("techcrunch", signals)

        state = manager.load_state("techcrunch")
        today = date.today().isoformat()
        assert state.seen_urls["https://tc.com/1"] == today
        assert state.seen_urls["https://tc.com/2"] == today

    def test_updates_last_run_at(self, manager: StateManager) -> None:
        manager.mark_seen("techcrunch", [_make_signal("https://tc.com/1")])
        state = manager.load_state("techcrunch")
        assert state.last_run_at is not None

    def test_preserves_existing_urls(self, manager: StateManager) -> None:
        existing = SourceState(
            source="techcrunch",
            seen_urls={"https://tc.com/old": "2026-02-01"},
        )
        manager.save_state("techcrunch", existing)

        manager.mark_seen("techcrunch", [_make_signal("https://tc.com/new")])
        state = manager.load_state("techcrunch")
        assert "https://tc.com/old" in state.seen_urls
        assert "https://tc.com/new" in state.seen_urls

    def test_signals_without_url_are_ignored(self, manager: StateManager) -> None:
        signals = [{"company_name": "Acme", "title": "Hiring"}]
        manager.mark_seen("techcrunch", signals)
        state = manager.load_state("techcrunch")
        assert state.seen_urls == {}


class TestPruneOldEntries:
    def test_removes_entries_older_than_threshold(self, manager: StateManager) -> None:
        old_date = (date.today() - timedelta(days=91)).isoformat()
        recent_date = (date.today() - timedelta(days=10)).isoformat()

        state = SourceState(
            source="techcrunch",
            seen_urls={
                "https://tc.com/old": old_date,
                "https://tc.com/recent": recent_date,
            },
        )

        pruned = manager.prune_old_entries(state, max_age_days=90)
        assert "https://tc.com/old" not in pruned.seen_urls
        assert "https://tc.com/recent" in pruned.seen_urls

    def test_keeps_entries_within_threshold(self, manager: StateManager) -> None:
        today = date.today().isoformat()
        state = SourceState(
            source="techcrunch",
            seen_urls={"https://tc.com/1": today},
        )
        pruned = manager.prune_old_entries(state, max_age_days=90)
        assert "https://tc.com/1" in pruned.seen_urls

    def test_does_not_mutate_input_state(self, manager: StateManager) -> None:
        old_date = (date.today() - timedelta(days=100)).isoformat()
        state = SourceState(
            source="techcrunch",
            seen_urls={"https://tc.com/old": old_date},
        )
        pruned = manager.prune_old_entries(state)
        assert "https://tc.com/old" in state.seen_urls
        assert "https://tc.com/old" not in pruned.seen_urls


class TestResetState:
    def test_reset_single_source(self, manager: StateManager) -> None:
        manager.mark_seen("techcrunch", [_make_signal("https://tc.com/1")])
        manager.mark_seen("a16z", [_make_signal("https://a16z.com/1")])

        manager.reset_state("techcrunch")

        assert manager.load_state("techcrunch").seen_urls == {}
        assert manager.load_state("a16z").seen_urls != {}

    def test_reset_all_sources(self, manager: StateManager) -> None:
        manager.mark_seen("techcrunch", [_make_signal("https://tc.com/1")])
        manager.mark_seen("a16z", [_make_signal("https://a16z.com/1")])

        manager.reset_state()

        assert manager.load_state("techcrunch").seen_urls == {}
        assert manager.load_state("a16z").seen_urls == {}

    def test_reset_nonexistent_source_is_silent(self, manager: StateManager) -> None:
        manager.reset_state("nonexistent")  # should not raise
