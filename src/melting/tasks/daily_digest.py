"""Daily Digest - scheduled job for generating and sending daily digests."""

from melting.core.digest_manager import digest_manager
from melting.infra.logging import app_logger


async def run_daily_digest():
    """Generate and send daily digests for all users."""
    app_logger.info("Starting daily digest generation")
    result = await digest_manager.send_all_digests()
    app_logger.info(
        f"Daily digest complete: {result['sent']} sent, "
        f"{result['failed']} failed, {result['skipped']} skipped "
        f"out of {result['total']} users"
    )
