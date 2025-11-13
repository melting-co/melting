# Jobs & Companies Infrastructure Implementation Plan

## Overview
Build the complete infrastructure for Jobs and Companies domains following the existing auth/users pattern. This includes database schema, DAOs, managers, API routes, and tests. The scraper will be built separately in a future phase.

## Architecture Decisions (from user input)

1. **Scraper Architecture**: Independent scraper module that runs as background job (Celery), populates database. Job manager reads/queries only. Future: job manager can request scraping jobs.

2. **S3 Preparation**: Add both S3 key columns (nullable) AND temporary TEXT columns for raw HTML/markdown. Store in TEXT initially, migrate to S3 later.

3. **Development Approach**: Infrastructure first (database, DAO, manager, API), scraper second. Validate architecture with manual data before building scraper.

4. **Job Lifecycle**:
   - Unique constraint on `(company_id, application_url)` to prevent duplicates
   - Track job status with `is_active` and `deactivated_at` fields
   - No version history for MVP

## Phase 1: Database Schema & Migration

### Files to Create

**1. `scripts/migrations/v0.1.0_to_v0.2.0_add_jobs_companies.sql`**

```sql
-- Companies table
CREATE TABLE companies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    website TEXT,
    career_page_url TEXT,

    -- S3 storage (for future use)
    logo_s3_key TEXT,

    -- Company details
    description TEXT,
    industry VARCHAR(100),
    company_size VARCHAR(50),
    location VARCHAR(255),

    -- Scraper metadata
    scraper_config JSONB DEFAULT '{}'::JSONB,
    last_scraped_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Jobs table
CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Core job data
    title VARCHAR(500) NOT NULL,
    location VARCHAR(255),
    role_type VARCHAR(100),
    seniority_level VARCHAR(50),
    employment_type VARCHAR(50),
    remote_policy VARCHAR(50),

    -- Salary (optional)
    salary_min INTEGER,
    salary_max INTEGER,
    salary_currency VARCHAR(3) DEFAULT 'USD',

    -- Job content (in DB for search - stored temporarily until S3 migration)
    description TEXT,
    requirements TEXT,
    benefits TEXT,

    -- Raw scraper data (temporary TEXT storage, will move to S3)
    raw_html_temp TEXT,
    markdown_temp TEXT,

    -- S3 storage keys (nullable for now, populate when S3 is integrated)
    raw_html_s3_key TEXT,
    markdown_s3_key TEXT,

    -- Application info
    application_url TEXT NOT NULL,
    posted_date TIMESTAMP,

    -- Scraper metadata
    scraper_source VARCHAR(50),
    scraper_metadata JSONB DEFAULT '{}'::JSONB,
    scraped_at TIMESTAMP DEFAULT NOW(),

    -- Job lifecycle status
    is_active BOOLEAN DEFAULT TRUE,
    deactivated_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Unique constraint: prevent duplicate jobs
    CONSTRAINT unique_job_per_company UNIQUE (company_id, application_url)
);

-- Indexes for companies
CREATE INDEX idx_companies_name ON companies(name);
CREATE INDEX idx_companies_website ON companies(website);

-- Indexes for jobs
CREATE INDEX idx_jobs_company_id ON jobs(company_id);
CREATE INDEX idx_jobs_is_active ON jobs(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_jobs_title ON jobs(title);
CREATE INDEX idx_jobs_location ON jobs(location);
CREATE INDEX idx_jobs_role_type ON jobs(role_type);
CREATE INDEX idx_jobs_posted_date ON jobs(posted_date DESC);
CREATE INDEX idx_jobs_scraped_at ON jobs(scraped_at DESC);

-- Full-text search indexes
CREATE INDEX idx_jobs_title_fts ON jobs USING gin(to_tsvector('english', title));
CREATE INDEX idx_jobs_description_fts ON jobs USING gin(to_tsvector('english', COALESCE(description, '')));

-- Update trigger for companies
CREATE TRIGGER update_companies_updated_at
    BEFORE UPDATE ON companies
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update trigger for jobs
CREATE TRIGGER update_jobs_updated_at
    BEFORE UPDATE ON jobs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.2.0', 'Add companies and jobs tables for job search infrastructure');
```

**2. Update `scripts/create_database.sql`**
- Add the same schema changes after the users table
- Update version at top: `-- Schema Version: v0.2.0`
- Update version history section

