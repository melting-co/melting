"""Data Access Object for jobs table"""
from typing import Optional, List, Dict, Any
from melting.core.common.database import acquire_connection, release_connection
from melting.core.common.jsonb_utils import dict_to_jsonb
from melting.core.dao.models import Job
from melting.core.exceptions import SystemOperationException


class JobsDAO:
    """DAO for jobs table - handles all database operations"""

    async def get_by_id(self, job_id: str) -> Optional[Job]:
        """Get job by ID"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM jobs WHERE id = $1",
                    job_id
                )
                return Job(**dict(row)) if row else None
        except Exception as e:
            raise SystemOperationException("Failed to fetch job", e)
        finally:
            await release_connection(managed_conn)

    async def get_by_external_id(self, external_id: str, scraper_source: str) -> Optional[Job]:
        """
        Get job by external_id and scraper_source.
        Used for deduplication when scraping from external job boards.

        Args:
            external_id: External job ID (e.g., Greenhouse job ID "12345")
            scraper_source: Job source ('greenhouse', 'lever', 'ashby', etc.)

        Returns:
            Job model or None if not found
        """
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    """
                    SELECT * FROM jobs
                    WHERE external_id = $1 AND scraper_source = $2
                    """,
                    external_id,
                    scraper_source
                )
                return Job(**dict(row)) if row else None
        except Exception as e:
            raise SystemOperationException("Failed to fetch job by external ID", e)
        finally:
            await release_connection(managed_conn)

    async def create(self, data: Dict[str, Any]) -> Job:
        """Create new job"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    """
                    INSERT INTO jobs (
                        company_id, title, location, role_type, seniority_level,
                        employment_type, remote_policy, salary_min, salary_max,
                        salary_currency, description, requirements, benefits,
                        raw_html_temp, markdown_temp, application_url, posted_date,
                        scraper_source, external_id, scraper_metadata, raw_data
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21)
                    RETURNING *
                    """,
                    data["company_id"],
                    data["title"],
                    data.get("location"),
                    data.get("role_type"),
                    data.get("seniority_level"),
                    data.get("employment_type"),
                    data.get("remote_policy"),
                    data.get("salary_min"),
                    data.get("salary_max"),
                    data.get("salary_currency", "USD"),
                    data.get("description"),
                    data.get("requirements"),
                    data.get("benefits"),
                    data.get("raw_html_temp"),
                    data.get("markdown_temp"),
                    data["application_url"],
                    data.get("posted_date"),
                    data.get("scraper_source"),
                    data.get("external_id"),
                    dict_to_jsonb(data.get("scraper_metadata")),
                    dict_to_jsonb(data.get("raw_data"))
                )
                return Job(**dict(row))
        except Exception as e:
            raise SystemOperationException("Failed to create job", e)
        finally:
            await release_connection(managed_conn)

    async def update(self, job_id: str, data: Dict[str, Any]) -> Optional[Job]:
        """Update an existing job"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                # Build dynamic UPDATE query based on provided fields
                update_fields = []
                values = [job_id]
                param_num = 2

                for field, value in data.items():
                    if field in ['id', 'created_at']:  # Skip immutable fields
                        continue

                    # Handle JSONB fields
                    if field in ['scraper_metadata', 'raw_data']:
                        value = dict_to_jsonb(value)

                    update_fields.append(f"{field} = ${param_num}")
                    values.append(value)
                    param_num += 1

                if not update_fields:
                    # No fields to update
                    return await self.get_by_id(job_id)

                query = f"""
                    UPDATE jobs
                    SET {', '.join(update_fields)}, updated_at = NOW()
                    WHERE id = $1
                    RETURNING *
                """

                row = await conn.fetchrow(query, *values)
                return Job(**dict(row)) if row else None
        except Exception as e:
            raise SystemOperationException("Failed to update job", e)
        finally:
            await release_connection(managed_conn)

    async def bulk_upsert(self, jobs_data: List[Dict[str, Any]]) -> List[Job]:
        """Bulk upsert jobs (insert or update if exists)"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                # Use ON CONFLICT to handle duplicates
                rows = []
                for data in jobs_data:
                    row = await conn.fetchrow(
                        """
                        INSERT INTO jobs (
                            company_id, title, location, role_type, seniority_level,
                            employment_type, remote_policy, salary_min, salary_max,
                            salary_currency, description, requirements, benefits,
                            raw_html_temp, markdown_temp, application_url, posted_date,
                            scraper_source, external_id, scraper_metadata, raw_data
                        )
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21)
                        ON CONFLICT (company_id, application_url)
                        DO UPDATE SET
                            title = EXCLUDED.title,
                            location = EXCLUDED.location,
                            role_type = EXCLUDED.role_type,
                            seniority_level = EXCLUDED.seniority_level,
                            employment_type = EXCLUDED.employment_type,
                            remote_policy = EXCLUDED.remote_policy,
                            salary_min = EXCLUDED.salary_min,
                            salary_max = EXCLUDED.salary_max,
                            description = EXCLUDED.description,
                            requirements = EXCLUDED.requirements,
                            benefits = EXCLUDED.benefits,
                            raw_html_temp = EXCLUDED.raw_html_temp,
                            markdown_temp = EXCLUDED.markdown_temp,
                            scraper_source = EXCLUDED.scraper_source,
                            external_id = EXCLUDED.external_id,
                            scraper_metadata = EXCLUDED.scraper_metadata,
                            raw_data = EXCLUDED.raw_data,
                            is_active = TRUE,
                            scraped_at = NOW()
                        RETURNING *
                        """,
                        data["company_id"],
                        data["title"],
                        data.get("location"),
                        data.get("role_type"),
                        data.get("seniority_level"),
                        data.get("employment_type"),
                        data.get("remote_policy"),
                        data.get("salary_min"),
                        data.get("salary_max"),
                        data.get("salary_currency", "USD"),
                        data.get("description"),
                        data.get("requirements"),
                        data.get("benefits"),
                        data.get("raw_html_temp"),
                        data.get("markdown_temp"),
                        data["application_url"],
                        data.get("posted_date"),
                        data.get("scraper_source"),
                        data.get("external_id"),
                        dict_to_jsonb(data.get("scraper_metadata")),
                        dict_to_jsonb(data.get("raw_data"))
                    )
                    rows.append(row)

                return [Job(**dict(row)) for row in rows]
        except Exception as e:
            raise SystemOperationException("Failed to bulk upsert jobs", e)
        finally:
            await release_connection(managed_conn)

    async def search(
        self,
        company_id: Optional[str] = None,
        title: Optional[str] = None,
        location: Optional[str] = None,
        role_type: Optional[str] = None,
        is_active: bool = True,
        limit: int = 100,
        offset: int = 0
    ) -> List[Job]:
        """Search jobs with filters"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                # Build dynamic query
                conditions = []
                params = []
                param_count = 1

                if company_id:
                    conditions.append(f"company_id = ${param_count}")
                    params.append(company_id)
                    param_count += 1

                if title:
                    conditions.append(f"title ILIKE ${param_count}")
                    params.append(f"%{title}%")
                    param_count += 1

                if location:
                    conditions.append(f"location ILIKE ${param_count}")
                    params.append(f"%{location}%")
                    param_count += 1

                if role_type:
                    conditions.append(f"role_type = ${param_count}")
                    params.append(role_type)
                    param_count += 1

                conditions.append(f"is_active = ${param_count}")
                params.append(is_active)
                param_count += 1

                where_clause = " AND ".join(conditions) if conditions else "TRUE"

                query = f"""
                    SELECT * FROM jobs
                    WHERE {where_clause}
                    ORDER BY posted_date DESC NULLS LAST, created_at DESC
                    LIMIT ${param_count} OFFSET ${param_count + 1}
                """
                params.extend([limit, offset])

                rows = await conn.fetch(query, *params)
                return [Job(**dict(row)) for row in rows]
        except Exception as e:
            raise SystemOperationException("Failed to search jobs", e)
        finally:
            await release_connection(managed_conn)

    async def get_active_by_company(self, company_id: str) -> List[Job]:
        """Get all active jobs for a company"""
        return await self.search(company_id=company_id, is_active=True, limit=1000)

    async def deactivate(self, job_id: str) -> Optional[Job]:
        """Mark job as inactive"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    """
                    UPDATE jobs
                    SET is_active = FALSE, deactivated_at = NOW()
                    WHERE id = $1
                    RETURNING *
                    """,
                    job_id
                )
                return Job(**dict(row)) if row else None
        except Exception as e:
            raise SystemOperationException("Failed to deactivate job", e)
        finally:
            await release_connection(managed_conn)

    async def deactivate_missing_jobs(self, company_id: str, active_urls: List[str]) -> int:
        """Deactivate jobs that are no longer on company's career page"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                result = await conn.execute(
                    """
                    UPDATE jobs
                    SET is_active = FALSE, deactivated_at = NOW()
                    WHERE company_id = $1
                      AND is_active = TRUE
                      AND application_url != ALL($2)
                    """,
                    company_id,
                    active_urls
                )
                # Extract count from result string like "UPDATE 5"
                count = int(result.split()[-1]) if result else 0
                return count
        except Exception as e:
            raise SystemOperationException("Failed to deactivate missing jobs", e)
        finally:
            await release_connection(managed_conn)


# Global singleton instance
jobs_dao = JobsDAO()
