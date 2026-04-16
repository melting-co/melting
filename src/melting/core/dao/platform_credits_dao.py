"""DAO for the platform_credits single-row table."""

from typing import Any, Dict

from melting.core.dao.base_dao import BaseDAO


class PlatformCreditsDAO(BaseDAO):
    """CRUD for the global platform credit balance."""

    async def get_balance(self) -> Dict[str, Any]:
        """Return current balance, initial balance, and updated_at."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT balance_cents, initial_balance_cents, updated_at "
                "FROM platform_credits WHERE id = 1"
            )
            if not row:
                return {"balance_cents": 0, "initial_balance_cents": 0, "updated_at": None}
            return dict(row)

        return await self._execute_query(query, "Failed to get platform credit balance")

    async def set_balance(self, balance_cents: int) -> Dict[str, Any]:
        """Set balance and initial_balance to the same value (admin top-up)."""
        async def query(conn):
            row = await conn.fetchrow(
                "UPDATE platform_credits "
                "SET balance_cents = $1, initial_balance_cents = $1, updated_at = NOW() "
                "WHERE id = 1 "
                "RETURNING balance_cents, initial_balance_cents, updated_at",
                balance_cents,
            )
            return dict(row)

        return await self._execute_query(query, "Failed to set platform credit balance")

    async def deduct(self, amount_cents: int) -> Dict[str, Any]:
        """Deduct from global balance. Returns balance + initial. Allows negative."""
        async def query(conn):
            row = await conn.fetchrow(
                "UPDATE platform_credits "
                "SET balance_cents = balance_cents - $1, updated_at = NOW() "
                "WHERE id = 1 "
                "RETURNING balance_cents, initial_balance_cents",
                amount_cents,
            )
            return dict(row)

        return await self._execute_query(query, "Failed to deduct platform credits")


platform_credits_dao = PlatformCreditsDAO()