## Phase 2: Pydantic Models

### Files to Modify

**`src/melting/core/dao/models.py`**

Add two new models:

```python
class Company(BaseModel):
    id: str
    name: str
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    logo_s3_key: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    scraper_config: Dict[str, Any] = {}
    last_scraped_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @field_validator('id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        if isinstance(v, UUID):
            return str(v)
        return v

    class Config:
        from_attributes = True


class Job(BaseModel):
    id: str
    company_id: str
    title: str
    location: Optional[str] = None
    role_type: Optional[str] = None
    seniority_level: Optional[str] = None
    employment_type: Optional[str] = None
    remote_policy: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    description: Optional[str] = None
    requirements: Optional[str] = None
    benefits: Optional[str] = None
    raw_html_temp: Optional[str] = None
    markdown_temp: Optional[str] = None
    raw_html_s3_key: Optional[str] = None
    markdown_s3_key: Optional[str] = None
    application_url: str
    posted_date: Optional[datetime] = None
    scraper_source: Optional[str] = None
    scraper_metadata: Dict[str, Any] = {}
    scraped_at: Optional[datetime] = None
    is_active: bool = True
    deactivated_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @field_validator('id', 'company_id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        if isinstance(v, UUID):
            return str(v)
        return v

    class Config:
        from_attributes = True
```

## Phase 3: Companies Domain

### Files to Create

**1. `src/melting/core/companies/companies_dao.py`**

```python
"""Data Access Object for companies table"""
from typing import Optional, List, Dict, Any
from melting.core.common.database import acquire_connection, release_connection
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
        """Get company by exact name"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM companies WHERE name = $1",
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
                    data.get("scraper_config", {})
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


# Global singleton instance
companies_dao = CompaniesDAO()
```

**2. `src/melting/core/companies/company_manager.py`**

```python
"""Business logic for managing companies"""
from typing import Optional, List, Dict, Any
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class CompanyManager:
    """Manager for company business logic"""

    async def get_company(self, company_id: str) -> Dict[str, Any]:
        """Get company by ID"""
        from melting.core.companies.companies_dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException(f"Company not found")

        return company.model_dump()

    async def create_company(
        self,
        name: str,
        website: Optional[str] = None,
        career_page_url: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Create new company"""
        from melting.core.companies.companies_dao import companies_dao

        # Validation
        if not name or not name.strip():
            raise ValidationException("Company name is required")

        # Check for duplicate
        existing = await companies_dao.get_by_name(name)
        if existing:
            raise ValidationException(f"Company with name '{name}' already exists")

        # Create company
        data = {
            "name": name.strip(),
            "website": website,
            "career_page_url": career_page_url,
            **kwargs
        }

        company = await companies_dao.create(data)
        return company.model_dump()

    async def search_companies(self, query: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Search companies by name"""
        from melting.core.companies.companies_dao import companies_dao

        if not query or not query.strip():
            raise ValidationException("Search query is required")

        companies = await companies_dao.search(query.strip(), limit=limit)
        return [c.model_dump() for c in companies]

    async def list_companies(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List all companies with pagination"""
        from melting.core.companies.companies_dao import companies_dao

        companies = await companies_dao.list_all(limit=limit, offset=offset)
        return [c.model_dump() for c in companies]


# Global singleton instance
company_manager = CompanyManager()


def get_company_manager() -> CompanyManager:
    """Get the company manager singleton"""
    return company_manager
```

**3. `src/melting/core/companies/__init__.py`**

```python
"""Companies domain - company management"""
from melting.core.companies.company_manager import company_manager, get_company_manager
from melting.core.companies.companies_dao import companies_dao

__all__ = ["company_manager", "get_company_manager", "companies_dao"]
```

## Phase 4: Jobs Domain

### Files to Create

**1. `src/melting/core/jobs/jobs_dao.py`**

```python
"""Data Access Object for jobs table"""
from typing import Optional, List, Dict, Any
from melting.core.common.database import acquire_connection, release_connection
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
                        scraper_source, scraper_metadata
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19)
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
                    data.get("scraper_metadata", {})
                )
                return Job(**dict(row))
        except Exception as e:
            raise SystemOperationException("Failed to create job", e)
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
                            scraper_source, scraper_metadata
                        )
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19)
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
                            scraper_metadata = EXCLUDED.scraper_metadata,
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
                        data.get("scraper_metadata", {})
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
```

