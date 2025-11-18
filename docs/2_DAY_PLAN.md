# 2-Day Implementation Plan: Melting.io MVP

**Goal**: Build the foundational architecture with domain-driven organization

---

## Project Structure (Domain-Driven, NOT Layer-Driven)

```bash
melting-io/
├── src/melting/
│   ├── api/
│   │   ├── routes/              # API routes organized by domain
│   │   │   ├── auth.py          # Authentication
│   │   │   ├── jobs.py          # Job routes
│   │   │   ├── contacts.py      # Contact routes
│   │   │   ├── companies.py     # Company routes
│   │   │   ├── messages.py      # Message routes
│   │   │   └── tracking.py      # Tracking/pipeline routes
│   │   ├── servers/
│   │   │   └── main.py          # FastAPI server
│   │   └── tools/               # Agent tools (organized by domain)
│   │       ├── job_tools.py
│   │       ├── contact_tools.py
│   │       └── message_tools.py
│   │
│   ├── core/
│   │   ├── jobs/                # 🎯 Jobs domain
│   │   │   ├── __init__.py
│   │   │   ├── job_manager.py
│   │   │   ├── jobs_dao.py
│   │   │   └── models.py
│   │   │
│   │   ├── contacts/            # 👥 Contacts domain
│   │   │   ├── __init__.py
│   │   │   ├── contact_manager.py
│   │   │   ├── contacts_dao.py
│   │   │   └── models.py
│   │   │
│   │   ├── companies/           # 🏢 Companies domain
│   │   │   ├── __init__.py
│   │   │   ├── company_manager.py
│   │   │   ├── companies_dao.py
│   │   │   ├── scraper_manager.py
│   │   │   └── models.py
│   │   │
│   │   ├── messages/            # ✉️ Messages domain
│   │   │   ├── __init__.py
│   │   │   ├── message_manager.py
│   │   │   ├── emails_dao.py
│   │   │   └── models.py
│   │   │
│   │   ├── tracking/            # 📊 Tracking/pipeline domain
│   │   │   ├── __init__.py
│   │   │   ├── application_manager.py
│   │   │   ├── applications_dao.py
│   │   │   └── models.py
│   │   │
│   │   ├── users/               # 👤 Users domain
│   │   │   ├── __init__.py
│   │   │   ├── user_manager.py
│   │   │   ├── users_dao.py
│   │   │   └── models.py
│   │   │
│   │   ├── rate_limiting/       # ⏱️ Rate limiting (cross-domain)
│   │   │   ├── __init__.py
│   │   │   ├── rate_limit_manager.py
│   │   │   ├── rate_limits_dao.py
│   │   │   └── api_usage_dao.py
│   │   │
│   │   ├── auth/                # 🔐 Authentication (cross-domain)
│   │   │   ├── __init__.py
│   │   │   ├── auth_middleware.py
│   │   │   └── user_context.py
│   │   │
│   │   ├── common/              # 🛠️ Shared utilities
│   │   │   ├── __init__.py
│   │   │   ├── logging.py
│   │   │   └── database.py
│   │   │
│   │   ├── exceptions.py        # Central exceptions
│   │   ├── response_handler.py  # @handle_exceptions
│   │   └── config.py            # App configuration
│   │
│   ├── agents/                  # 🤖 LangGraph agents
│   │   ├── __init__.py
│   │   ├── job_finder_agent.py
│   │   ├── lead_generator_agent.py
│   │   ├── company_research_agent.py
│   │   └── message_drafter_agent.py
│   │
│   ├── integrations/            # 🔌 External services
│   │   ├── __init__.py
│   │   ├── apollo_client.py
│   │   ├── openai_client.py
│   │   └── s3_client.py
│   │
│   ├── scrapers/                # 🕷️ Job scrapers
│   │   ├── __init__.py
│   │   ├── base_scraper.py
│   │   └── greenhouse_scraper.py
│   │
│   ├── jobs_scheduler/          # ⏰ Background jobs
│   │   ├── __init__.py
│   │   └── scraper_scheduler.py
│   │
│   └── utils/                   # 🔧 Utilities
│       ├── __init__.py
│       └── pdf_extractor.py
│
├── frontend/                    # React frontend (separate)
├── migrations/                  # Database migrations
│   ├── migration_runner.py
│   ├── v0.0.0_to_v0.1.0_initial_schema.sql
│   └── schema_current.sql
├── tests/
│   ├── module/                  # Unit tests
│   └── e2e_tests/               # E2E tests
├── scripts/                     # Setup scripts
│   ├── setup_database.py
│   └── seed_data.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Day 1: Foundation & Core Domains

### Hour 1: Project Setup

```bash
# Create repo
mkdir melting-io
cd melting-io
git init

