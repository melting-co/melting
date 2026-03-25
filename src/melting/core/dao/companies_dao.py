"""
Companies DAO - manages company entities and related objects.

V2 Design:
- Handles company/job/contact entity CRUD only
- NO user tracking methods (those go to company_tracking_dao, job_tracking_dao, contact_tracking_dao)
- Simplified schema: enrichment JSONB, signals JSONB

Tables accessed:
- companies
- jobs
- contacts
- company_news
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.entities import Company, Contact, Job
from melting.core.utils.jsonb_utils import dict_to_jsonb, row_to_dict


class CompaniesDAO(BaseDAO):
    """Data access for company entities and related objects."""

    # =========================================================================
    # COMPANY CRUD
    # =========================================================================

    async def get_by_id(self, company_id: str) -> Optional[Company]:
        """Get company by ID."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE id = $1",
                company_id,
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company")

    async def get_by_domain(self, domain: str) -> Optional[Company]:
        """Get company by domain (case-insensitive)."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE LOWER(domain) = LOWER($1) LIMIT 1",
                domain,
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company by domain")

    async def get_by_name(self, name: str) -> Optional[Company]:
        """Get company by name (case-insensitive exact match)."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE LOWER(name) = LOWER($1) LIMIT 1",
                name,
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch company by name")

    async def create(self, data: Dict[str, Any]) -> Company:
        """Insert company record with basic info and optional enrichment fields."""

        async def query(conn):
            # Convert enrichment dict to JSONB if present
            enrichment = data.get("enrichment")
            enrichment_json = json.dumps(enrichment) if enrichment else None

            row = await conn.fetchrow(
                """
                INSERT INTO companies (
                    name, domain, website, career_page_url, logo_url,
                    description, industry, company_size, location,
                    apollo_id, enrichment, enriched_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                RETURNING *
                """,
                data["name"],
                data.get("domain"),
                data.get("website"),
                data.get("career_page_url"),
                data.get("logo_url"),
                data.get("description"),
                data.get("industry"),
                data.get("company_size"),
                data.get("location"),
                data.get("apollo_id"),
                enrichment_json,
                data.get("enriched_at"),
            )
            return Company(**dict(row))

        return await self._execute_query(query, "Failed to create company")

    async def upsert_by_domain(self, data: Dict[str, Any]) -> Company:
        """
        Upsert company by domain - create if not exists, return existing if found.

        Uses atomic INSERT ... ON CONFLICT on idx_companies_domain_lower.
        COALESCE preserves existing non-NULL values on conflict.

        Args:
            data: Company data dict with at least 'name' and 'domain'

        Returns:
            Company model (existing or newly created)
        """
        domain = data.get("domain")
        if not domain:
            raise ValueError("Domain is required for upsert")

        async def query(conn):
            # Build location from city/state/country
            location_parts = []
            if data.get("city"):
                location_parts.append(data["city"])
            if data.get("state"):
                location_parts.append(data["state"])
            if data.get("country") and data.get("country") != "United States":
                location_parts.append(data["country"])
            location = ", ".join(location_parts) if location_parts else None

            # Convert employee_count to company_size string
            employee_count = data.get("employee_count")
            company_size = None
            if employee_count:
                if employee_count < 11:
                    company_size = "1-10"
                elif employee_count < 51:
                    company_size = "11-50"
                elif employee_count < 201:
                    company_size = "51-200"
                elif employee_count < 1001:
                    company_size = "201-1000"
                else:
                    company_size = "1000+"

            # Handle enrichment JSONB
            enrichment = data.get("enrichment")
            enrichment_json = json.dumps(enrichment) if enrichment else None

            row = await conn.fetchrow(
                """
                INSERT INTO companies (
                    name, domain, logo_url, industry, company_size, location,
                    apollo_id, website, description, enrichment, enriched_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb, $11)
                ON CONFLICT (LOWER(domain)) WHERE domain IS NOT NULL
                DO UPDATE SET
                    apollo_id = COALESCE(companies.apollo_id, EXCLUDED.apollo_id),
                    logo_url = COALESCE(companies.logo_url, EXCLUDED.logo_url),
                    industry = COALESCE(companies.industry, EXCLUDED.industry),
                    description = COALESCE(companies.description, EXCLUDED.description),
                    website = COALESCE(companies.website, EXCLUDED.website),
                    company_size = COALESCE(companies.company_size, EXCLUDED.company_size),
                    location = COALESCE(companies.location, EXCLUDED.location),
                    enrichment = COALESCE(companies.enrichment, EXCLUDED.enrichment),
                    enriched_at = COALESCE(companies.enriched_at, EXCLUDED.enriched_at)
                RETURNING *
                """,
                data["name"],
                domain,
                data.get("logo_url"),
                data.get("industry"),
                company_size,
                location,
                data.get("apollo_id"),
                data.get("website"),
                data.get("description"),
                enrichment_json,
                datetime.now(timezone.utc) if enrichment_json else None,
            )
            return Company(**dict(row))

        return await self._execute_query(query, "Failed to upsert company")

    async def bulk_upsert_by_domain(
        self, companies: List[Dict[str, Any]]
    ) -> Dict[str, str]:
        """
        Bulk upsert companies by domain.

        Returns a mapping of domain -> company_id for linking signals.
        """
        domain_to_id: Dict[str, str] = {}

        for company_data in companies:
            domain = company_data.get("domain")
            if not domain:
                continue

            company = await self.upsert_by_domain(company_data)
            domain_to_id[domain.lower()] = company.id

        return domain_to_id

    async def update(self, company_id: str, updates: Dict[str, Any]) -> Optional[Company]:
        """Update company fields."""

        async def query(conn):
            # Build dynamic UPDATE query
            update_fields = []
            values = [company_id]
            param_num = 2

            # Allowed update fields
            allowed_fields = {
                "name",
                "domain",
                "website",
                "career_page_url",
                "alternative_sources",
                "logo_url",
                "description",
                "industry",
                "company_size",
                "location",
                "jobs_scrape_status",
                "jobs_scrape_error",
                "last_jobs_scrape_at",
                "jobs_discovery_count",
                "jobs_discovery_reset_at",
                "contact_search_status",
                "contact_search_error",
                "last_contact_search_at",
                "apollo_id",
                "enrichment",
                "enriched_at",
                "research_status",
                "research_report",
                "research_generated_at",
                "news_status",
                "news_error",
                "blog_url",
                "news_updated_at",
                "signals",
                "signals_updated_at",
                "culture_review_status",
                "culture_review",
                "culture_review_generated_at",
                "culture_review_error",
            }

            for field, value in updates.items():
                if field not in allowed_fields:
                    continue

                # Handle JSONB fields
                if field in {"enrichment", "research_report", "signals", "culture_review"}:
                    value = dict_to_jsonb(value)
                    update_fields.append(f"{field} = ${param_num}::jsonb")
                else:
                    update_fields.append(f"{field} = ${param_num}")
                values.append(value)
                param_num += 1

            if not update_fields:
                row = await conn.fetchrow(
                    "SELECT * FROM companies WHERE id = $1",
                    company_id,
                )
                return Company(**dict(row)) if row else None

            query_str = f"""
                UPDATE companies
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1
                RETURNING *
            """  # noqa: SQL-safe - field names from allowed_fields whitelist

            row = await conn.fetchrow(query_str, *values)
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update company")

    async def search(self, query_str: str, limit: int = 20) -> List[Company]:
        """Search companies by name (case-insensitive partial match)."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM companies
                WHERE name ILIKE $1
                ORDER BY name
                LIMIT $2
                """,
                f"%{query_str}%",
                limit,
            )
            return [Company(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to search companies")

    # =========================================================================
    # JOB CRUD (entity only)
    # =========================================================================

    async def create_job(self, data: Dict[str, Any]) -> Job:
        """Create new job."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO jobs (
                    company_id, title, location, department, seniority,
                    employment_type, remote_policy, salary_min, salary_max,
                    salary_currency, application_url, source, external_id,
                    posted_at, discovered_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
                RETURNING *
                """,
                data["company_id"],
                data["title"],
                data.get("location"),
                data.get("department"),
                data.get("seniority"),
                data.get("employment_type"),
                data.get("remote_policy"),
                data.get("salary_min"),
                data.get("salary_max"),
                data.get("salary_currency"),  # DB default: 'USD'
                data["application_url"],
                data.get("source"),
                data.get("external_id"),
                data.get("posted_at"),
                data.get("discovered_at"),  # DB default: NOW()
            )
            return Job(**dict(row))

        return await self._execute_query(query, "Failed to create job")

    async def get_job(self, job_id: str) -> Optional[Job]:
        """Fetch single job record by UUID."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM jobs WHERE id = $1",
                job_id,
            )
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch job")

    async def get_jobs(
        self,
        company_id: str,
        department: Optional[str] = None,
        active_only: bool = True,
        limit: int = 100,
    ) -> List[Job]:
        """Get jobs for a company with optional filters."""

        async def query(conn):
            conditions = ["company_id = $1"]
            params = [company_id]
            param_idx = 2

            if active_only:
                conditions.append("is_active = TRUE")

            if department:
                conditions.append(f"department ILIKE ${param_idx}")
                params.append(f"%{department}%")
                param_idx += 1

            params.append(limit)

            rows = await conn.fetch(
                f"""
                SELECT * FROM jobs
                WHERE {' AND '.join(conditions)}
                ORDER BY posted_at DESC NULLS LAST, discovered_at DESC
                LIMIT ${param_idx}
                """,  # noqa: SQL-safe - conditions built from hardcoded strings
                *params,
            )
            return [Job(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch jobs")

    async def get_jobs_for_tracked_companies(
        self,
        user_id: str,
        active_only: bool = True,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        """Get jobs from all companies the user is tracking, with company info."""

        async def query(conn):
            active_filter = "AND j.is_active = TRUE" if active_only else ""
            rows = await conn.fetch(
                f"""
                SELECT j.*, c.name AS company_name, c.domain AS company_domain,
                       c.logo_url AS company_logo_url
                FROM jobs j
                JOIN company_tracking ct ON ct.company_id = j.company_id
                JOIN companies c ON c.id = j.company_id
                WHERE ct.user_id = $1 {active_filter}
                ORDER BY j.posted_at DESC NULLS LAST
                LIMIT $2
                """,  # noqa: SQL-safe - active_filter is hardcoded
                user_id,
                limit,
            )
            return [dict(row) for row in rows]

        return await self._execute_query(
            query, "Failed to fetch jobs for tracked companies"
        )

    async def get_job_by_url(self, company_id: str, application_url: str) -> Optional[Job]:
        """Get job by company and application URL (unique constraint)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM jobs
                WHERE company_id = $1 AND application_url = $2
                """,
                company_id,
                application_url,
            )
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch job by URL")

    async def update_job(self, job_id: str, updates: Dict[str, Any]) -> Optional[Job]:
        """Apply partial updates to job record. Only allowed fields are updated."""

        async def query(conn):
            update_fields = []
            values = [job_id]
            param_num = 2

            allowed_fields = {
                "title",
                "location",
                "department",
                "seniority",
                "employment_type",
                "remote_policy",
                "salary_min",
                "salary_max",
                "salary_currency",
                "application_url",
                "enrichment",
                "enrichment_status",
                "enrichment_error",
                "enriched_at",
                "source",
                "external_id",
                "is_active",
                "deactivated_at",
                "posted_at",
            }

            for field, value in updates.items():
                if field not in allowed_fields:
                    continue

                if field == "enrichment":
                    value = dict_to_jsonb(value)
                    update_fields.append(f"{field} = ${param_num}::jsonb")
                else:
                    update_fields.append(f"{field} = ${param_num}")
                values.append(value)
                param_num += 1

            if not update_fields:
                row = await conn.fetchrow("SELECT * FROM jobs WHERE id = $1", job_id)
                return Job(**dict(row)) if row else None

            query_str = f"""
                UPDATE jobs
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1
                RETURNING *
            """  # noqa: SQL-safe - field names from allowed_fields whitelist

            row = await conn.fetchrow(query_str, *values)
            return Job(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update job")

    async def bulk_upsert_jobs(self, jobs: List[Dict[str, Any]]) -> int:
        """
        Bulk upsert jobs from scraper.

        Uses ON CONFLICT on (company_id, application_url) unique constraint.

        Returns:
            Number of jobs inserted/updated
        """

        async def transaction(conn):
            count = 0
            for data in jobs:
                await conn.fetchrow(
                    """
                    INSERT INTO jobs (
                        company_id, title, location, department, seniority,
                        employment_type, remote_policy, salary_min, salary_max,
                        salary_currency, application_url, source, external_id,
                        posted_at, discovered_at
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
                    ON CONFLICT (company_id, application_url) DO UPDATE SET
                        title = EXCLUDED.title,
                        location = EXCLUDED.location,
                        department = EXCLUDED.department,
                        seniority = EXCLUDED.seniority,
                        employment_type = EXCLUDED.employment_type,
                        remote_policy = EXCLUDED.remote_policy,
                        salary_min = EXCLUDED.salary_min,
                        salary_max = EXCLUDED.salary_max,
                        source = EXCLUDED.source,
                        external_id = EXCLUDED.external_id,
                        is_active = TRUE,
                        listing_removed_at = NULL,  -- Clear if job reappears on career page
                        updated_at = NOW()
                    RETURNING id
                    """,
                    data["company_id"],
                    data["title"],
                    data.get("location"),
                    data.get("department"),
                    data.get("seniority"),
                    data.get("employment_type"),
                    data.get("remote_policy"),
                    data.get("salary_min"),
                    data.get("salary_max"),
                    data.get("salary_currency"),  # DB default: 'USD'
                    data["application_url"],
                    data.get("source"),
                    data.get("external_id"),
                    data.get("posted_at"),
                    data.get("discovered_at"),  # DB default: NOW()
                )
                count += 1
            return count

        return await self._execute_in_transaction(transaction, "Failed to bulk upsert jobs")

    async def process_removed_listings(
        self,
        company_id: str,
        active_urls: List[str],
    ) -> Dict[str, int]:
        """
        Handle jobs that are no longer on the career page.

        For jobs tracked by ANY user: mark listing_removed_at (preserve for user pipelines)
        For jobs not tracked by any user: hard delete (no need to keep orphan data)

        Args:
            company_id: Company UUID
            active_urls: List of job URLs currently on career page

        Returns:
            Dict with 'marked_removed' and 'deleted' counts
        """

        async def transaction(conn):
            # Step 1: Mark listing_removed_at for tracked jobs (across ALL users)
            mark_result = await conn.execute(
                """
                UPDATE jobs
                SET listing_removed_at = NOW()
                WHERE company_id = $1
                  AND application_url != ALL($2)
                  AND listing_removed_at IS NULL
                  AND id IN (SELECT job_id FROM job_tracking)
                """,
                company_id,
                active_urls,
            )
            marked_count = int(mark_result.split()[-1]) if mark_result else 0

            # Step 2: Hard delete untracked jobs (no user has them in pipeline)
            delete_result = await conn.execute(
                """
                DELETE FROM jobs
                WHERE company_id = $1
                  AND application_url != ALL($2)
                  AND id NOT IN (SELECT job_id FROM job_tracking)
                """,
                company_id,
                active_urls,
            )
            deleted_count = int(delete_result.split()[-1]) if delete_result else 0

            return {"marked_removed": marked_count, "deleted": deleted_count}

        return await self._execute_in_transaction(
            transaction, "Failed to process removed listings"
        )

    async def search_jobs_by_title(
        self,
        company_id: str,
        keywords: List[str],
        active_only: bool = True,
        limit: int = 50,
    ) -> List[Job]:
        """Search jobs by title keywords (OR match)."""

        async def query(conn):
            if not keywords:
                return []

            conditions = []
            params = [company_id]
            param_idx = 2

            for keyword in keywords:
                conditions.append(f"title ILIKE ${param_idx}")
                params.append(f"%{keyword}%")
                param_idx += 1

            active_clause = "AND is_active = TRUE" if active_only else ""
            params.append(limit)

            rows = await conn.fetch(
                f"""
                SELECT * FROM jobs
                WHERE company_id = $1
                  AND ({' OR '.join(conditions)})
                  {active_clause}
                ORDER BY posted_at DESC NULLS LAST, discovered_at DESC
                LIMIT ${param_idx}
                """,  # noqa: SQL-safe - conditions built from loop, values parameterized
                *params,
            )
            return [Job(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to search jobs by title")

    # =========================================================================
    # CONTACT CRUD (entity only)
    # =========================================================================

    async def create_contact(self, data: Dict[str, Any]) -> Contact:
        """Create new contact."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO contacts (
                    company_id, first_name, last_name, email, linkedin_url,
                    title, department, seniority, apollo_id, enrichment,
                    enriched_at, source, discovered_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb, $11, $12, $13)
                RETURNING *
                """,
                data["company_id"],
                data.get("first_name"),
                data.get("last_name"),
                data.get("email"),
                data.get("linkedin_url"),
                data.get("title"),
                data.get("department"),
                data.get("seniority"),
                data.get("apollo_id"),
                dict_to_jsonb(data.get("enrichment")),
                data.get("enriched_at"),
                data.get("source"),  # Caller must specify source
                data.get("discovered_at"),  # DB default: NOW()
            )
            return Contact(**dict(row))

        return await self._execute_query(query, "Failed to create contact")

    async def get_contact(self, contact_id: str) -> Optional[Contact]:
        """Fetch single contact record by UUID."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM contacts WHERE id = $1",
                contact_id,
            )
            return Contact(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch contact")

    async def get_contacts(
        self,
        company_id: str,
        title_filter: Optional[str] = None,
        limit: int = 100,
    ) -> List[Contact]:
        """Get contacts for a company with optional title filter."""

        async def query(conn):
            if title_filter:
                rows = await conn.fetch(
                    """
                    SELECT * FROM contacts
                    WHERE company_id = $1 AND title ILIKE $2
                    ORDER BY created_at DESC
                    LIMIT $3
                    """,
                    company_id,
                    f"%{title_filter}%",
                    limit,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT * FROM contacts
                    WHERE company_id = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                    """,
                    company_id,
                    limit,
                )
            return [Contact(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts")

    async def get_contact_by_email(
        self,
        company_id: str,
        email: str,
    ) -> Optional[Contact]:
        """Get contact by company and email (unique constraint)."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM contacts
                WHERE company_id = $1 AND LOWER(email) = LOWER($2)
                """,
                company_id,
                email,
            )
            return Contact(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch contact by email")

    async def update_contact(self, contact_id: str, updates: Dict[str, Any]) -> Optional[Contact]:
        """Apply partial updates to contact record. Only allowed fields are updated."""

        async def query(conn):
            update_fields = []
            values = [contact_id]
            param_num = 2

            allowed_fields = {
                "first_name",
                "last_name",
                "email",
                "linkedin_url",
                "title",
                "department",
                "seniority",
                "apollo_id",
                "enrichment",
                "enriched_at",
                "source",
            }

            for field, value in updates.items():
                if field not in allowed_fields:
                    continue

                if field == "enrichment":
                    value = dict_to_jsonb(value)
                    update_fields.append(f"{field} = ${param_num}::jsonb")
                else:
                    update_fields.append(f"{field} = ${param_num}")
                values.append(value)
                param_num += 1

            if not update_fields:
                row = await conn.fetchrow("SELECT * FROM contacts WHERE id = $1", contact_id)
                return Contact(**dict(row)) if row else None

            query_str = f"""
                UPDATE contacts
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1
                RETURNING *
            """  # noqa: SQL-safe - field names from allowed_fields whitelist

            row = await conn.fetchrow(query_str, *values)
            return Contact(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update contact")

    async def bulk_upsert_contacts(self, contacts: List[Dict[str, Any]]) -> int:
        """
        Bulk upsert contacts from Apollo.

        Uses apollo_id to check for existing contacts (manual upsert).
        Contacts are saved even without email - can be enriched later.

        Returns:
            Number of contacts inserted/updated
        """

        async def transaction(conn):
            count = 0
            for data in contacts:
                # Skip contacts without apollo_id (need unique identifier)
                if not data.get("apollo_id"):
                    continue

                # Check if contact exists by apollo_id
                existing = await conn.fetchrow(
                    "SELECT id FROM contacts WHERE company_id = $1 AND apollo_id = $2",
                    data["company_id"],
                    data["apollo_id"],
                )

                if existing:
                    # Update existing contact
                    await conn.execute(
                        """
                        UPDATE contacts SET
                            first_name = COALESCE($2, first_name),
                            last_name = COALESCE($3, last_name),
                            email = COALESCE($4, email),
                            linkedin_url = COALESCE($5, linkedin_url),
                            title = COALESCE($6, title),
                            department = COALESCE($7, department),
                            seniority = COALESCE($8, seniority),
                            enrichment = COALESCE($9::jsonb, enrichment),
                            enriched_at = COALESCE($10, enriched_at),
                            updated_at = NOW()
                        WHERE id = $1
                        """,
                        existing["id"],
                        data.get("first_name"),
                        data.get("last_name"),
                        data.get("email"),
                        data.get("linkedin_url"),
                        data.get("title"),
                        data.get("department"),
                        data.get("seniority"),
                        dict_to_jsonb(data.get("enrichment")),
                        data.get("enriched_at"),
                    )
                else:
                    # Insert new contact
                    await conn.execute(
                        """
                        INSERT INTO contacts (
                            company_id, first_name, last_name, email, linkedin_url,
                            title, department, seniority, apollo_id, enrichment,
                            enriched_at, source, discovered_at
                        )
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb, $11, $12, $13)
                        """,
                        data["company_id"],
                        data.get("first_name"),
                        data.get("last_name"),
                        data.get("email"),
                        data.get("linkedin_url"),
                        data.get("title"),
                        data.get("department"),
                        data.get("seniority"),
                        data["apollo_id"],
                        dict_to_jsonb(data.get("enrichment")),
                        data.get("enriched_at"),
                        data.get("source"),
                        data.get("discovered_at"),
                    )
                count += 1
            return count

        return await self._execute_in_transaction(transaction, "Failed to bulk upsert contacts")

    async def search_contacts_by_title(
        self,
        company_id: str,
        keywords: List[str],
        limit: int = 50,
    ) -> List[Contact]:
        """Search contacts by title keywords (OR match)."""

        async def query(conn):
            if not keywords:
                return []

            conditions = []
            params = [company_id]
            param_idx = 2

            for keyword in keywords:
                conditions.append(f"title ILIKE ${param_idx}")
                params.append(f"%{keyword}%")
                param_idx += 1

            params.append(limit)

            rows = await conn.fetch(
                f"""
                SELECT * FROM contacts
                WHERE company_id = $1 AND ({' OR '.join(conditions)})
                ORDER BY created_at DESC
                LIMIT ${param_idx}
                """,  # noqa: SQL-safe - conditions built from loop, values parameterized
                *params,
            )
            return [Contact(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to search contacts by title")

    # =========================================================================
    # NEWS STATUS (news content stored in signals JSONB via MCP)
    # =========================================================================

    async def update_news_status(
        self,
        company_id: str,
        status: str,
        blog_url: Optional[str] = None,
        error: Optional[str] = None,
    ) -> None:
        """Update company news discovery status."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE companies
                SET news_status = $2,
                    news_updated_at = NOW(),
                    blog_url = COALESCE($3, blog_url),
                    news_error = $4
                WHERE id = $1
                """,
                company_id,
                status,
                blog_url,
                error,
            )

        await self._execute_query(query, "Failed to update news status")

    async def upsert_news_article(
        self,
        company_id: str,
        article_url: str,
        headline: Optional[str] = None,
        tldr: Optional[str] = None,
        published_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Upsert a news article for a company.

        Uses ON CONFLICT on (company_id, article_url) unique constraint.

        Args:
            company_id: Company UUID
            article_url: URL of the article (unique per company)
            headline: Article headline
            tldr: Claude-generated summary
            published_date: When the article was published

        Returns:
            Dict with article data including id
        """

        # Parse published_date if it's a string
        parsed_date = None
        if published_date:
            if isinstance(published_date, str):
                try:
                    parsed_date = datetime.fromisoformat(published_date.replace('Z', '+00:00')).date()
                except ValueError:
                    # Try parsing as date only
                    try:
                        parsed_date = datetime.strptime(published_date[:10], '%Y-%m-%d').date()
                    except ValueError:
                        parsed_date = None
            elif hasattr(published_date, 'date'):
                parsed_date = published_date.date()

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO company_news (
                    company_id, article_url, headline, tldr, published_date,
                    generated_at
                )
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (company_id, article_url) DO UPDATE SET
                    headline = COALESCE(EXCLUDED.headline, company_news.headline),
                    tldr = COALESCE(EXCLUDED.tldr, company_news.tldr),
                    published_date = COALESCE(EXCLUDED.published_date, company_news.published_date),
                    generated_at = CASE
                        WHEN EXCLUDED.tldr IS NOT NULL THEN NOW()
                        ELSE company_news.generated_at
                    END
                RETURNING *
                """,
                company_id,
                article_url,
                headline,
                tldr,
                parsed_date,
                datetime.now(timezone.utc) if tldr else None,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to upsert news article")

    async def get_news_articles(
        self,
        company_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Get news articles for a company, ordered by published date (newest first).

        Args:
            company_id: Company UUID
            limit: Maximum number of articles to return (default 10)

        Returns:
            List of article dicts with id, article_url, headline, tldr, published_date, etc.
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM company_news
                WHERE company_id = $1
                ORDER BY published_date DESC NULLS LAST, discovered_at DESC
                LIMIT $2
                """,
                company_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch news articles")

    # =========================================================================
    # RESEARCH REPORTS
    # =========================================================================

    async def save_research_report(
        self,
        company_id: str,
        report: Dict[str, Any],
    ) -> Company:
        """Store Claude web search research report as JSONB on company."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE companies
                SET research_report = $2::jsonb,
                    research_generated_at = NOW(),
                    research_status = 'complete'
                WHERE id = $1
                RETURNING *
                """,
                company_id,
                json.dumps(report),
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to save research report")

    async def get_research_report(self, company_id: str) -> Optional[Dict[str, Any]]:
        """Get research report for a company."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT research_report, research_generated_at, research_status
                FROM companies
                WHERE id = $1
                """,
                company_id,
            )
            if row and row["research_report"]:
                return {
                    "report": row_to_dict(row)["research_report"],
                    "generated_at": row["research_generated_at"],
                    "status": row["research_status"],
                }
            return None

        return await self._execute_query(query, "Failed to fetch research report")

    async def save_culture_review(
        self,
        company_id: str,
        review: Dict[str, Any],
    ) -> Company:
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE companies
                SET culture_review = $2::jsonb,
                    culture_review_generated_at = NOW(),
                    culture_review_status = 'complete'
                WHERE id = $1
                RETURNING *
                """,
                company_id,
                json.dumps(review),
            )
            return Company(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to save culture review")

    async def get_culture_review(self, company_id: str) -> Optional[Dict[str, Any]]:
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT culture_review, culture_review_generated_at, culture_review_status
                FROM companies
                WHERE id = $1
                """,
                company_id,
            )
            if row and row["culture_review"]:
                return {
                    "review": row_to_dict(row)["culture_review"],
                    "generated_at": row["culture_review_generated_at"],
                    "status": row["culture_review_status"],
                }
            return None

        return await self._execute_query(query, "Failed to fetch culture review")

    async def get_companies_needing_culture_refresh(
        self,
        max_age_days: int = 90,
        limit: int = 50,
    ) -> List[Company]:
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM companies
                WHERE website IS NOT NULL
                AND (
                    culture_review_status IS NULL
                    OR (
                        culture_review_status = 'complete'
                        AND culture_review_generated_at < NOW() - INTERVAL '1 day' * $1
                    )
                    OR culture_review_status = 'failed'
                )
                AND (culture_review_status IS NULL OR culture_review_status NOT IN ('queued', 'processing'))
                ORDER BY culture_review_generated_at ASC NULLS FIRST
                LIMIT $2
                """,
                max_age_days,
                limit,
            )
            return [Company(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch companies for culture refresh")

    async def set_research_status(self, company_id: str, status: str) -> bool:
        """
        Set research status atomically.

        Only succeeds if not already 'processing' (prevents race conditions).

        Returns:
            True if status was set, False if already processing
        """

        async def query(conn):
            result = await conn.execute(
                """
                UPDATE companies
                SET research_status = $2
                WHERE id = $1
                AND (research_status IS NULL OR research_status != 'processing')
                """,
                company_id,
                status,
            )
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to set research status")

    # =========================================================================
    # JOBS SCRAPING STATUS
    # =========================================================================

    async def set_jobs_scrape_status(
        self,
        company_id: str,
        status: str,
        error: Optional[str] = None,
    ) -> bool:
        """
        Update jobs scrape status on company.

        Returns True if status was set, False if blocked (e.g., already queued/processing).
        When setting to "queued", atomically checks that status isn't already queued/processing.
        """

        async def query(conn):
            if status == "complete":
                await conn.execute(
                    """
                    UPDATE companies
                    SET jobs_scrape_status = $2,
                        jobs_scrape_error = NULL,
                        last_jobs_scrape_at = NOW()
                    WHERE id = $1
                    """,
                    company_id,
                    status,
                )
                return True
            elif status == "queued":
                # Atomic check: only queue if not already queued/processing
                result = await conn.execute(
                    """
                    UPDATE companies
                    SET jobs_scrape_status = $2,
                        jobs_scrape_error = NULL
                    WHERE id = $1
                      AND (jobs_scrape_status IS NULL
                           OR jobs_scrape_status NOT IN ('queued', 'processing'))
                    """,
                    company_id,
                    status,
                )
                # Returns "UPDATE N" - check if N > 0
                return result == "UPDATE 1"
            else:
                await conn.execute(
                    """
                    UPDATE companies
                    SET jobs_scrape_status = $2,
                        jobs_scrape_error = $3
                    WHERE id = $1
                    """,
                    company_id,
                    status,
                    error,
                )
                return True

        return await self._execute_query(query, "Failed to update jobs scrape status")

    async def increment_discovery_count(self, company_id: str) -> None:
        """
        Increment the discovery count for rate limiting.

        If the 24-hour window has expired, resets count to 1 and starts a new window.
        Otherwise, increments the existing count.
        """

        async def query(conn):
            # Atomic increment with window reset if expired
            await conn.execute(
                """
                UPDATE companies
                SET
                    jobs_discovery_count = CASE
                        WHEN jobs_discovery_reset_at IS NULL
                             OR jobs_discovery_reset_at < NOW() - INTERVAL '24 hours'
                        THEN 1
                        ELSE jobs_discovery_count + 1
                    END,
                    jobs_discovery_reset_at = CASE
                        WHEN jobs_discovery_reset_at IS NULL
                             OR jobs_discovery_reset_at < NOW() - INTERVAL '24 hours'
                        THEN NOW()
                        ELSE jobs_discovery_reset_at
                    END
                WHERE id = $1
                """,
                company_id,
            )

        await self._execute_query(query, "Failed to increment discovery count")

    async def set_contact_search_status(
        self,
        company_id: str,
        status: str,
        error: Optional[str] = None,
    ) -> None:
        """Update contact search status on company."""

        async def query(conn):
            if status == "complete":
                await conn.execute(
                    """
                    UPDATE companies
                    SET contact_search_status = $2,
                        contact_search_error = NULL,
                        last_contact_search_at = NOW()
                    WHERE id = $1
                    """,
                    company_id,
                    status,
                )
            else:
                await conn.execute(
                    """
                    UPDATE companies
                    SET contact_search_status = $2,
                        contact_search_error = $3
                    WHERE id = $1
                    """,
                    company_id,
                    status,
                    error,
                )

        await self._execute_query(query, "Failed to update contact search status")

    async def get_all_for_export(self) -> List[Dict[str, Any]]:
        """Export all companies with Apollo enrichment fields for local cache."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    id, name, domain, apollo_id,
                    industry, company_size, location, logo_url,
                    website, description, enrichment
                FROM companies
                WHERE domain IS NOT NULL
                ORDER BY name
                """
            )
            results = []
            for row in rows:
                company = {
                    "id": str(row["id"]),
                    "name": row["name"],
                    "domain": row["domain"],
                    "apollo_id": row["apollo_id"],
                    "industry": row["industry"],
                    "logo_url": row["logo_url"],
                    "website": row["website"],
                    "description": row["description"],
                }
                # Parse location back to city/state/country for local cache
                location = row["location"]
                if location:
                    parts = [p.strip() for p in location.split(",")]
                    if len(parts) >= 1:
                        company["city"] = parts[0]
                    if len(parts) >= 2:
                        company["state"] = parts[1]
                    if len(parts) >= 3:
                        company["country"] = parts[2]
                # Parse company_size back to employee_count estimate
                company_size = row["company_size"]
                if company_size:
                    size_map = {
                        "1-10": 5,
                        "11-50": 30,
                        "51-200": 125,
                        "201-1000": 500,
                        "1000+": 2000,
                    }
                    company["employee_count"] = size_map.get(company_size)
                # Include enrichment fields
                enrichment = row["enrichment"]
                if enrichment:
                    if isinstance(enrichment, str):
                        import json
                        enrichment = json.loads(enrichment)
                    company["revenue"] = enrichment.get("revenue")
                    company["funding_stage"] = enrichment.get("funding_stage")
                    company["funding_total"] = enrichment.get("funding_total")
                    company["phone"] = enrichment.get("phone")
                    company["technologies"] = enrichment.get("technologies")
                    company["linkedin_url"] = enrichment.get("linkedin_url")
                results.append(company)
            return results

        return await self._execute_query(query, "Failed to export companies")


companies_dao = CompaniesDAO()