**2. `src/melting/core/jobs/job_manager.py`**

```python
"""Business logic for managing jobs"""
from typing import Optional, List, Dict, Any
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class JobManager:
    """Manager for job business logic"""

    async def get_job(self, job_id: str) -> Dict[str, Any]:
        """Get job by ID"""
        from melting.core.jobs.jobs_dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        return job.model_dump()

    async def create_job(
        self,
        company_id: str,
        title: str,
        application_url: str,
        **kwargs
    ) -> Dict[str, Any]:
        """Create new job"""
        from melting.core.jobs.jobs_dao import jobs_dao
        from melting.core.companies.companies_dao import companies_dao

        # Validation
        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        if not title or not title.strip():
            raise ValidationException("Job title is required")

        if not application_url or not application_url.strip():
            raise ValidationException("Application URL is required")

        # Verify company exists
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ValidationException("Invalid company ID")

        # Create job
        data = {
            "company_id": company_id,
            "title": title.strip(),
            "application_url": application_url.strip(),
            **kwargs
        }

        job = await jobs_dao.create(data)
        return job.model_dump()

    async def search_jobs(
        self,
        company_id: Optional[str] = None,
        title: Optional[str] = None,
        location: Optional[str] = None,
        role_type: Optional[str] = None,
        is_active: bool = True,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Search jobs with filters"""
        from melting.core.jobs.jobs_dao import jobs_dao

        jobs = await jobs_dao.search(
            company_id=company_id,
            title=title,
            location=location,
            role_type=role_type,
            is_active=is_active,
            limit=limit,
            offset=offset
        )

        return {
            "jobs": [j.model_dump() for j in jobs],
            "count": len(jobs),
            "limit": limit,
            "offset": offset
        }

    async def deactivate_job(self, job_id: str) -> Dict[str, Any]:
        """Mark job as inactive"""
        from melting.core.jobs.jobs_dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await jobs_dao.deactivate(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        return job.model_dump()

    async def bulk_upsert_jobs(self, jobs_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Bulk upsert jobs (for scraper use)"""
        from melting.core.jobs.jobs_dao import jobs_dao

        if not jobs_data:
            raise ValidationException("Jobs data is required")

        # Validate each job has required fields
        for job_data in jobs_data:
            if not job_data.get("company_id"):
                raise ValidationException("Each job must have a company_id")
            if not job_data.get("title"):
                raise ValidationException("Each job must have a title")
            if not job_data.get("application_url"):
                raise ValidationException("Each job must have an application_url")

        jobs = await jobs_dao.bulk_upsert(jobs_data)

        return {
            "jobs": [j.model_dump() for j in jobs],
            "count": len(jobs)
        }


# Global singleton instance
job_manager = JobManager()


def get_job_manager() -> JobManager:
    """Get the job manager singleton"""
    return job_manager
```

**3. `src/melting/core/jobs/__init__.py`**

```python
"""Jobs domain - job search and management"""
from melting.core.jobs.job_manager import job_manager, get_job_manager
from melting.core.jobs.jobs_dao import jobs_dao

__all__ = ["job_manager", "get_job_manager", "jobs_dao"]
```

## Phase 5: API Routes

### Files to Create

**1. `src/melting/api/routes/companies.py`**

```python
"""API routes for companies"""
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional, Dict, Any
from melting.core.companies import get_company_manager

router = APIRouter(prefix="/api/companies", tags=["companies"])


class CreateCompanyRequest(BaseModel):
    name: str
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None


@router.get("/{company_id}")
async def get_company(company_id: str) -> Dict[str, Any]:
    """Get company by ID"""
    company_manager = get_company_manager()
    company = await company_manager.get_company(company_id)

    return {
        "status": "success",
        "data": company
    }


@router.post("/search")
async def search_companies(
    query: str = Query(..., min_length=1),
    limit: int = Query(100, ge=1, le=1000)
) -> Dict[str, Any]:
    """Search companies by name"""
    company_manager = get_company_manager()
    companies = await company_manager.search_companies(query, limit=limit)

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "count": len(companies)
        }
    }


@router.get("")
async def list_companies(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
) -> Dict[str, Any]:
    """List all companies with pagination"""
    company_manager = get_company_manager()
    companies = await company_manager.list_companies(limit=limit, offset=offset)

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "count": len(companies),
            "limit": limit,
            "offset": offset
        }
    }


@router.post("")
async def create_company(request: CreateCompanyRequest) -> Dict[str, Any]:
    """Create new company"""
    company_manager = get_company_manager()
    company = await company_manager.create_company(**request.model_dump())

    return {
        "status": "success",
        "message": "Company created successfully",
        "data": company
    }
```

