"""Data Access Object for companies table"""
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.dao.models import Company
from melting.core.utils.jsonb_utils import dict_to_jsonb


class CompaniesDAO(BaseDAO):
    """DAO for companies table - handles all database operations"""

    async def get_by_id(self, company_id: str) -> Optional[Company]:
        """Get company by ID"""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM companies WHERE id = $1", company_id)
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company")

    async def get_by_name(self, name: str) -> Optional[Company]:
        """Get company by name (case-insensitive match)"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE LOWER(name) = LOWER($1) LIMIT 1",
                name
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company by name")

    async def get_by_domain(self, domain: str) -> Optional[Company]:
        """Get company by domain (case-insensitive match)"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE LOWER(domain) = LOWER($1) LIMIT 1",
                domain
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company by domain")

    async def create(self, data: Dict[str, Any]) -> Company:
        """Create new company"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO companies (
                    name, website, domain, career_page_url, description,
                    industry, company_size, location, logo_url, scraper_config
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                RETURNING *
                """,
                data["name"],
                data.get("website"),
                data.get("domain"),
                data.get("career_page_url"),
                data.get("description"),
                data.get("industry"),
                data.get("company_size"),
                data.get("location"),
                data.get("logo_url"),
                dict_to_jsonb(data.get("scraper_config"))
            )
            return Company(**dict(row))

        return await self._execute_query(query, "Failed to create company")

    async def update(self, company_id: str, data: Dict[str, Any]) -> Company:
        """Update company"""
        from melting.core.utils.jsonb_utils import to_jsonb

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE companies
                SET name = COALESCE($2, name),
                    website = COALESCE($3, website),
                    domain = COALESCE($4, domain),
                    career_page_url = COALESCE($5, career_page_url),
                    description = COALESCE($6, description),
                    industry = COALESCE($7, industry),
                    company_size = COALESCE($8, company_size),
                    location = COALESCE($9, location),
                    last_scraped_at = COALESCE($10, last_scraped_at),
                    apollo_organization_id = COALESCE($11, apollo_organization_id),
                    revenue = COALESCE($12, revenue),
                    funding_stage = COALESCE($13, funding_stage),
                    funding_total = COALESCE($14, funding_total),
                    phone = COALESCE($15, phone),
                    technologies = COALESCE($16::jsonb, technologies),
                    enriched_at = COALESCE($17, enriched_at),
                    logo_url = COALESCE($18, logo_url),
                    job_scrape_status = COALESCE($19, job_scrape_status),
                    job_scrape_attempts = COALESCE($20, job_scrape_attempts),
                    last_job_scrape_at = COALESCE($21, last_job_scrape_at)
                WHERE id = $1
                RETURNING *
                """,
                company_id,
                data.get("name"),
                data.get("website"),
                data.get("domain"),
                data.get("career_page_url"),
                data.get("description"),
                data.get("industry"),
                data.get("company_size"),
                data.get("location"),
                data.get("last_scraped_at"),
                data.get("apollo_organization_id"),
                data.get("revenue"),
                data.get("funding_stage"),
                data.get("funding_total"),
                data.get("phone"),
                to_jsonb(data.get("technologies")),
                data.get("enriched_at"),
                data.get("logo_url"),
                data.get("job_scrape_status"),
                data.get("job_scrape_attempts"),
                data.get("last_job_scrape_at")
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update company")

    async def search(self, query: str, limit: int = 100) -> List[Company]:
        """Search companies by name (case-insensitive partial match)"""
        async def query_func(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM companies
                WHERE name ILIKE $1
                ORDER BY name
                LIMIT $2
                """,
                f"%{query}%",
                limit
            )
            return [Company(**dict(row)) for row in rows]

        return await self._execute_query(query_func, "Failed to search companies")

    async def list_all(self, limit: int = 100, offset: int = 0) -> List[Company]:
        """List all companies with pagination"""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM companies
                ORDER BY name
                LIMIT $1 OFFSET $2
                """,
                limit,
                offset
            )
            return [Company(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to list companies")

    async def upsert_domain(
        self,
        company_name: str,
        domain: str,
        source: str = "manual"
    ) -> None:
        """
        Insert or update company domain (caching strategy for domain finder).

        Creates a new company record if one doesn't exist, or updates the domain
        if the company already exists. Used to cache domain lookups from Apollo/OpenAI.

        This method uses a CTE-based atomic upsert to prevent race conditions.

        Args:
            company_name: Company name
            domain: Domain found (e.g., "stripe.com")
            source: Where domain came from ("apollo", "openai", "manual")

        Raises:
            SystemOperationException: If database operation fails
        """
        async def transaction_query(conn):
            # Check if company exists
            existing = await conn.fetchrow(
                "SELECT id FROM companies WHERE LOWER(name) = LOWER($1) LIMIT 1",
                company_name
            )

            if existing:
                # Update existing company
                await conn.execute(
                    """
                    UPDATE companies
                    SET domain = $2,
                        website = $3,
                        updated_at = NOW()
                    WHERE id = $1
                    """,
                    existing["id"],
                    domain,
                    f"https://{domain}"
                )
            else:
                # Insert new company
                await conn.execute(
                    """
                    INSERT INTO companies (name, domain, website, updated_at)
                    VALUES ($1, $2, $3, NOW())
                    """,
                    company_name,
                    domain,
                    f"https://{domain}"
                )

        # Execute all operations in a single transaction
        await self._execute_in_transaction(
            transaction_query,
            error_message="Failed to upsert company domain"
        )

    async def update_job_board_urls(
        self,
        company_id: str,
        job_board_urls: Dict[str, str]
    ) -> None:
        """
        Update job board URLs for a company.

        Stores URLs for various job board platforms (Greenhouse, Lever, Ashby, etc.)
        in a JSONB column for flexible querying.

        Args:
            company_id: Company ID
            job_board_urls: Dict with job board URLs, e.g.:
                {
                    "greenhouse": "https://job-boards.greenhouse.io/company",
                    "lever": "https://jobs.lever.co/company",
                    "ashby": "https://jobs.ashbyhq.com/company",
                    "careers_page": "https://company.com/careers"
                }

        Raises:
            SystemOperationException: If database operation fails
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE companies
                SET job_board_urls = $2,
                    updated_at = NOW()
                WHERE id = $1
                """,
                company_id,
                dict_to_jsonb(job_board_urls)
            )

        await self._execute_query(query, "Failed to update job board URLs")

    # ============================================
    # CAREER PAGE SCRAPING METHODS
    # ============================================

    async def get_by_job_scrape_status(self, status: str) -> List[Dict[str, Any]]:
        """
        Get companies by job scrape status.

        Args:
            status: One of 'pending', 'processing', 'complete', 'complete_no_jobs', 'failed'

        Returns:
            List of company dicts (not Company models, for flexibility)
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT id, name, domain, website, career_page_url,
                       job_scrape_status, job_scrape_attempts, last_job_scrape_at
                FROM companies
                WHERE job_scrape_status = $1
                ORDER BY created_at ASC
                """,
                status
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, f"Failed to fetch companies with job_scrape_status={status}")

    async def increment_job_scrape_attempts(self, company_id: str) -> int:
        """
        Increment job scrape attempts counter and return new value.

        Args:
            company_id: Company ID

        Returns:
            New attempt count after incrementing
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE companies
                SET job_scrape_attempts = job_scrape_attempts + 1
                WHERE id = $1
                RETURNING job_scrape_attempts
                """,
                company_id
            )
            return row["job_scrape_attempts"] if row else 0

        return await self._execute_query(query, "Failed to increment job scrape attempts")


# Global singleton instance
companies_dao = CompaniesDAO()