# Create structure (domain-driven)
mkdir -p src/melting/{api/{routes,servers,tools},core/{jobs,contacts,companies,messages,tracking,users,rate_limiting,auth,common},agents,integrations,scrapers,jobs_scheduler,utils}
mkdir -p frontend/src migrations tests/{module,e2e_tests} scripts logs data

# Python setup
python -m venv venv
source venv/bin/activate

# Create requirements.txt
cat > requirements.txt <<EOF
fastapi==0.104.1
uvicorn==0.24.0
asyncpg==0.29.0
pydantic==2.5.0
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
python-multipart==0.0.6
httpx==0.25.1
openai==1.3.0
boto3==1.29.7
pypdf==3.17.0
apscheduler==3.10.4
langchain==0.1.0
langchain-openai==0.0.2
pytest==7.4.3
pytest-asyncio==0.21.1
python-dotenv==1.0.0
EOF

pip install -r requirements.txt

# Create .env.example
cat > .env.example <<EOF
DATABASE_URL=postgresql://melting:melting@localhost:5432/melting_db
JWT_SECRET_KEY=your-secret-key-here
APOLLO_API_KEY=your-apollo-key
OPENAI_API_KEY=your-openai-key
AWS_ACCESS_KEY_ID=your-aws-key
AWS_SECRET_ACCESS_KEY=your-aws-secret
AWS_REGION=us-east-1
S3_BUCKET_NAME=melting-resumes
EOF

