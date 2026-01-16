"""
MCP OAuth Cleanup Task

Scheduled task to cleanup expired OAuth data:
- Authorization codes (expired or used)
- Refresh tokens (expired or revoked)
- Grace period tokens (expired)
"""

from melting.core.dao.mcp_oauth_dao import mcp_oauth_dao
from melting.infra.logging import app_logger


async def run_mcp_oauth_cleanup() -> None:
    """
    Cleanup expired MCP OAuth data.

    Called by scheduler:
    - Hourly: Authorization codes, grace period tokens
    - Daily: Expired/revoked tokens
    """
    app_logger.info("Starting MCP OAuth cleanup task...")

    # Cleanup expired/used authorization codes
    codes_deleted = await mcp_oauth_dao.cleanup_expired_codes()
    if codes_deleted > 0:
        app_logger.info(f"Deleted {codes_deleted} expired/used authorization codes")

    # Cleanup expired grace period tokens
    grace_cleared = await mcp_oauth_dao.cleanup_grace_period_tokens()
    if grace_cleared > 0:
        app_logger.info(f"Cleared {grace_cleared} expired grace period tokens")

    # Cleanup expired/revoked tokens (keep for 7 days after expiry)
    tokens_deleted = await mcp_oauth_dao.cleanup_expired_tokens(days_after_expiry=7)
    if tokens_deleted > 0:
        app_logger.info(f"Deleted {tokens_deleted} expired/revoked tokens")

    app_logger.info("MCP OAuth cleanup task completed")