**2. `src/melting/api/routes/jobs.py`**

```python
"""API routes for jobs"""
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from melting.core.jobs import get_job_manager

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class CreateJobRequest(BaseModel):
    company_id: str
    title: str
    application_url: str
    location: Optional[str] = None
    role_type: Optional[str] = None
    seniority_level: Optional[str] = None
    employment_type: Optional[str] = None
    remote_policy: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    description: Optional[str] = None
    requirements: Optional[str] = None
    benefits: Optional[str] = None


class BulkUpsertJobsRequest(BaseModel):
    jobs: List[Dict[str, Any]]


@router.get("/{job_id}")
async def get_job(job_id: str) -> Dict[str, Any]:
    """Get job by ID"""
    job_manager = get_job_manager()
    job = await job_manager.get_job(job_id)

    return {
        "status": "success",
        "data": job
    }


@router.post("/search")
async def search_jobs(
    company_id: Optional[str] = None,
    title: Optional[str] = None,
    location: Optional[str] = None,
    role_type: Optional[str] = None,
    is_active: bool = True,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
) -> Dict[str, Any]:
    """Search jobs with filters"""
    job_manager = get_job_manager()
    result = await job_manager.search_jobs(
        company_id=company_id,
        title=title,
        location=location,
        role_type=role_type,
        is_active=is_active,
        limit=limit,
        offset=offset
    )

    return {
        "status": "success",
        "data": result
    }


@router.post("")
async def create_job(request: CreateJobRequest) -> Dict[str, Any]:
    """Create new job"""
    job_manager = get_job_manager()
    job = await job_manager.create_job(**request.model_dump())

    return {
        "status": "success",
        "message": "Job created successfully",
        "data": job
    }


@router.post("/bulk")
async def bulk_upsert_jobs(request: BulkUpsertJobsRequest) -> Dict[str, Any]:
    """Bulk upsert jobs (insert or update if exists)"""
    job_manager = get_job_manager()
    result = await job_manager.bulk_upsert_jobs(request.jobs)

    return {
        "status": "success",
        "message": f"Successfully upserted {result['count']} jobs",
        "data": result
    }


@router.post("/{job_id}/deactivate")
async def deactivate_job(job_id: str) -> Dict[str, Any]:
    """Mark job as inactive"""
    job_manager = get_job_manager()
    job = await job_manager.deactivate_job(job_id)

    return {
        "status": "success",
        "message": "Job deactivated successfully",
        "data": job
    }
```

**3. Register routes in main FastAPI app**

Update the main app file (likely `src/melting/api/main.py` or `src/melting/main.py`) to include the new routes:

```python
from melting.api.routes import companies, jobs

app.include_router(companies.router)
app.include_router(jobs.router)
```

## Phase 6: Module Tests

### Files to Create

**1. `tests/module/test_companies_dao.py`**

```python
"""Module tests for CompaniesDAO"""
import pytest
from melting.core.companies.companies_dao import companies_dao
from melting.core.exceptions import SystemOperationException


@pytest.mark.asyncio
async def test_create_company(clean_database):
    """Test creating a company"""
    data = {
        "name": "Test Company",
        "website": "https://testcompany.com",
        "career_page_url": "https://testcompany.com/careers",
        "description": "A test company",
        "industry": "Technology"
    }

    company = await companies_dao.create(data)

    assert company.name == "Test Company"
    assert company.website == "https://testcompany.com"
    assert company.industry == "Technology"
    assert company.id is not None


@pytest.mark.asyncio
async def test_get_company_by_id(clean_database):
    """Test getting company by ID"""
    # Create company
    data = {"name": "Test Company", "website": "https://test.com"}
    created = await companies_dao.create(data)

    # Fetch by ID
    company = await companies_dao.get_by_id(created.id)

    assert company is not None
    assert company.id == created.id
    assert company.name == "Test Company"


@pytest.mark.asyncio
async def test_get_company_by_name(clean_database):
    """Test getting company by name"""
    data = {"name": "Unique Company", "website": "https://unique.com"}
    await companies_dao.create(data)

    company = await companies_dao.get_by_name("Unique Company")

    assert company is not None
    assert company.name == "Unique Company"


@pytest.mark.asyncio
async def test_search_companies(clean_database):
    """Test searching companies"""
    # Create multiple companies
    await companies_dao.create({"name": "Apple Inc", "website": "https://apple.com"})
    await companies_dao.create({"name": "Google LLC", "website": "https://google.com"})
    await companies_dao.create({"name": "Appian Corp", "website": "https://appian.com"})

    # Search for "app"
    results = await companies_dao.search("app")

    assert len(results) == 2  # Apple and Appian
    names = [c.name for c in results]
    assert "Apple Inc" in names
    assert "Appian Corp" in names
```