# Create .gitignore
cat > .gitignore <<EOF
venv/
__pycache__/
*.pyc
.env
logs/*.log
data/
.pytest_cache/
*.db
EOF

# Initialize package __init__.py files
touch src/melting/__init__.py
touch src/melting/core/{jobs,contacts,companies,messages,tracking,users,rate_limiting,auth,common}/__init__.py
```

**Output**: ✅ Repository structure ready

---

### Hour 2-3: Copy Core Infrastructure from DataLinx

```bash
# Copy exceptions (modify imports)
cp ../datalinx-demo/src/datalinx_demo/core/exceptions.py src/melting/core/exceptions.py

# Copy response handler
cp ../datalinx-demo/src/datalinx_demo/core/response_handler.py src/melting/core/response_handler.py

# Copy auth (remove workspace-related code)
cp -r ../datalinx-demo/src/datalinx_demo/core/auth/* src/melting/core/auth/

# Copy logging
mkdir -p src/melting/core/common
cp ../datalinx-demo/src/datalinx_demo/core/common/logging.py src/melting/core/common/logging.py

# Copy database utilities
cp ../datalinx-demo/src/datalinx_demo/core/common/database.py src/melting/core/common/database.py
```

**Then update all imports**:
```python
# Change:
from datalinx_demo.core.exceptions import ...
# To:
from melting.core.exceptions import ...
```

**Remove workspace-related code** (Melting is single-tenant)

**Output**: ✅ Core infrastructure copied and adapted

---

### Hour 4: Database Setup & Migrations

**Start PostgreSQL**:
```bash
docker run -d \
  --name melting-postgres \
  -e POSTGRES_USER=melting \
  -e POSTGRES_PASSWORD=melting \
  -e POSTGRES_DB=melting_db \
  -p 5432:5432 \
  postgres:15
```

**Create initial migration** (copy migration runner pattern from DataLinx):
```bash
# Copy migration runner
cp ../datalinx-demo/migrations/migration_runner.py migrations/migration_runner.py
# Update imports: datalinx_demo → melting
```

**Create schema**:
```sql
-- migrations/v0.0.0_to_v0.1.0_initial_schema.sql
-- (Full schema from ARCHITECTURE_PLAN.md)
-- Tables: schema_version, users, companies, jobs, contacts,
--         applications, emails, rate_limits, api_usage, user_session_state
```

**Run migration**:
```bash
python migrations/migration_runner.py
```

**Output**: ✅ Database created with all tables

---

### Hour 5-6: Build Jobs Domain

```python
# src/melting/core/jobs/models.py
from pydantic import BaseModel
from typing import Optional
from datetime import date

class Job(BaseModel):
    """Job listing model"""
    id: Optional[str] = None
    company_id: Optional[str] = None
    title: str
    location: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    description: Optional[str] = None
    remote: bool = False
    posted_date: Optional[date] = None
    source_url: Optional[str] = None
```

```python
# src/melting/core/jobs/jobs_dao.py
from melting.core.common.database import get_db_pool
from typing import List, Dict, Any, Optional
import asyncpg

class JobsDAO:
    """Jobs data access object"""

    def __init__(self):
        self._pool: Optional[asyncpg.Pool] = None

    async def get_pool(self) -> asyncpg.Pool:
        if not self._pool:
            self._pool = await get_db_pool()
        return self._pool

    async def search(
        self,
        title: Optional[str] = None,
        location: Optional[str] = None,
        salary_min: Optional[int] = None,
        remote: Optional[bool] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Search jobs with filters"""
        pool = await self.get_pool()

        query = "SELECT * FROM jobs WHERE status = 'active'"
        params = []

        if title:
            params.append(f"%{title}%")
            query += f" AND title ILIKE ${len(params)}"

        if location:
            params.append(f"%{location}%")
            query += f" AND location ILIKE ${len(params)}"

        if salary_min:
            params.append(salary_min)
            query += f" AND salary_max >= ${len(params)}"

        if remote is not None:
            params.append(remote)
            query += f" AND remote = ${len(params)}"

        query += f" ORDER BY posted_date DESC LIMIT {limit}"

        async with pool.acquire() as conn:
            rows = await conn.fetch(query, *params)
            return [dict(row) for row in rows]

    async def get_by_id(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job by ID"""
        pool = await self.get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM jobs WHERE id = $1", job_id
            )
            return dict(row) if row else None

jobs_dao = JobsDAO()
```

```python
# src/melting/core/jobs/job_manager.py
from melting.core.jobs.jobs_dao import jobs_dao
from melting.core.exceptions import ValidationException
from typing import Optional, List, Dict, Any

class JobManager:
    """Manages job search and matching"""

    async def search_jobs(
        self,
        title: Optional[str] = None,
        location: Optional[str] = None,
        salary_min: Optional[int] = None,
        remote: Optional[bool] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Search jobs with filters"""

        if salary_min and salary_min < 0:
            raise ValidationException("Minimum salary must be positive")

        if limit > 100:
            limit = 100

        jobs = await jobs_dao.search(
            title=title,
            location=location,
            salary_min=salary_min,
            remote=remote,
            limit=limit
        )

        return jobs

    async def get_job(self, job_id: str) -> Dict[str, Any]:
        """Get job by ID"""
        job = await jobs_dao.get_by_id(job_id)

        if not job:
            raise ValidationException(f"Job not found: {job_id}")

        return job

job_manager = JobManager()
```

```python
# src/melting/core/jobs/__init__.py
"""Jobs domain - job search and matching"""

from .job_manager import JobManager, job_manager
from .jobs_dao import JobsDAO, jobs_dao
from .models import Job

__all__ = [
    "JobManager",
    "job_manager",
    "JobsDAO",
    "jobs_dao",
    "Job",
]
```

**Output**: ✅ Jobs domain complete (manager + DAO + models)

---

### Hour 7-8: Build Contacts & Rate Limiting Domains

```python
# src/melting/core/contacts/contacts_dao.py
from melting.core.common.database import get_db_pool
from typing import List, Dict, Any
import asyncpg

class ContactsDAO:
    """Contacts data access object"""

    async def find_by_company_and_positions(
        self,
        company_id: str,
        positions: List[str]
    ) -> List[Dict[str, Any]]:
        """Find contacts by company and job titles"""
        pool = await get_db_pool()

        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM contacts "
                "WHERE company_id = $1 AND title = ANY($2)",
                company_id, positions
            )
            return [dict(row) for row in rows]

    async def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create contact"""
        pool = await get_db_pool()

        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """INSERT INTO contacts
                   (company_id, name, email, title, linkedin_url, apollo_id, source)
                   VALUES ($1, $2, $3, $4, $5, $6, $7)
                   ON CONFLICT (company_id, email) DO UPDATE
                   SET name = EXCLUDED.name, title = EXCLUDED.title
                   RETURNING *""",
                data["company_id"], data["name"], data["email"],
                data.get("title"), data.get("linkedin_url"),
                data.get("apollo_id"), data.get("source", "apollo")
            )
            return dict(row)

contacts_dao = ContactsDAO()
```

```python
# src/melting/core/rate_limiting/rate_limits_dao.py
from melting.core.common.database import get_db_pool
from datetime import date
from typing import Dict, Any

class RateLimitsDAO:
    """Rate limits data access object"""

    async def get_or_create(self, user_id: str, api_name: str) -> Dict[str, Any]:
        """Get rate limit record or create default"""
        pool = await get_db_pool()

        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM rate_limits WHERE user_id = $1 AND api_name = $2",
                user_id, api_name
            )

            if row:
                return dict(row)

            # Create default
            defaults = {"apollo": 10, "openai": 100}
            row = await conn.fetchrow(
                """INSERT INTO rate_limits
                   (user_id, api_name, daily_limit, daily_count, reset_date)
                   VALUES ($1, $2, $3, 0, CURRENT_DATE)
                   RETURNING *""",
                user_id, api_name, defaults.get(api_name, 10)
            )
            return dict(row)

    async def increment(self, user_id: str, api_name: str):
        """Increment usage count"""
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """UPDATE rate_limits
                   SET daily_count = daily_count + 1, updated_at = NOW()
                   WHERE user_id = $1 AND api_name = $2""",
                user_id, api_name
            )

    async def reset_if_new_day(self, user_id: str, api_name: str):
        """Reset count if new day"""
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            await conn.execute(
                """UPDATE rate_limits
                   SET daily_count = 0, reset_date = CURRENT_DATE
                   WHERE user_id = $1 AND api_name = $2 AND reset_date < CURRENT_DATE""",
                user_id, api_name
            )

rate_limits_dao = RateLimitsDAO()
```

```python
# src/melting/core/rate_limiting/rate_limit_manager.py
from melting.core.rate_limiting.rate_limits_dao import rate_limits_dao
from typing import Dict

class RateLimitManager:
    """Manages API rate limits"""

    async def check_limit(self, user_id: str, api_name: str) -> bool:
        """Check if user is under rate limit"""

        # Reset if new day
        await rate_limits_dao.reset_if_new_day(user_id, api_name)

        # Get current limit
        limit = await rate_limits_dao.get_or_create(user_id, api_name)

        # Check if under limit
        if limit["daily_count"] >= limit["daily_limit"]:
            return False

        # Increment count
        await rate_limits_dao.increment(user_id, api_name)
        return True

    async def get_remaining(self, user_id: str, api_name: str) -> Dict[str, int]:
        """Get remaining API calls"""
        limit = await rate_limits_dao.get_or_create(user_id, api_name)
        return {
            "limit": limit["daily_limit"],
            "used": limit["daily_count"],
            "remaining": limit["daily_limit"] - limit["daily_count"]
        }

rate_limit_manager = RateLimitManager()
```

**Add __init__.py files for both domains**

**Output**: ✅ Contacts domain + Rate Limiting domain complete

---

## Day 2: Integrations, Agents & API

### Hour 1-2: Apollo Integration + Contact Manager

```python
# src/melting/integrations/apollo_client.py
import httpx
import os
from typing import List, Dict

class ApolloClient:
    """Apollo.io API client"""

    def __init__(self):
        self.api_key = os.getenv("APOLLO_API_KEY")
        self.base_url = "https://api.apollo.io/v1"

    async def search_contacts(
        self,
        company_name: str,
        titles: List[str]
    ) -> List[Dict]:
        """Search for contacts at company"""

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/mixed_people/search",
                headers={"X-Api-Key": self.api_key},
                json={
                    "q_organization_name": company_name,
                    "person_titles": titles,
                    "per_page": 10
                }
            )

            data = response.json()
            return data.get("people", [])

apollo_client = ApolloClient()
```

```python
# src/melting/core/contacts/contact_manager.py
from melting.core.contacts.contacts_dao import contacts_dao
from melting.core.rate_limiting.rate_limit_manager import rate_limit_manager
from melting.integrations.apollo_client import apollo_client
from melting.core.exceptions import ValidationException, SystemOperationException
from typing import List, Dict, Any

class ContactManager:
    """Manages contact search with Apollo caching"""

    async def search_contacts(
        self,
        user_id: str,
        company_id: str,
        company_name: str,
        positions: List[str]
    ) -> Dict[str, Any]:
        """
        Search for contacts (checks DB first, then Apollo)
        """

        # Step 1: Check database cache
        cached = await contacts_dao.find_by_company_and_positions(
            company_id, positions
        )

        if cached:
            return {
                "contacts": cached,
                "source": "cache",
                "api_call_made": False
            }

        # Step 2: Check rate limit
        can_call = await rate_limit_manager.check_limit(user_id, 'apollo')

        if not can_call:
            raise ValidationException(
                "Daily Apollo API limit reached. Try again tomorrow."
            )

        # Step 3: Call Apollo API
        try:
            results = await apollo_client.search_contacts(
                company_name, positions
            )
        except Exception as e:
            raise SystemOperationException(
                "Failed to search contacts", e
            )

        # Step 4: Cache results
        for person in results:
            await contacts_dao.create({
                "company_id": company_id,
                "name": person.get("name"),
                "email": person.get("email"),
                "title": person.get("title"),
                "linkedin_url": person.get("linkedin_url"),
                "apollo_id": person.get("id"),
                "source": "apollo"
            })

        return {
            "contacts": results,
            "source": "apollo_api",
            "api_call_made": True,
            "credits_used": len(results)
        }

contact_manager = ContactManager()
```

**Output**: ✅ Apollo integration + Contact manager with caching

---

### Hour 3-4: FastAPI Server + API Routes

```python
# src/melting/api/servers/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from melting.core.common.logging import LoggingMiddleware

app = FastAPI(
    title="Melting.io API",
    description="Job search automation platform",
    version="0.1.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Logging
app.add_middleware(LoggingMiddleware)

# Health check
@app.get("/health")
async def health():
    return {"status": "healthy", "version": "0.1.0"}

# Import routes
from melting.api.routes import jobs, contacts
app.include_router(jobs.router)
app.include_router(contacts.router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

```python
# src/melting/api/routes/jobs.py
from fastapi import APIRouter, Depends
from melting.core.response_handler import handle_exceptions
from melting.core.jobs import job_manager
from melting.core.auth.user_context import get_current_user_id
from typing import Optional

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

@router.get("/search")
@handle_exceptions()
async def search_jobs(
    title: Optional[str] = None,
    location: Optional[str] = None,
    salary_min: Optional[int] = None,
    remote: Optional[bool] = None,
    limit: int = 50
):
    """Search for jobs"""
    jobs = await job_manager.search_jobs(
        title=title,
        location=location,
        salary_min=salary_min,
        remote=remote,
        limit=limit
    )

    return {
        "status": "success",
        "data": {"jobs": jobs, "total": len(jobs)}
    }
```

```python
# src/melting/api/routes/contacts.py
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from melting.core.response_handler import handle_exceptions
from melting.core.contacts import contact_manager
from melting.core.auth.user_context import get_current_user_id
from typing import List

router = APIRouter(prefix="/api/contacts", tags=["contacts"])

class ContactSearchRequest(BaseModel):
    company_id: str
    company_name: str
    positions: List[str]

@router.post("/search")
@handle_exceptions()
async def search_contacts(
    request: ContactSearchRequest,
    user_id: str = Depends(get_current_user_id)
):
    """Search for contacts"""
    result = await contact_manager.search_contacts(
        user_id=user_id,
        company_id=request.company_id,
        company_name=request.company_name,
        positions=request.positions
    )

    return {"status": "success", "data": result}
```

**Output**: ✅ API server + routes for jobs and contacts

---

### Hour 5-6: Build Job Finder Agent (Basic Version)

```python
# src/melting/agents/job_finder_agent.py
from melting.core.jobs import job_manager
from typing import Optional, Dict, Any

class JobFinderAgent:
    """Agent for finding jobs (Jobs Tab)"""

    async def process_message(self, message: str) -> Dict[str, Any]:
        """Process user message and return response"""

        # Simple keyword extraction for MVP
        params = self._parse_search_params(message)

        # Search jobs
        jobs = await job_manager.search_jobs(**params)

        return {
            "message": self._format_results(jobs),
            "jobs": jobs,
            "search_params": params
        }

    def _parse_search_params(self, message: str) -> Dict[str, Any]:
        """Extract search parameters from user message"""
        params = {}
        message_lower = message.lower()

        # Extract job title
        if "backend" in message_lower:
            params["title"] = "Backend Engineer"
        elif "frontend" in message_lower:
            params["title"] = "Frontend Engineer"
        elif "full stack" in message_lower or "fullstack" in message_lower:
            params["title"] = "Full Stack Engineer"

        # Extract location
        if "san francisco" in message_lower or " sf " in message_lower:
            params["location"] = "San Francisco"
        elif "new york" in message_lower or " ny " in message_lower:
            params["location"] = "New York"
        elif "remote" in message_lower:
            params["remote"] = True

        # Extract salary
        import re
        salary_match = re.search(r'(\d{3})k', message_lower)
        if salary_match:
            params["salary_min"] = int(salary_match.group(1)) * 1000

        return params

    def _format_results(self, jobs: list) -> str:
        """Format job results for display"""
        if not jobs:
            return "No jobs found matching your criteria."

        result = f"Found {len(jobs)} jobs:\n\n"
        for i, job in enumerate(jobs[:10], 1):
            result += f"{i}. {job['title']}\n"
            result += f"   Company: {job.get('company_name', 'Unknown')}\n"
            result += f"   Location: {job.get('location', 'N/A')}\n"
            if job.get('salary_min'):
                result += f"   Salary: ${job['salary_min']:,} - ${job['salary_max']:,}\n"
            result += "\n"

        return result

job_finder_agent = JobFinderAgent()
```

**Output**: ✅ Basic Job Finder Agent working

---

### Hour 7-8: Seed Data + Tests + Documentation

```python
# scripts/seed_data.py
import asyncio
import asyncpg
from datetime import date

async def seed_database():
    """Seed database with sample data"""
    conn = await asyncpg.connect(
        "postgresql://melting:melting@localhost:5432/melting_db"
    )

    try:
        # Create companies
        companies = [
            ("Stripe", "https://stripe.com", "Fintech", "1000-5000"),
            ("Airbnb", "https://airbnb.com", "Travel", "1000-5000"),
            ("Databricks", "https://databricks.com", "Data", "500-1000"),
        ]

        company_ids = {}
        for name, website, industry, size in companies:
            company_id = await conn.fetchval(
                """INSERT INTO companies (name, website, industry, size)
                   VALUES ($1, $2, $3, $4)
                   ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
                   RETURNING id""",
                name, website, industry, size
            )
            company_ids[name] = company_id

        # Create jobs
        jobs = [
            (company_ids["Stripe"], "Senior Backend Engineer", "San Francisco", 200000, 280000, True),
            (company_ids["Airbnb"], "Backend Engineer", "San Francisco", 180000, 220000, False),
            (company_ids["Databricks"], "Senior ML Engineer", "Remote", 220000, 280000, True),
        ]

        for company_id, title, location, sal_min, sal_max, remote in jobs:
            await conn.execute(
                """INSERT INTO jobs
                   (company_id, title, location, salary_min, salary_max, remote, posted_date)
                   VALUES ($1, $2, $3, $4, $5, $6, $7)""",
                company_id, title, location, sal_min, sal_max, remote, date.today()
            )

        print("✓ Seeded sample data successfully")

    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(seed_database())
```

```bash
# Run seed
python scripts/seed_data.py
```

**Output**: ✅ Sample data in database

---

## End of Day 2 Deliverables

✅ **Domain-driven structure** (jobs, contacts, companies, etc.)
✅ **PostgreSQL database** with migrations
✅ **Core infrastructure** from DataLinx (exceptions, auth, logging)
✅ **Jobs domain** (manager + DAO + models)
✅ **Contacts domain** (manager + DAO + Apollo caching)
✅ **Rate limiting** (manager + DAO)
✅ **Apollo integration** with caching
✅ **FastAPI server** with job/contact routes
✅ **Basic Job Finder Agent**
✅ **Sample data** seeded

## What We Can Do Now

- ✅ Search jobs via API
- ✅ Find contacts (cached from Apollo)
- ✅ Rate limiting prevents API abuse
- ✅ Basic agent parses user input and searches jobs

## Next Steps (Day 3+)

- Build remaining domains (companies, messages, tracking)
- Build remaining agents (Lead Generator, Message Drafter)
- Add authentication (register/login)
- Build frontend with tab-based UI
- Add background job scraper

**Foundation is ready to scale! 🚀**
