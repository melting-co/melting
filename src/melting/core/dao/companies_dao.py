"""Data Access Object for companies table"""
from typing import Optional, List, Dict, Any
from melting.core.common.database import acquire_connection, release_connection
from melting.core.common.jsonb_utils import dict_to_jsonb
from melting.core.dao.models import Company
from melting.core.exceptions import SystemOperationException


class CompaniesDAO:
    """DAO for companies table - handles all database operations"""

    async def get_by_id(self, company_id: str) -> Optional[Company]:
        """Get company by ID"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM companies WHERE id = $1",
                    company_id
                )
                return Company(**dict(row)) if row else None
        except Exception as e:
            raise SystemOperationException("Failed to fetch company", e)
        finally:
            await release_connection(managed_conn)

    async def get_by_name(self, name: str) -> Optional[Company]:
        """Get company by name (case-insensitive match)"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM companies WHERE LOWER(name) = LOWER($1) LIMIT 1",
                    name
                )
                return Company(**dict(row)) if row else None
        except Exception as e:
            raise SystemOperationException("Failed to fetch company by name", e)
        finally:
            await release_connection(managed_conn)

    async def create(self, data: Dict[str, Any]) -> Company:
        """Create new company"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    """
                    INSERT INTO companies (
                        name, website, career_page_url, description,
                        industry, company_size, location, scraper_config
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    RETURNING *
                    """,
                    data["name"],
                    data.get("website"),
                    data.get("career_page_url"),
                    data.get("description"),
                    data.get("industry"),
                    data.get("company_size"),
                    data.get("location"),
                    dict_to_jsonb(data.get("scraper_config"))
                )
                return Company(**dict(row))
        except Exception as e:
            raise SystemOperationException("Failed to create company", e)
        finally:
            await release_connection(managed_conn)

    async def update(self, company_id: str, data: Dict[str, Any]) -> Company:
        """Update company"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    """
                    UPDATE companies
                    SET name = COALESCE($2, name),
                        website = COALESCE($3, website),
                        career_page_url = COALESCE($4, career_page_url),
                        description = COALESCE($5, description),
                        industry = COALESCE($6, industry),
                        company_size = COALESCE($7, company_size),
                        location = COALESCE($8, location),
                        last_scraped_at = COALESCE($9, last_scraped_at)
                    WHERE id = $1
                    RETURNING *
                    """,
                    company_id,
                    data.get("name"),
                    data.get("website"),
                    data.get("career_page_url"),
                    data.get("description"),
                    data.get("industry"),
                    data.get("company_size"),
                    data.get("location"),
                    data.get("last_scraped_at")
                )
                return Company(**dict(row)) if row else None
        except Exception as e:
            raise SystemOperationException("Failed to update company", e)
        finally:
            await release_connection(managed_conn)

    async def search(self, query: str, limit: int = 100) -> List[Company]:
        """Search companies by name (case-insensitive partial match)"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException("Failed to search companies", e)
        finally:
            await release_connection(managed_conn)

    async def list_all(self, limit: int = 100, offset: int = 0) -> List[Company]:
        """List all companies with pagination"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException("Failed to list companies", e)
        finally:
            await release_connection(managed_conn)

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

        Args:
            company_name: Company name
            domain: Domain found (e.g., "stripe.com")
            source: Where domain came from ("apollo", "openai", "manual")

        Raises:
            SystemOperationException: If database operation fails
        """
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                # Check if company exists (case-insensitive)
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
        except Exception as e:
            raise SystemOperationException("Failed to upsert company domain", e)
        finally:
            await release_connection(managed_conn)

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
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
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
        except Exception as e:
            raise SystemOperationException("Failed to update job board URLs", e)
        finally:
            await release_connection(managed_conn)


# Global singleton instance
companies_dao = CompaniesDAO()