**2. `tests/module/test_company_manager.py`**

```python
"""Module tests for CompanyManager"""
import pytest
from melting.core.companies import company_manager
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_create_company(clean_database):
    """Test creating a company via manager"""
    company = await company_manager.create_company(
        name="Test Corp",
        website="https://test.com",
        industry="Technology"
    )

    assert company["name"] == "Test Corp"
    assert company["website"] == "https://test.com"
    assert company["id"] is not None


@pytest.mark.asyncio
async def test_create_company_without_name(clean_database):
    """Test that creating company without name fails"""
    with pytest.raises(ValidationException, match="Company name is required"):
        await company_manager.create_company(name="", website="https://test.com")


@pytest.mark.asyncio
async def test_create_duplicate_company(clean_database):
    """Test that duplicate company names are rejected"""
    await company_manager.create_company(name="Unique Corp", website="https://unique.com")

    with pytest.raises(ValidationException, match="already exists"):
        await company_manager.create_company(name="Unique Corp", website="https://different.com")


@pytest.mark.asyncio
async def test_search_companies(clean_database):
    """Test searching companies"""
    await company_manager.create_company(name="Tech Startup", website="https://tech.com")
    await company_manager.create_company(name="Tech Giant", website="https://giant.com")

    results = await company_manager.search_companies("tech")

    assert len(results) == 2
```

**3. `tests/module/test_jobs_dao.py`**

```python
"""Module tests for JobsDAO"""
import pytest
from melting.core.jobs.jobs_dao import jobs_dao
from melting.core.companies.companies_dao import companies_dao


@pytest.fixture
async def test_company(clean_database):
    """Create a test company"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })
    return company


@pytest.mark.asyncio
async def test_create_job(test_company):
    """Test creating a job"""
    data = {
        "company_id": test_company.id,
        "title": "Backend Engineer",
        "application_url": "https://test.com/jobs/backend",
        "location": "San Francisco",
        "role_type": "Backend",
        "description": "Build awesome stuff"
    }

    job = await jobs_dao.create(data)

    assert job.title == "Backend Engineer"
    assert job.company_id == test_company.id
    assert job.is_active is True


@pytest.mark.asyncio
async def test_unique_constraint(test_company):
    """Test that duplicate jobs are prevented by unique constraint"""
    data = {
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/123"
    }

    # First insert succeeds
    await jobs_dao.create(data)

    # Second insert with same company_id + application_url should fail
    from melting.core.exceptions import SystemOperationException
    with pytest.raises(SystemOperationException):
        await jobs_dao.create(data)


@pytest.mark.asyncio
async def test_bulk_upsert(test_company):
    """Test bulk upsert with updates"""
    jobs_data = [
        {
            "company_id": test_company.id,
            "title": "Engineer 1",
            "application_url": "https://test.com/jobs/1",
            "description": "Original description"
        },
        {
            "company_id": test_company.id,
            "title": "Engineer 2",
            "application_url": "https://test.com/jobs/2"
        }
    ]

    # First upsert
    result1 = await jobs_dao.bulk_upsert(jobs_data)
    assert len(result1) == 2

    # Update first job
    jobs_data[0]["description"] = "Updated description"

    # Second upsert (should update job 1)
    result2 = await jobs_dao.bulk_upsert(jobs_data)
    assert len(result2) == 2
    assert result2[0].description == "Updated description"


@pytest.mark.asyncio
async def test_search_jobs(test_company):
    """Test searching jobs"""
    # Create multiple jobs
    await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Backend Engineer",
        "application_url": "https://test.com/jobs/1",
        "location": "SF",
        "role_type": "Backend"
    })
    await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Frontend Engineer",
        "application_url": "https://test.com/jobs/2",
        "location": "NY",
        "role_type": "Frontend"
    })

    # Search by role type
    backend_jobs = await jobs_dao.search(role_type="Backend")
    assert len(backend_jobs) == 1
    assert backend_jobs[0].title == "Backend Engineer"

    # Search by location
    sf_jobs = await jobs_dao.search(location="SF")
    assert len(sf_jobs) == 1


@pytest.mark.asyncio
async def test_deactivate_job(test_company):
    """Test deactivating a job"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Test Job",
        "application_url": "https://test.com/jobs/1"
    })

    assert job.is_active is True

    # Deactivate
    updated = await jobs_dao.deactivate(job.id)

    assert updated.is_active is False
    assert updated.deactivated_at is not None
```

