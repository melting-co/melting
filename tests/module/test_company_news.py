"""
Unit tests for CompanyManager news discovery and processing.

Tests:
- queue_news_discovery: queues job, handles cooldown, in_progress, no_domain
- process_news_crawl_result: upserts articles, publishes SSE event
- handle_news_crawl_failure: updates status, publishes SSE failure event
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.company.company_manager import CompanyManager


class TestQueueNewsDiscovery:
    """Test queue_news_discovery method."""

    @pytest.mark.asyncio
    async def test_queues_for_company_with_domain(self):
        """Successfully queues news discovery for company with domain."""
        manager = CompanyManager()

        mock_company = {
            "id": "company-123",
            "name": "Test Company",
            "domain": "testcompany.com",
            "news_status": None,
            "news_last_updated_at": None,
        }

        with patch.object(manager, "get", AsyncMock(return_value=mock_company)):
            with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
                with patch("melting.connectors.scraper_client.scraper_client") as mock_scraper:
                    with patch("melting.core.auth.user_context.get_current_user_id", return_value="user-123"):
                        mock_dao.update_news_status = AsyncMock()
                        mock_scraper.queue_site_crawl = AsyncMock(return_value={
                            "job_id": "job-456",
                            "is_duplicate": False,
                        })

                        result = await manager.queue_news_discovery("company-123")

                        assert result["status"] == "queued"
                        assert result["job_id"] == "job-456"
                        mock_dao.update_news_status.assert_called_once()
                        mock_scraper.queue_site_crawl.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_no_domain_without_domain(self):
        """Returns no_domain status when company has no domain."""
        manager = CompanyManager()

        mock_company = {
            "id": "company-123",
            "name": "Test Company",
            "domain": None,
        }

        with patch.object(manager, "get", AsyncMock(return_value=mock_company)):
            result = await manager.queue_news_discovery("company-123")

            assert result["status"] == "no_domain"
            assert "no domain" in result["message"].lower()

    @pytest.mark.asyncio
    async def test_returns_in_progress_when_processing(self):
        """Returns in_progress status when discovery already running."""
        manager = CompanyManager()

        mock_company = {
            "id": "company-123",
            "name": "Test Company",
            "domain": "testcompany.com",
            "news_status": "processing",
        }

        with patch.object(manager, "get", AsyncMock(return_value=mock_company)):
            result = await manager.queue_news_discovery("company-123")

            assert result["status"] == "in_progress"
            assert "already in progress" in result["message"].lower()

    @pytest.mark.asyncio
    async def test_returns_cooldown_when_recently_discovered(self):
        """Returns cooldown status when news was discovered within 24 hours."""
        manager = CompanyManager()

        # News was updated 2 hours ago
        recent_update = datetime.now(timezone.utc) - timedelta(hours=2)

        mock_company = {
            "id": "company-123",
            "name": "Test Company",
            "domain": "testcompany.com",
            "news_status": "completed",
            "news_last_updated_at": recent_update,
        }

        with patch.object(manager, "get", AsyncMock(return_value=mock_company)):
            result = await manager.queue_news_discovery("company-123")

            assert result["status"] == "cooldown"
            assert "recently discovered" in result["message"].lower()

    @pytest.mark.asyncio
    async def test_allows_discovery_after_cooldown_expires(self):
        """Allows discovery when cooldown period has passed (>24 hours)."""
        manager = CompanyManager()

        # News was updated 25 hours ago
        old_update = datetime.now(timezone.utc) - timedelta(hours=25)

        mock_company = {
            "id": "company-123",
            "name": "Test Company",
            "domain": "testcompany.com",
            "news_status": "completed",
            "news_last_updated_at": old_update,
        }

        with patch.object(manager, "get", AsyncMock(return_value=mock_company)):
            with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
                with patch("melting.connectors.scraper_client.scraper_client") as mock_scraper:
                    with patch("melting.core.auth.user_context.get_current_user_id", return_value="user-123"):
                        mock_dao.update_news_status = AsyncMock()
                        mock_scraper.queue_site_crawl = AsyncMock(return_value={
                            "job_id": "job-789",
                            "is_duplicate": False,
                        })

                        result = await manager.queue_news_discovery("company-123")

                        assert result["status"] == "queued"

    @pytest.mark.asyncio
    async def test_stores_requesting_user_id(self):
        """Stores the requesting user_id for LLM billing."""
        manager = CompanyManager()

        mock_company = {
            "id": "company-123",
            "name": "Test Company",
            "domain": "testcompany.com",
            "news_status": None,
            "news_last_updated_at": None,
        }

        with patch.object(manager, "get", AsyncMock(return_value=mock_company)):
            with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
                with patch("melting.connectors.scraper_client.scraper_client") as mock_scraper:
                    with patch("melting.core.auth.user_context.get_current_user_id", return_value="user-abc"):
                        mock_dao.update_news_status = AsyncMock()
                        mock_scraper.queue_site_crawl = AsyncMock(return_value={
                            "job_id": "job-123",
                            "is_duplicate": False,
                        })

                        await manager.queue_news_discovery("company-123")

                        # Verify user_id was passed to update_news_status
                        call_kwargs = mock_dao.update_news_status.call_args
                        assert call_kwargs[1]["requested_by_user_id"] == "user-abc"


class TestHandleNewsCrawlResult:
    """Test handle_news_crawl_result webhook handler."""

    @pytest.mark.asyncio
    async def test_upserts_articles(self):
        """Webhook result upserts articles to database."""
        from melting.core.scraper_webhook_handler import handle_news_crawl_result

        articles = [
            {
                "url": "https://blog.test.com/post-1",
                "title": "First Post",
                "content_preview": "This is the first post content...",
                "published_date": "2024-01-15",
            },
            {
                "url": "https://blog.test.com/post-2",
                "title": "Second Post",
                "content_preview": "This is the second post content...",
                "published_date": None,
            },
        ]

        mock_company = MagicMock()
        mock_company.news_requested_by_user_id = "user-123"

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            with patch("melting.api.routes.companies.publish_news_event", AsyncMock()):
                with patch("melting.core.scraper_webhook_handler._summarize_article", AsyncMock(return_value="AI summary")):
                    mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                    mock_dao.upsert_news_article = AsyncMock()
                    mock_dao.update_news_status = AsyncMock()

                    await handle_news_crawl_result(
                        company_id="company-123",
                        blog_url="https://blog.test.com",
                        articles=articles,
                    )

                    assert mock_dao.upsert_news_article.call_count == 2

    @pytest.mark.asyncio
    async def test_updates_status_to_completed(self):
        """Webhook result updates company news status to completed."""
        from melting.core.scraper_webhook_handler import handle_news_crawl_result

        mock_company = MagicMock()
        mock_company.news_requested_by_user_id = "user-123"

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            with patch("melting.api.routes.companies.publish_news_event", AsyncMock()):
                with patch("melting.core.scraper_webhook_handler._summarize_article", AsyncMock(return_value=None)):
                    mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                    mock_dao.upsert_news_article = AsyncMock()
                    mock_dao.update_news_status = AsyncMock()

                    await handle_news_crawl_result(
                        company_id="company-123",
                        blog_url="https://blog.test.com",
                        articles=[{"url": "https://test.com/post", "title": "Test", "content_preview": "..."}],
                    )

                    mock_dao.update_news_status.assert_called_once_with(
                        company_id="company-123",
                        status="completed",
                        blog_url="https://blog.test.com",
                    )

    @pytest.mark.asyncio
    async def test_publishes_sse_completed_event(self):
        """Webhook result publishes SSE event for frontend."""
        from melting.core.scraper_webhook_handler import handle_news_crawl_result

        mock_company = MagicMock()
        mock_company.news_requested_by_user_id = "user-123"

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            with patch("melting.api.routes.companies.publish_news_event", AsyncMock()) as mock_publish:
                with patch("melting.core.scraper_webhook_handler._summarize_article", AsyncMock(return_value=None)):
                    mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                    mock_dao.upsert_news_article = AsyncMock()
                    mock_dao.update_news_status = AsyncMock()

                    await handle_news_crawl_result(
                        company_id="company-123",
                        blog_url="https://blog.test.com",
                        articles=[{"url": "https://test.com/post", "title": "Test", "content_preview": "..."}],
                    )

                    mock_publish.assert_called_once()
                    call_args = mock_publish.call_args
                    assert call_args[0][0] == "company-123"
                    assert call_args[0][1]["status"] == "completed"
                    assert call_args[0][1]["article_count"] == 1

    @pytest.mark.asyncio
    async def test_summarizes_articles_with_llm(self):
        """Articles are summarized using LLM."""
        from melting.core.scraper_webhook_handler import handle_news_crawl_result

        articles = [
            {
                "url": "https://blog.test.com/post-1",
                "title": "Test Article",
                "content_preview": "This is a long enough content preview for summarization...",
            },
        ]

        mock_company = MagicMock()
        mock_company.news_requested_by_user_id = "user-123"

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            with patch("melting.api.routes.companies.publish_news_event", AsyncMock()):
                with patch("melting.core.scraper_webhook_handler._summarize_article", AsyncMock(return_value="AI generated summary")) as mock_summarize:
                    mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                    mock_dao.upsert_news_article = AsyncMock()
                    mock_dao.update_news_status = AsyncMock()

                    await handle_news_crawl_result(
                        company_id="company-123",
                        blog_url="https://blog.test.com",
                        articles=articles,
                    )

                    mock_summarize.assert_called_once_with(
                        "Test Article",
                        "This is a long enough content preview for summarization...",
                        user_id="user-123",
                    )

                    # Verify summary was passed to upsert
                    upsert_call = mock_dao.upsert_news_article.call_args
                    assert upsert_call[1]["summary"] == "AI generated summary"

    @pytest.mark.asyncio
    async def test_handles_empty_articles(self):
        """Handles empty articles list gracefully."""
        from melting.core.scraper_webhook_handler import handle_news_crawl_result

        mock_company = MagicMock()
        mock_company.news_requested_by_user_id = "user-123"

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            with patch("melting.api.routes.companies.publish_news_event", AsyncMock()) as mock_publish:
                mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                mock_dao.upsert_news_article = AsyncMock()
                mock_dao.update_news_status = AsyncMock()

                await handle_news_crawl_result(
                    company_id="company-123",
                    blog_url="https://blog.test.com",
                    articles=[],
                )

                mock_dao.upsert_news_article.assert_not_called()
                mock_dao.update_news_status.assert_called_once()
                # SSE event should show 0 articles
                assert mock_publish.call_args[0][1]["article_count"] == 0


class TestHandleNewsCrawlFailure:
    """Test handle_news_crawl_failure webhook handler."""

    @pytest.mark.asyncio
    async def test_updates_status_to_failed(self):
        """Failed crawl updates company news status to failed."""
        from melting.core.scraper_webhook_handler import handle_news_crawl_failure

        mock_company = MagicMock()
        mock_company.domain = "testcompany.com"

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            with patch("melting.api.routes.companies.publish_news_event", AsyncMock()):
                mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                mock_dao.update_news_status = AsyncMock()
                mock_dao.record_news_discovery_failure = AsyncMock()

                await handle_news_crawl_failure(
                    company_id="company-123",
                    error="No blog found",
                )

                mock_dao.update_news_status.assert_called_once_with(
                    company_id="company-123",
                    status="failed",
                    error="No blog found",
                )

    @pytest.mark.asyncio
    async def test_publishes_sse_failed_event(self):
        """Failed crawl publishes SSE failure event."""
        from melting.core.scraper_webhook_handler import handle_news_crawl_failure

        mock_company = MagicMock()
        mock_company.domain = "testcompany.com"

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            with patch("melting.api.routes.companies.publish_news_event", AsyncMock()) as mock_publish:
                mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                mock_dao.update_news_status = AsyncMock()
                mock_dao.record_news_discovery_failure = AsyncMock()

                await handle_news_crawl_failure(
                    company_id="company-123",
                    error="Connection timeout",
                )

                mock_publish.assert_called_once()
                call_args = mock_publish.call_args
                assert call_args[0][0] == "company-123"
                assert call_args[0][1]["status"] == "failed"
                assert call_args[0][1]["error"] == "Connection timeout"

    @pytest.mark.asyncio
    async def test_handles_none_error(self):
        """Handles None error message."""
        from melting.core.scraper_webhook_handler import handle_news_crawl_failure

        mock_company = MagicMock()
        mock_company.domain = "testcompany.com"

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            with patch("melting.api.routes.companies.publish_news_event", AsyncMock()) as mock_publish:
                mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                mock_dao.update_news_status = AsyncMock()
                mock_dao.record_news_discovery_failure = AsyncMock()

                await handle_news_crawl_failure(
                    company_id="company-123",
                    error=None,
                )

                # Should still work with None error
                mock_dao.update_news_status.assert_called_once()
                # Error message defaults to "News discovery failed" when None
                assert mock_publish.call_args[0][1]["error"] == "News discovery failed"
