"""
SignalsManager - Handles funding/hiring signals from scrapers.

Responsibilities:
- Receive signals from webhook
- Process signals (match to existing companies)
- Unlinked signals can be manually linked by users via "Find company" in UI
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.pending_signals_dao import pending_signals_dao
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


@dataclass
class PaginatedSignalsResult:
    """Result of paginated signals query."""

    signals: List[Dict[str, Any]]
    total_count: int
    offset: int
    limit: int
    has_more: bool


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
        run_id: Optional[str] = None,
        run_type: str = "manual",
        client_metadata: Optional[Dict[str, Any]] = None,
    ) -> SignalUploadResult:
        """Receive signals from webhook and store them."""
        # Create run record if run_id provided
        if run_id:
            await signals_dao.create_scraper_run(
                run_id=run_id,
                source=source,
                run_type=run_type,
                client_metadata=client_metadata,
            )
            app_logger.info(f"Created scraper run {run_id} for source {source}")

        if not signals:
            # Update run with zero results if tracking
            if run_id:
                await signals_dao.update_scraper_run_upload_results(
                    run_id=run_id,
                    signals_scraped=0,
                    signals_uploaded=0,
                    duplicates_skipped=0,
                )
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

        # Update run with upload results if tracking
        if run_id:
            await signals_dao.update_scraper_run_upload_results(
                run_id=run_id,
                signals_scraped=len(signals),
                signals_uploaded=result["inserted"],
                duplicates_skipped=result["duplicates_skipped"],
            )

        return SignalUploadResult(
            status="success",
            inserted=result["inserted"],
            duplicates_skipped=result["duplicates_skipped"],
        )

    async def process_signals(
        self,
        limit: int = 100,
        run_id: Optional[str] = None,
    ) -> SignalProcessResult:
        """
        Process unprocessed signals by matching to existing companies.

        For each unprocessed signal:
        1. If company_domain exists, try to find company by domain
        2. If not found, try to find by company_name
        3. Mark signal as processed (linked or unlinked)

        Unlinked signals can be manually linked by users via "Find company".
        """
        signals = await signals_dao.get_unprocessed_signals(limit=limit)

        if not signals:
            # Update run with zero results if tracking
            if run_id:
                await signals_dao.update_scraper_run_process_results(
                    run_id=run_id,
                    processed=0,
                    linked=0,
                    unlinked=0,
                )
                await signals_dao.mark_scraper_run_completed(run_id)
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

        app_logger.info(
            f"Processed {processed} signals: {linked} linked, {unlinked} unlinked, {failed} failed"
        )

        # Update run with process results if tracking
        if run_id:
            await signals_dao.update_scraper_run_process_results(
                run_id=run_id,
                processed=processed,
                linked=linked,
                unlinked=unlinked,
            )
            if failed > 0:
                await signals_dao.mark_scraper_run_failed(
                    run_id, f"{failed} signals failed to process"
                )
            else:
                await signals_dao.mark_scraper_run_completed(run_id)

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

    async def get_daily_activity(
        self,
        user_id: str,
        days: int = 7,
    ) -> Dict[str, Any]:
        """
        Get daily activity summary for the activity tracker.

        Returns dict with today's breakdown, streak count, and per-day history.
        """
        rows = await signals_dao.get_daily_activity(user_id=user_id, days=days)

        # Build per-day breakdown
        day_map: Dict[str, Dict[str, int]] = {}
        for row in rows:
            d = str(row["activity_date"])
            if d not in day_map:
                day_map[d] = {}
            day_map[d][row["action_type"]] = row["count"]

        # Fill zero-activity days
        today = date.today()
        day_list = []
        for i in range(days - 1, -1, -1):
            d = today - timedelta(days=i)
            d_str = str(d)
            breakdown = day_map.get(d_str, {})
            total = sum(breakdown.values())
            day_list.append({
                "date": d_str,
                "total": total,
                "breakdown": breakdown,
            })

        # Compute streak (consecutive days with >= 1 action, from today backward)
        streak = 0
        for entry in reversed(day_list):
            if entry["total"] > 0:
                streak += 1
            else:
                break

        today_entry = day_list[-1] if day_list else {"total": 0, "breakdown": {}}

        return {
            "today": {
                "total": today_entry["total"],
                "breakdown": today_entry["breakdown"],
            },
            "streak": streak,
            "days": day_list,
        }

    async def get_source_stats(
        self,
        user_id: str,
        days: int = 30,
    ) -> List[Dict[str, Any]]:
        """Get signal counts grouped by source."""
        return await signals_dao.get_source_stats(days=days, user_id=user_id)

    async def get_signal(self, signal_id: str) -> Dict[str, Any]:
        """Get signal by ID."""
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
        """Get recent signals for the dashboard."""
        signals = await signals_dao.get_recent_signals(
            days=days,
            limit=limit,
            user_id=user_id,
        )

        # Transform to frontend format
        return [self.format_signal_for_frontend(s) for s in signals]

    def format_signal_for_frontend(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format a signal dict for frontend consumption.

        Maps backend signal_type to frontend type and formats fields.
        """
        import json

        # Map signal_type to frontend type
        type_mapping = {
            "funding": "funding",
            "hiring": "hiring",
            "news": "news",
        }
        signal_type = type_mapping.get(signal.get("signal_type", ""), "news")

        # Extract description from data if available
        # Handle dict, JSON string, and double-encoded JSON string formats
        raw_data = signal.get("data")
        if isinstance(raw_data, str):
            try:
                parsed = json.loads(raw_data)
                # Handle double-encoded JSONB (string stored as JSONB string)
                if isinstance(parsed, str):
                    parsed = json.loads(parsed)
                data = parsed if isinstance(parsed, dict) else {}
            except (json.JSONDecodeError, TypeError):
                data = {}
        else:
            data = raw_data or {}
        description = None
        if signal_type == "funding":
            parts = []
            if data.get("amount"):
                amount = data["amount"]
                parts.append(amount if str(amount).startswith("$") else f"${amount}")
            if data.get("round"):
                parts.append(data["round"])
            if data.get("lead_investor"):
                parts.append(f"led by {data['lead_investor']}")
            description = " ".join(parts) if parts else None
        elif signal_type == "hiring":
            # Different scrapers use different field names for job count
            count = data.get("job_count") or data.get("new_jobs_count") or data.get("open_positions")
            if count:
                description = f"{count} open position" if count == 1 else f"{count} open positions"

        return {
            "id": str(signal["id"]),
            "type": signal_type,
            "company_id": str(signal["company_id"]) if signal.get("company_id") else None,
            "company_name": signal.get("company_name") or "Unknown",
            "company_domain": signal.get("company_domain") or "",
            "logo_url": signal.get("logo_url"),
            "title": signal.get("title") or "",
            "description": description,
            "date": str(signal["signal_date"]) if signal.get("signal_date") else str(signal.get("created_at", ""))[:10],
            "url": signal.get("source_url"),
            "isTracked": signal.get("is_tracked", False),
            "source": signal.get("source"),
            "data": data,
        }

    async def get_filtered_signals(
        self,
        user_id: str,
        days: int = 14,
        limit: int = 50,
        offset: int = 0,
        category: Optional[str] = None,
        signal_type: Optional[str] = None,
        source: Optional[str] = None,
    ) -> PaginatedSignalsResult:
        """Get recent signals with optional filtering and pagination."""
        import asyncio

        # Fetch signals and count in parallel
        signals_task = signals_dao.get_filtered_signals(
            days=days,
            limit=limit,
            offset=offset,
            category=category,
            signal_type=signal_type,
            source=source,
            user_id=user_id,
        )
        count_task = signals_dao.get_filtered_signals_count(
            days=days,
            category=category,
            signal_type=signal_type,
            source=source,
        )

        signals, total_count = await asyncio.gather(signals_task, count_task)

        formatted_signals = [self.format_signal_for_frontend(s) for s in signals]

        return PaginatedSignalsResult(
            signals=formatted_signals,
            total_count=total_count,
            offset=offset,
            limit=limit,
            has_more=(offset + len(signals)) < total_count,
        )

    async def get_market_intelligence(
        self,
        days: int = 14,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """Get signals not linked to any company (general market intelligence)."""
        signals = await signals_dao.get_market_intelligence(days=days, limit=limit)
        return [self.format_signal_for_frontend(s) for s in signals]

    async def get_hot_companies(
        self,
        days: int = 14,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Get companies ranked by recent signal activity."""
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

    # =========================================================================
    # SCRAPER RUN TRACKING
    # =========================================================================

    async def get_scraper_runs(
        self,
        source: Optional[str] = None,
        status: Optional[str] = None,
        days: int = 7,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get scraper runs with optional filters."""
        return await signals_dao.get_scraper_runs(
            source=source,
            status=status,
            days=days,
            limit=limit,
        )

    async def get_scraper_run(self, run_id: str) -> Dict[str, Any]:
        """Get scraper run by ID."""
        run = await signals_dao.get_scraper_run_by_id(run_id)
        if not run:
            raise ResourceNotFoundException("Scraper run not found")
        return run

    async def get_scraper_run_stats(self, days: int = 30) -> Dict[str, Any]:
        """Get aggregate statistics for scraper runs."""
        return await signals_dao.get_scraper_run_stats(days=days)

    async def bulk_upsert_companies(
        self, companies: List[Dict[str, Any]]
    ) -> tuple[Dict[str, str], int]:
        """
        Bulk upsert companies for signal linking.

        Called by signals webhook when local resolver has enriched companies.
        Returns (domain->id map, created count).
        """
        domain_to_id: Dict[str, str] = {}
        created_count = 0

        for company_data in companies:
            domain = company_data.get("domain")
            if not domain:
                continue

            company = await companies_dao.upsert_by_domain(company_data)
            domain_to_id[domain.lower()] = company.id

            # Check if newly created (created_at == updated_at)
            if abs((company.created_at - company.updated_at).total_seconds()) < 1:
                created_count += 1

        return domain_to_id, created_count

    async def export_companies_for_cache(self) -> List[Dict[str, Any]]:
        """
        Export all companies for local cache sync.

        Returns full Apollo enrichment data for offline company matching.
        Used by local signal scraper to build company cache.
        """
        return await companies_dao.get_all_for_export()

    async def save_raw_signal(
        self,
        company_name: str,
        category: str,
        signal_type: str,
        source: str,
        source_url: str,
        title: str,
        company_domain: Optional[str] = None,
        signal_date: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Save a raw extracted signal to pending_signals table.

        Returns the inserted pending signal dict, or None if duplicate.
        """
        result = await pending_signals_dao.insert({
            "company_name": company_name,
            "company_domain": company_domain,
            "category": category,
            "signal_type": signal_type,
            "source": source,
            "source_url": source_url,
            "title": title,
            "signal_date": signal_date,
            "data": data,
        })

        if result:
            app_logger.info(
                f"Saved raw signal: {source} - {title} ({company_name})"
            )
        else:
            app_logger.info(
                f"Duplicate raw signal skipped: {source} - {source_url}"
            )

        return result

    async def resolve_pending_signal(
        self,
        pending_signal_id: str,
        company_id: str,
        resolution_method: str = "search",
        promote: bool = True,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Resolve a pending signal by linking to a company.

        1. Updates pending_signals record with company_id, resolved_at, resolution_method
        2. If promote=True: inserts into signals table (with company_id, marked as processed)
        3. Returns resolve result with signal_id if promoted
        """
        pending = await pending_signals_dao.get_by_id(pending_signal_id)
        if not pending:
            raise ResourceNotFoundException("Pending signal not found")

        # Verify company exists
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        app_logger.info(
            f"Resolving pending signal {pending_signal_id} -> "
            f"company {company.name} ({company_id}) via {resolution_method}"
        )

        signal_id = None
        if promote:
            # Atomic resolve + promote in one transaction
            result = await pending_signals_dao.resolve_and_promote(
                pending_signal_id=pending_signal_id,
                company_id=company_id,
                company_name=company.name,
                company_domain=company.domain,
                resolution_method=resolution_method,
                data_override=data,
            )
            if not result["pending_signal"]:
                raise ResourceNotFoundException("Pending signal not found during resolve")
            if result["signal"]:
                signal_id = str(result["signal"]["id"])
                app_logger.info(
                    f"Promoted pending signal {pending_signal_id} -> signal {signal_id}"
                )
        else:
            # Resolve only, no promotion
            resolved = await pending_signals_dao.resolve(
                pending_signal_id=pending_signal_id,
                company_id=company_id,
                resolution_method=resolution_method,
                data_override=data,
            )
            if not resolved:
                raise ResourceNotFoundException("Pending signal not found during resolve")

        return {
            "resolved": True,
            "signal_id": signal_id,
            "pending_signal_id": pending_signal_id,
            "company_id": company_id,
            "promoted": signal_id is not None,
        }

    async def get_pending_signals(
        self,
        source: Optional[str] = None,
        unresolved_only: bool = True,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get pending signals with optional filters."""
        return await pending_signals_dao.get_pending(
            source=source,
            unresolved_only=unresolved_only,
            limit=limit,
        )

    async def create_signal(
        self,
        company_id: str,
        company_name: str,
        category: str,
        signal_type: str,
        source: str,
        source_url: str,
        title: str,
        signal_date: str,
        data: Dict[str, Any],
        company_domain: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Create a fully-resolved signal directly in the signals table.

        Skips pending_signals — use when company_id is already known.
        Returns the inserted signal dict, or None if duplicate.
        """
        # Verify company exists
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        result = await signals_dao.insert_resolved_signal({
            "company_name": company_name,
            "company_domain": company_domain,
            "category": category,
            "signal_type": signal_type,
            "source": source,
            "source_url": source_url,
            "title": title,
            "signal_date": signal_date,
            "data": data,
            "company_id": company_id,
        })

        if result:
            app_logger.info(
                f"Created signal: {source} - {title} for {company_name} ({company_id})"
            )
        else:
            app_logger.info(
                f"Duplicate signal skipped: {source} - {source_url}"
            )

        return result


signals_manager = SignalsManager()