**4. `tests/module/test_job_manager.py`**

```python
"""Module tests for JobManager"""
import pytest
from melting.core.jobs import job_manager
from melting.core.companies import company_manager
from melting.core.exceptions import ValidationException


@pytest.fixture
async def test_company(clean_database):
    """Create a test company"""
    return await company_manager.create_company(
        name="Test Company",
        website="https://test.com"
    )


@pytest.mark.asyncio
async def test_create_job(test_company):
    """Test creating a job via manager"""
    job = await job_manager.create_job(
        company_id=test_company["id"],
        title="Software Engineer",
        application_url="https://test.com/jobs/1",
        location="Remote",
        role_type="Backend"
    )

    assert job["title"] == "Software Engineer"
    assert job["company_id"] == test_company["id"]


@pytest.mark.asyncio
async def test_create_job_validation(test_company):
    """Test job creation validation"""
    # Missing title
    with pytest.raises(ValidationException, match="title is required"):
        await job_manager.create_job(
            company_id=test_company["id"],
            title="",
            application_url="https://test.com/jobs/1"
        )

    # Missing URL
    with pytest.raises(ValidationException, match="Application URL is required"):
        await job_manager.create_job(
            company_id=test_company["id"],
            title="Engineer",
            application_url=""
        )


@pytest.mark.asyncio
async def test_search_jobs(test_company):
    """Test searching jobs"""
    # Create multiple jobs
    await job_manager.create_job(
        company_id=test_company["id"],
        title="Backend Engineer",
        application_url="https://test.com/jobs/1",
        role_type="Backend"
    )
    await job_manager.create_job(
        company_id=test_company["id"],
        title="Frontend Engineer",
        application_url="https://test.com/jobs/2",
        role_type="Frontend"
    )

    # Search
    result = await job_manager.search_jobs(role_type="Backend")

    assert result["count"] == 1
    assert result["jobs"][0]["title"] == "Backend Engineer"


@pytest.mark.asyncio
async def test_bulk_upsert(test_company):
    """Test bulk upsert via manager"""
    jobs_data = [
        {
            "company_id": test_company["id"],
            "title": "Job 1",
            "application_url": "https://test.com/jobs/1"
        },
        {
            "company_id": test_company["id"],
            "title": "Job 2",
            "application_url": "https://test.com/jobs/2"
        }
    ]

    result = await job_manager.bulk_upsert_jobs(jobs_data)

    assert result["count"] == 2
```

## Phase 7: Database Setup & Validation

### Tasks

1. **Run migration script**
   ```bash
   python scripts/run_migrations.py
   ```

2. **Verify schema manually**
   ```bash
   psql -U melting_user -d melting_test
   \d companies
   \d jobs
   \dt  # List all tables
   ```

3. **Run all tests**
   ```bash
   ./tests/run_tests.sh --type module
   ```

4. **Add seed data** (create `scripts/seed_data.py`)
   ```python
   # Add 5-10 sample companies and jobs for manual testing
   ```

## Summary

This plan delivers a complete, production-ready infrastructure for Jobs and Companies domains:

- ✅ **Database schema** with S3 preparation (dual storage strategy)
- ✅ **Unique constraints** to prevent duplicates
- ✅ **Job lifecycle tracking** (active/inactive status)
- ✅ **Complete domain layers** (DAO → Manager → API)
- ✅ **Following existing patterns** (matches auth implementation)
- ✅ **Comprehensive tests** (module tests for all components)
- ✅ **Scraper-ready** (bulk upsert, deactivation helpers)

**Next Phase:** Build scraper module that uses these APIs to populate the database.

**Total Estimated Time:** 1-2 days of focused development
