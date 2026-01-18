"""
SignalsManager - Handles funding/hiring signals from scrapers.

Responsibilities:
- Receive signals from webhook
- Process signals (match to existing companies)
- Unlinked signals can be manually linked by users via "Find company" in UI
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.signals_dao import signals_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.infra.logging import app_logger


@dataclass
class SignalUploadResult:
    """Result of uploading signals."""

    status: str
    inserted: int
    duplicates_skipped: int


@dataclass
class SignalProcessResult:
    """Result of processing signals."""

    status: str
    processed: int
    linked: int
    unlinked: int
    failed: int
    errors: List[str] = field(default_factory=list)


class SignalsManager:
    """
    Manager for signal operations.

    Handles receiving signals from scrapers and matching them
    to existing companies. Unlinked signals can be manually
    linked by users via "Find company" in the UI.
    """

    async def receive_signals(
        self,
        source: str,
        signals: List[Dict[str, Any]],
    ) -> SignalUploadResult:
        """
        Receive signals from webhook and store them.

        Args:
            source: Signal source identifier (e.g., "techcrunch")
            signals: List of signal dicts

        Returns:
            SignalUploadResult with insert counts

        Raises:
            ValidationException: If signals list is invalid
        """
        if not signals:
            return SignalUploadResult(
                status="success",
                inserted=0,
                duplicates_skipped=0,
            )

        # Validate required fields
        for i, signal in enumerate(signals):
            required_fields = [
                "company_name",
                "category",
                "signal_type",
                "source_url",
                "title",
            ]
            missing = [f for f in required_fields if not signal.get(f)]
            if missing:
                raise ValidationException(
                    f"Signal {i} missing required fields: {', '.join(missing)}"
                )

        # Ensure source is set on all signals
        for signal in signals:
            signal["source"] = source

        # Bulk insert
        result = await signals_dao.bulk_insert_signals(signals)

        app_logger.info(
            f"Received {len(signals)} signals from {source}: "
            f"{result['inserted']} inserted, {result['duplicates_skipped']} duplicates"
        )

        return SignalUploadResult(
            status="success",
            inserted=result["inserted"],
            duplicates_skipped=result["duplicates_skipped"],
        )

    async def process_signals(self, limit: int = 100) -> SignalProcessResult:
        """
        Process unprocessed signals by matching to existing companies.

        For each unprocessed signal:
        1. If company_domain exists, try to find company by domain
        2. If not found, try to find by company_name
        3. Mark signal as processed (linked or unlinked)

        Unlinked signals can be manually linked by users via "Find company".

        Args:
            limit: Maximum number of signals to process

        Returns:
            SignalProcessResult with processing stats
        """
        signals = await signals_dao.get_unprocessed_signals(limit=limit)

        if not signals:
            return SignalProcessResult(
                status="success",
                processed=0,
                linked=0,
                unlinked=0,
                failed=0,
            )

        processed = 0
        linked = 0
        unlinked = 0
        failed = 0
        errors: List[str] = []

        for signal in signals:
            try:
                company_id = await self._process_single_signal(signal)

                processed += 1
                if company_id:
                    linked += 1
                else:
                    unlinked += 1

            except Exception as e:
                failed += 1
                error_msg = f"Failed to process signal {signal['id']}: {str(e)}"
                errors.append(error_msg)
                app_logger.error(error_msg)

                # Still mark as processed to avoid retry loops
                await signals_dao.mark_processed(signal["id"], company_id=None)

        app_logger.info(
            f"Processed {processed} signals: {linked} linked, {unlinked} unlinked, {failed} failed"
        )

        return SignalProcessResult(
            status="success",
            processed=processed,
            linked=linked,
            unlinked=unlinked,
            failed=failed,
            errors=errors,
        )

    async def _process_single_signal(
        self, signal: Dict[str, Any]
    ) -> Optional[str]:
        """
        Process a single signal by matching to an existing company.

        Only matches to existing companies - does not create new ones.
        Unlinked signals can be manually linked by users via "Find company".

        Returns:
            Company ID if matched, None otherwise
        """
        company_id: Optional[str] = None

        company_domain = signal.get("company_domain")
        company_name = signal.get("company_name")

        # Step 1: Try to find by domain
        if company_domain:
            company = await companies_dao.get_by_domain(company_domain)
            if company:
                company_id = company.id
                app_logger.debug(
                    f"Signal {signal['id']} matched company by domain: "
                    f"{company.name} ({company_id})"
                )

        # Step 2: Try to find by name
        if not company_id and company_name:
            company = await companies_dao.get_by_name(company_name)
            if company:
                company_id = company.id
                app_logger.debug(
                    f"Signal {signal['id']} matched company by name: "
                    f"{company.name} ({company_id})"
                )

        # Mark signal as processed with company link (or None if unlinked)
        await signals_dao.mark_processed(signal["id"], company_id)

        return company_id

    async def get_stats(self) -> Dict[str, Any]:
        """Get signal processing statistics."""
        return await signals_dao.get_stats()

    async def get_signal(self, signal_id: str) -> Dict[str, Any]:
        """
        Get signal by ID.

        Args:
            signal_id: Signal UUID

        Returns:
            Signal dict

        Raises:
            ValidationException: Empty signal_id
            ResourceNotFoundException: Signal not found
        """
        if not signal_id or not signal_id.strip():
            raise ValidationException("Signal ID is required")

        signal = await signals_dao.get_by_id(signal_id)
        if not signal:
            raise ResourceNotFoundException("Signal not found")

        return signal

    async def get_signals_for_company(
        self,
        company_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get signals linked to a company."""
        return await signals_dao.get_signals_for_company(company_id, limit=limit)

    async def get_recent_signals(
        self,
        user_id: str,
        days: int = 14,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get recent signals for the dashboard.

        Args:
            user_id: Current user ID (for marking tracked companies)
            days: Look back period (default 14)
            limit: Maximum number of signals to return

        Returns:
            List of signals formatted for frontend consumption
        """
        signals = await signals_dao.get_recent_signals(
            days=days,
            limit=limit,
            user_id=user_id,
        )

        # Transform to frontend format
        return [self._format_signal_for_frontend(s) for s in signals]

    def _format_signal_for_frontend(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format a signal dict for frontend consumption.

        Maps backend signal_type to frontend type and formats fields.
        """
        import json

        # Map signal_type to frontend type
        type_mapping = {
            "funding": "funding",
            "new_jobs": "hiring",
            "news": "news",
        }
        signal_type = type_mapping.get(signal.get("signal_type", ""), "news")

        # Extract description from data if available
        # Handle both dict and JSON string formats
        raw_data = signal.get("data")
        if isinstance(raw_data, str):
            try:
                data = json.loads(raw_data)
            except (json.JSONDecodeError, TypeError):
                data = {}
        else:
            data = raw_data or {}
        description = None
        if signal_type == "funding":
            parts = []
            if data.get("amount"):
                parts.append(f"${data['amount']}")
            if data.get("round"):
                parts.append(data["round"])
            if data.get("lead_investor"):
                parts.append(f"led by {data['lead_investor']}")
            description = " ".join(parts) if parts else None
        elif signal_type == "hiring":
            if data.get("open_positions"):
                count = data["open_positions"]
                description = f"{count} open position" if count == 1 else f"{count} open positions"

        return {
            "id": str(signal["id"]),
            "type": signal_type,
            "company_id": str(signal["company_id"]) if signal.get("company_id") else None,
            "company_name": signal.get("company_name") or "Unknown",
            "company_domain": signal.get("company_domain") or "",
            "title": signal.get("title") or "",
            "description": description,
            "date": str(signal["signal_date"]) if signal.get("signal_date") else str(signal.get("created_at", ""))[:10],
            "url": signal.get("source_url"),
            "isTracked": signal.get("is_tracked", False),
        }

    async def get_filtered_signals(
        self,
        user_id: str,
        days: int = 14,
        limit: int = 50,
        category: Optional[str] = None,
        signal_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get recent signals with optional filtering.

        Args:
            user_id: Current user ID (for marking tracked companies)
            days: Look back period (default 14)
            limit: Maximum number of signals to return
            category: Filter by category (company_funding, company_hiring, market_trend)
            signal_type: Filter by signal_type (funding, new_jobs, news)

        Returns:
            List of signals formatted for frontend/MCP consumption
        """
        signals = await signals_dao.get_filtered_signals(
            days=days,
            limit=limit,
            category=category,
            signal_type=signal_type,
            user_id=user_id,
        )

        return [self._format_signal_for_frontend(s) for s in signals]

    async def get_market_intelligence(
        self,
        days: int = 14,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """
        Get signals not linked to any company (general market intelligence).

        Args:
            days: Look back period (default 14)
            limit: Maximum number of signals to return

        Returns:
            List of signals formatted for consumption
        """
        signals = await signals_dao.get_market_intelligence(days=days, limit=limit)
        return [self._format_signal_for_frontend(s) for s in signals]

    async def get_hot_companies(
        self,
        days: int = 14,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """
        Get companies ranked by recent signal activity.

        Args:
            days: Look back period (default 14)
            limit: Maximum number of companies to return

        Returns:
            List of companies with signal counts, sorted by activity
        """
        companies = await signals_dao.get_hot_companies(days=days, limit=limit)

        # Format for MCP/frontend consumption
        return [
            {
                "company_id": str(c["company_id"]),
                "company_name": c["company_name"],
                "company_domain": c["company_domain"] or "",
                "industry": c["industry"] or "",
                "signal_count": c["signal_count"],
                "funding_count": c["funding_count"],
                "hiring_count": c["hiring_count"],
                "news_count": c["news_count"],
                "latest_signal_date": str(c["latest_signal_date"]) if c["latest_signal_date"] else None,
            }
            for c in companies
        ]

# Singleton instance
signals_manager = SignalsManager()
