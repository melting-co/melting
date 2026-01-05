"""Module tests for HuntManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.hunt_manager import HuntManager


class TestHuntManagerHuntState:
    """Test hunt state tracking functionality (last_hunted_at, hunt_in_progress)"""

    @pytest.mark.asyncio
    async def test_update_last_hunted_at_success(self):
        """Test updating last_hunted_at timestamp after hunt completion"""
        manager = HuntManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.update_last_hunted_at = AsyncMock(return_value={
                "company_id": "company-123",
                "last_hunted_at": datetime.utcnow(),
            })

            # Should not raise
            await manager.update_last_hunted_at("user-123", "company-123")

            mock_dao.update_last_hunted_at.assert_called_once_with(
                "user-123", "company-123"
            )

    @pytest.mark.asyncio
    async def test_is_hunt_in_progress_returns_true(self):
        """Test checking if hunt is in progress returns True when set"""
        manager = HuntManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.is_hunt_in_progress = AsyncMock(return_value=True)

            result = await manager.is_hunt_in_progress("user-123", "company-123")

            assert result is True
            mock_dao.is_hunt_in_progress.assert_called_once_with(
                "user-123", "company-123"
            )

    @pytest.mark.asyncio
    async def test_is_hunt_in_progress_returns_false(self):
        """Test checking if hunt is in progress returns False when not set"""
        manager = HuntManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.is_hunt_in_progress = AsyncMock(return_value=False)

            result = await manager.is_hunt_in_progress("user-123", "company-123")

            assert result is False

    @pytest.mark.asyncio
    async def test_set_hunt_in_progress_true(self):
        """Test setting hunt in progress flag to True"""
        manager = HuntManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.set_hunt_in_progress = AsyncMock(return_value=None)

            await manager.set_hunt_in_progress("user-123", "company-123", True)

            mock_dao.set_hunt_in_progress.assert_called_once_with(
                "user-123", "company-123", True
            )

    @pytest.mark.asyncio
    async def test_set_hunt_in_progress_false(self):
        """Test clearing hunt in progress flag"""
        manager = HuntManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.set_hunt_in_progress = AsyncMock(return_value=None)

            await manager.set_hunt_in_progress("user-123", "company-123", False)

            mock_dao.set_hunt_in_progress.assert_called_once_with(
                "user-123", "company-123", False
            )
