# Scraper System Implementation Plan

## Overview

Build a robust job scraping system that:
1. Scrapes jobs from ATS platforms (Greenhouse, Lever, Ashby) using BeautifulSoup
2. Falls back to generic website scraping using Playwright + LLM parsing
3. Runs as background jobs using Celery
4. Refreshes job listings every 3 days
5. Notifies users when scraping completes

---

## Architecture Decisions

### 1. Scraping Approach

| Platform | Method | Why |
|----------|--------|-----|
| **Greenhouse** | BeautifulSoup + CSS selectors | Structured HTML, predictable format |
| **Lever** | BeautifulSoup + CSS selectors | Structured HTML, predictable format |
| **Ashby** | BeautifulSoup + CSS selectors | Structured HTML, predictable format |
| **Generic Website** | Playwright + LLM parsing | Flexible, handles any format |

### 2. Background Job Processing

**Choice: Celery with Redis broker**

**Why Celery:**
- ✅ Async task queue with retry logic
- ✅ Priority queues (urgent vs batch)
- ✅ Scheduled tasks (3am daily refresh)
- ✅ Easy monitoring with Flower
- ✅ Can move to separate worker server later

**Queue Priorities:**
1. **URGENT (priority=1)**: User actively waiting, no cached data (run immediately)
2. **REFRESH (priority=2)**: Stale data (>3 days), has cached data (run within 1 hour)
3. **BATCH (priority=3)**: Scheduled refresh (run at 3am EST)

### 3. LLM Parsing Strategy

**Model: GPT-4o-mini** (fast, cheap, good enough)

**Why GPT-4o-mini:**
- ✅ **Very cheap**: $0.15/1M input, $0.60/1M output
- ✅ **Fast**: ~1-2 seconds per company
- ✅ **Good at structured extraction**: Can parse messy HTML into clean JSON
- ✅ **Cost per company**: ~$0.0006 (less than a penny!)

**Cost at scale (1000 companies/day, 30% generic):**
- 300 generic scrapes/day × $0.0006 = $0.18/day
- **Monthly cost: ~$5.40** (very affordable!)

### 4. Domain Finding Strategy

**Approach: Multi-level fallback**

```python
1. Check database cache (companies.domain)
2. Try common patterns (companyname.com, company-name.com)
3. Use Clearbit API (free tier: 50/month)
4. Google search as last resort (avoid when possible)
```

---

## Database Schema

### New Tables

```sql
-- Scraping queue table
CREATE TABLE scraping_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Queue metadata
    priority INTEGER NOT NULL,  -- 1=urgent, 2=refresh, 3=batch
    status VARCHAR(50) DEFAULT 'pending',  -- pending, in_progress, completed, failed

    -- Scraping config
    scraper_type VARCHAR(50),  -- greenhouse, lever, ashby, generic
    url_to_scrape TEXT,

    -- Results
    jobs_found INTEGER,
    error_message TEXT,

    -- Retry logic
    attempts INTEGER DEFAULT 0,
    max_attempts INTEGER DEFAULT 3,
    next_retry_at TIMESTAMP,

    -- Timing
    queued_at TIMESTAMP DEFAULT NOW(),
    started_at TIMESTAMP,
    completed_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Notifications table
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    -- Notification content
    type VARCHAR(50) NOT NULL,  -- scraping_complete, job_alert, etc.
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,

    -- Related entities
    company_id UUID REFERENCES companies(id),
    job_id UUID REFERENCES jobs(id),

    -- Status
    is_read BOOLEAN DEFAULT FALSE,
    read_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_scraping_queue_status ON scraping_queue(status);
CREATE INDEX idx_scraping_queue_priority ON scraping_queue(priority);
CREATE INDEX idx_notifications_user_unread ON notifications(user_id, is_read);
```

### Updates to Existing Tables

```sql
-- Add domain field to companies
ALTER TABLE companies ADD COLUMN domain VARCHAR(255);
ALTER TABLE companies ADD COLUMN scraper_last_error TEXT;
CREATE INDEX idx_companies_domain ON companies(domain);
CREATE INDEX idx_companies_last_scraped ON companies(last_scraped_at);
```

---

## Implementation Steps

### Phase 1: Foundation (Days 1-2)

**1.1: Database Migration**
- Create migration file: `v0.2.0_to_v0.3.0_add_scraping_infrastructure.sql`
- Add `scraping_queue`, `notifications` tables
- Update `companies` table with `domain` field
- Update `create_database.sql` with same changes

**1.2: Base Models**
```python
# core/scraping/models.py
from pydantic import BaseModel
from typing import Optional, Literal
from datetime import datetime

class ScrapingJob(BaseModel):
    id: str
    company_id: str
    priority: int  # 1, 2, 3
    status: Literal["pending", "in_progress", "completed", "failed"]
    scraper_type: Optional[str]
    url_to_scrape: Optional[str]
    jobs_found: Optional[int]
    error_message: Optional[str]
    attempts: int
    max_attempts: int
    queued_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

class Notification(BaseModel):
    id: str
    user_id: str
    type: str
    title: str
    message: str
    company_id: Optional[str]
    job_id: Optional[str]
    is_read: bool
    created_at: datetime
```

**1.3: DAOs**
```python
# core/scraping/scraping_queue_dao.py
class ScrapingQueueDAO:
    async def enqueue(self, company_id: str, priority: int) -> ScrapingJob
    async def dequeue(self) -> Optional[ScrapingJob]  # Get highest priority pending job
    async def mark_in_progress(self, job_id: str) -> None
    async def mark_completed(self, job_id: str, jobs_found: int) -> None
    async def mark_failed(self, job_id: str, error: str) -> None
    async def get_pending_count(self) -> int

# core/notifications/notifications_dao.py
class NotificationsDAO:
    async def create(self, user_id: str, type: str, title: str, message: str, **kwargs) -> Notification
    async def get_unread(self, user_id: str) -> List[Notification]
    async def mark_read(self, notification_id: str) -> None
```

---

### Phase 2: Domain Finder (Day 3)

**2.1: Domain Finding Utility**
```python
# core/scraping/domain_finder.py
from typing import Optional
import httpx
import re

class DomainFinder:
    """Find company domain from company name"""

    async def find_domain(self, company_name: str) -> Optional[str]:
        """
        Multi-level fallback strategy:
        1. Check database cache
        2. Try common patterns
        3. Clearbit API (50 free/month)
        4. Google search (last resort)
        """

        # Step 1: Check cache
        from melting.core.companies import companies_dao
        cached = await companies_dao.get_domain(company_name)
        if cached:
            return cached

        # Step 2: Try common patterns
        domain = await self._try_common_patterns(company_name)
        if domain:
            await companies_dao.cache_domain(company_name, domain)
            return domain

        # Step 3: Clearbit API
        domain = await self._try_clearbit(company_name)
        if domain:
            await companies_dao.cache_domain(company_name, domain)
            return domain

        # Step 4: Google search (fallback)
        domain = await self._google_search(company_name)
        if domain:
            await companies_dao.cache_domain(company_name, domain)
            return domain

        return None

    async def _try_common_patterns(self, company_name: str) -> Optional[str]:
        """Try common domain patterns"""
        clean_name = re.sub(r'[^a-z0-9]', '', company_name.lower())

        candidates = [
            f"{clean_name}.com",
            f"{clean_name}.io",
            f"{company_name.lower().replace(' ', '')}.com",
            f"{company_name.lower().replace(' ', '-')}.com",
        ]

        async with httpx.AsyncClient() as client:
            for domain in candidates:
                if await self._is_valid_domain(client, domain):
                    return domain

        return None

    async def _is_valid_domain(self, client: httpx.AsyncClient, domain: str) -> bool:
        """Check if domain exists"""
        try:
            response = await client.head(f"https://{domain}", timeout=5)
            return response.status_code < 400
        except:
            return False

    async def _try_clearbit(self, company_name: str) -> Optional[str]:
        """Use Clearbit Company API (free tier: 50/month)"""
        # TODO: Implement Clearbit integration
        pass

    async def _google_search(self, company_name: str) -> Optional[str]:
        """Use Google search as last resort"""
        # TODO: Implement Google search fallback
        pass
```

---

### Phase 3: ATS Scrapers (Days 4-6)

**3.1: Base Scraper Class**
```python
# core/scraping/scrapers/base_scraper.py
from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from pydantic import BaseModel

class ScrapedJob(BaseModel):
    """Standardized job format from scrapers"""
    title: str
    location: Optional[str]
    application_url: str
    description: Optional[str]
    requirements: Optional[str]
    department: Optional[str]
    employment_type: Optional[str]
    posted_date: Optional[str]

class BaseScraper(ABC):
    """Abstract base class for all job scrapers"""

    @abstractmethod
    async def can_scrape(self, company_domain: str) -> bool:
        """Check if this scraper can handle this company"""
        pass

    @abstractmethod
    async def scrape(self, company_domain: str) -> List[ScrapedJob]:
        """Scrape jobs from company"""
        pass

    async def is_valid_jobs_page(self, html: str, url: str) -> bool:
        """Validate if page contains actual jobs (shared utility)"""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, 'html.parser')
        text = soup.get_text().lower()

        # Signal 1: Negative keywords
        negative_keywords = [
            'page not found', '404', 'no jobs', 'no openings',
            'currently no positions', 'inactive', 'not hiring',
            'no open positions', 'check back later'
        ]
        if any(keyword in text for keyword in negative_keywords):
            return False

        # Signal 2: Word count (too short = likely error page)
        word_count = len(text.split())
        if word_count < 100:
            return False

        # Signal 3: Job-related keywords (positive signals)
        job_keywords = [
            'apply', 'position', 'role', 'department',
            'location', 'responsibilities', 'requirements', 'qualifications'
        ]
        keyword_matches = sum(1 for kw in job_keywords if kw in text)
        if keyword_matches < 3:
            return False

        # Signal 4: Job-like links/buttons
        job_links = soup.find_all('a', href=re.compile(r'(job|position|opening|role|apply)', re.I))
        if len(job_links) < 3:
            return False

        return True
```

**3.2: Greenhouse Scraper**
```python
# core/scraping/scrapers/greenhouse_scraper.py
import httpx
from bs4 import BeautifulSoup
from typing import List
from .base_scraper import BaseScraper, ScrapedJob

class GreenhouseScraper(BaseScraper):
    """Scraper for Greenhouse ATS"""

    BASE_URL = "https://boards.greenhouse.io"

    async def can_scrape(self, company_domain: str) -> bool:
        """Check if company has Greenhouse jobs board"""
        async with httpx.AsyncClient() as client:
            # Try common Greenhouse subdomain patterns
            url = f"{self.BASE_URL}/{company_domain}"
            try:
                response = await client.get(url, timeout=10)
                if response.status_code == 200:
                    return await self.is_valid_jobs_page(response.text, url)
            except:
                pass

        return False

    async def scrape(self, company_domain: str) -> List[ScrapedJob]:
        """Scrape jobs from Greenhouse"""
        jobs = []
        page = 1

        async with httpx.AsyncClient() as client:
            while True:
                url = f"{self.BASE_URL}/{company_domain}?page={page}"
                response = await client.get(url, timeout=10)

                if response.status_code != 200:
                    break

                soup = BeautifulSoup(response.text, 'html.parser')

                # Greenhouse uses consistent class names
                job_cards = soup.find_all('div', class_='opening')

                if not job_cards:
                    break

                for card in job_cards:
                    # Extract job details
                    title_elem = card.find('a', class_='opening-title')
                    location_elem = card.find('span', class_='location')
                    department_elem = card.find('span', class_='department')

                    if title_elem:
                        jobs.append(ScrapedJob(
                            title=title_elem.text.strip(),
                            location=location_elem.text.strip() if location_elem else None,
                            department=department_elem.text.strip() if department_elem else None,
                            application_url=self.BASE_URL + title_elem['href'],
                            description=None,  # Will fetch later if needed
                            requirements=None,
                            employment_type=None,
                            posted_date=None
                        ))

                page += 1
                await asyncio.sleep(1)  # Rate limiting

        return jobs
```

**3.3: Lever Scraper**
```python
# core/scraping/scrapers/lever_scraper.py
class LeverScraper(BaseScraper):
    """Scraper for Lever ATS"""

    BASE_URL = "https://jobs.lever.co"

    async def scrape(self, company_domain: str) -> List[ScrapedJob]:
        """Scrape jobs from Lever"""
        # Similar structure to Greenhouse
        # Lever uses different class names but same concept
        pass
```

**3.4: Ashby Scraper**
```python
# core/scraping/scrapers/ashby_scraper.py
class AshbyScraper(BaseScraper):
    """Scraper for Ashby ATS"""

    BASE_URL = "https://jobs.ashbyhq.com"

    async def scrape(self, company_domain: str) -> List[ScrapedJob]:
        """Scrape jobs from Ashby"""
        # Similar structure to Greenhouse
        pass
```

---

### Phase 4: Generic Website Scraper (Days 7-9)

**4.1: HTML Cleaner**
```python
# core/scraping/parsers/html_cleaner.py
from bs4 import BeautifulSoup
import re

class HTMLCleaner:
    """Clean HTML and convert to markdown for LLM parsing"""

    def clean_html(self, html: str) -> str:
        """
        Remove unnecessary elements and extract job-related content
        """
        soup = BeautifulSoup(html, 'html.parser')

        # Remove scripts, styles, nav, footer, ads
        for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'iframe']):
            element.decompose()

        # Remove common ad classes
        ad_classes = ['advertisement', 'ad-banner', 'cookie-notice', 'popup']
        for class_name in ad_classes:
            for element in soup.find_all(class_=re.compile(class_name, re.I)):
                element.decompose()

        return soup.get_text(separator='\n', strip=True)

    def convert_to_markdown(self, html: str) -> str:
        """Convert cleaned HTML to markdown"""
        # Use markdownify or html2text
        import html2text
        h = html2text.HTML2Text()
        h.ignore_links = False
        h.ignore_images = True
        return h.handle(html)
```

**4.2: LLM Parser**
```python
# core/scraping/parsers/llm_parser.py
from typing import List, Dict
import json
from openai import AsyncOpenAI

class LLMParser:
    """Use LLM to extract jobs from cleaned HTML/markdown"""

    def __init__(self):
        self.client = AsyncOpenAI()
        self.model = "gpt-4o-mini"  # Cheap and fast

    async def parse_jobs(self, markdown: str, company_name: str) -> List[Dict]:
        """
        Parse jobs from markdown using GPT-4o-mini

        Cost: ~$0.0006 per company (very cheap!)
        """

        system_prompt = """
        You are a job posting parser. Extract all job listings from the provided text.

        Return a JSON array of job objects with the following structure:
        [
            {
                "title": "Senior Backend Engineer",
                "location": "San Francisco, CA / Remote",
                "application_url": "https://example.com/jobs/123",
                "description": "Brief description...",
                "requirements": "Requirements if available...",
                "department": "Engineering",
                "employment_type": "Full-time",
                "posted_date": "2025-01-10"
            }
        ]

        Rules:
        - Extract ALL job listings you find
        - application_url must be a full URL, not relative
        - If a field is not available, set it to null
        - Only include actual job postings, not navigation links
        - Combine job title + link + description from the context
        """

        user_prompt = f"""
        Company: {company_name}

        Content:
        {markdown[:8000]}  # Limit to 8000 chars to stay under token limit

        Extract all job listings as a JSON array.
        """

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0,  # Deterministic output
            response_format={"type": "json_object"}  # Force JSON output
        )

        result = json.loads(response.choices[0].message.content)
        return result.get("jobs", [])
```

**4.3: Generic Scraper**
```python
# core/scraping/scrapers/generic_scraper.py
from playwright.async_api import async_playwright
from ..parsers.html_cleaner import HTMLCleaner
from ..parsers.llm_parser import LLMParser
from .base_scraper import BaseScraper, ScrapedJob

class GenericScraper(BaseScraper):
    """Generic scraper for any company website using Playwright + LLM"""

    def __init__(self):
        self.html_cleaner = HTMLCleaner()
        self.llm_parser = LLMParser()

    async def can_scrape(self, company_domain: str) -> bool:
        """Generic scraper can always attempt to scrape"""
        return True

    async def scrape(self, company_domain: str) -> List[ScrapedJob]:
        """
        Scrape jobs from generic website:
        1. Find careers page
        2. Scrape all pages (handle pagination)
        3. Clean HTML
        4. Parse with LLM
        5. Validate results
        """

        # Step 1: Find careers page
        careers_url = await self._find_careers_page(company_domain)
        if not careers_url:
            raise ValueError(f"Could not find careers page for {company_domain}")

        # Step 2: Scrape all pages
        all_html = await self._scrape_all_pages(careers_url)

        # Step 3: Clean HTML
        markdown = self.html_cleaner.convert_to_markdown(all_html)

        # Step 4: Parse with LLM
        jobs_data = await self.llm_parser.parse_jobs(markdown, company_domain)

        # Step 5: Convert to ScrapedJob objects
        jobs = [ScrapedJob(**job) for job in jobs_data]

        return jobs

    async def _find_careers_page(self, company_domain: str) -> str:
        """
        Find careers page using multiple strategies:
        1. Try common paths (/careers, /jobs, /work-with-us)
        2. Check sitemap.xml
        3. Search homepage for career links
        """
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()

            # Strategy 1: Try common paths
            common_paths = [
                '/careers', '/jobs', '/work-with-us', '/join-us',
                '/careers/', '/jobs/', '/about/careers', '/company/careers'
            ]

            for path in common_paths:
                url = f"https://{company_domain}{path}"
                try:
                    response = await page.goto(url, timeout=10000)
                    if response.status < 400:
                        html = await page.content()
                        if await self.is_valid_jobs_page(html, url):
                            await browser.close()
                            return url
                except:
                    continue

            # Strategy 2: Check sitemap.xml
            # TODO: Implement sitemap parsing

            # Strategy 3: Search homepage
            try:
                await page.goto(f"https://{company_domain}", timeout=10000)

                # Look for career links with regex
                career_link = await page.locator('a[href*="career"], a[href*="job"]').first.get_attribute('href')
                if career_link:
                    if not career_link.startswith('http'):
                        career_link = f"https://{company_domain}{career_link}"

                    await browser.close()
                    return career_link
            except:
                pass

            await browser.close()
            return None

    async def _scrape_all_pages(self, base_url: str) -> str:
        """
        Scrape all paginated pages and combine HTML
        """
        all_html = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )

            # Block images, fonts to speed up scraping
            await context.route("**/*.{png,jpg,jpeg,gif,svg,woff,woff2}", lambda route: route.abort())

            page = await context.new_page()

            # Scrape first page
            await page.goto(base_url, timeout=15000)
            await page.wait_for_load_state('networkidle')

            first_html = await page.content()
            all_html.append(first_html)

            # Try to find pagination (next button, page numbers)
            page_num = 2
            while page_num <= 5:  # Limit to 5 pages max
                try:
                    # Look for "Next" button or page numbers
                    next_button = page.locator('a:has-text("Next"), button:has-text("Next")').first

                    if await next_button.count() > 0:
                        await next_button.click()
                        await page.wait_for_load_state('networkidle')
                        html = await page.content()
                        all_html.append(html)
                        page_num += 1
                    else:
                        break
                except:
                    break

            await browser.close()

        return "\n\n".join(all_html)
```

---

### Phase 5: Scraping Manager (Days 10-11)

**5.1: Scraping Orchestrator**
```python
# core/scraping/scraping_manager.py
from typing import List, Optional
from .scrapers import GreenhouseScraper, LeverScraper, AshbyScraper, GenericScraper
from .domain_finder import DomainFinder
from ..companies import companies_dao
from ..jobs import jobs_dao

class ScrapingManager:
    """Orchestrates scraping across all scrapers"""

    def __init__(self):
        self.scrapers = [
            GreenhouseScraper(),
            LeverScraper(),
            AshbyScraper(),
            GenericScraper()  # Always last (fallback)
        ]
        self.domain_finder = DomainFinder()

    async def scrape_company(self, company_id: str) -> dict:
        """
        Main scraping orchestration:
        1. Get company domain
        2. Try ATS scrapers (Greenhouse, Lever, Ashby)
        3. Fall back to generic website scraper
        4. Parse and validate results
        5. Save to database
        """
        from melting.core.exceptions import SystemOperationException

        # Step 1: Get company
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ValueError(f"Company {company_id} not found")

        # Step 2: Get domain
        domain = company.get("domain") or await self.domain_finder.find_domain(company["name"])
        if not domain:
            raise SystemOperationException(f"Could not find domain for {company['name']}")

        # Update domain in DB
        await companies_dao.update(company_id, {"domain": domain})

        # Step 3: Try scrapers in order
        jobs = []
        scraper_used = None

        for scraper in self.scrapers:
            try:
                if await scraper.can_scrape(domain):
                    jobs = await scraper.scrape(domain)
                    scraper_used = scraper.__class__.__name__
                    if jobs:
                        break
            except Exception as e:
                # Log error but continue to next scraper
                print(f"Scraper {scraper.__class__.__name__} failed: {e}")
                continue

        if not jobs:
            raise SystemOperationException(f"No jobs found for {company['name']}")

        # Step 4: Save jobs to database
        saved_jobs = await self._save_jobs(company_id, jobs)

        # Step 5: Update company metadata
        await companies_dao.update(company_id, {
            "last_scraped_at": datetime.now(),
            "scraper_config": {
                "scraper_used": scraper_used,
                "jobs_found": len(saved_jobs)
            }
        })

        return {
            "company_id": company_id,
            "company_name": company["name"],
            "scraper_used": scraper_used,
            "jobs_found": len(saved_jobs),
            "jobs_saved": len(saved_jobs)
        }

    async def _save_jobs(self, company_id: str, jobs: List[ScrapedJob]) -> List[dict]:
        """Save jobs to database, deactivate missing jobs"""
        saved_jobs = []

        for job in jobs:
            job_data = {
                "company_id": company_id,
                "title": job.title,
                "location": job.location,
                "description": job.description,
                "requirements": job.requirements,
                "application_url": job.application_url,
                "employment_type": job.employment_type,
                "scraper_source": "automated",
                "is_active": True,
                "scraped_at": datetime.now()
            }

            # Upsert job (insert or update)
            saved_job = await jobs_dao.upsert(job_data)
            saved_jobs.append(saved_job)

        # Deactivate jobs that are no longer on the careers page
        all_application_urls = [job.application_url for job in jobs]
        await jobs_dao.deactivate_missing_jobs(company_id, all_application_urls)

        return saved_jobs

# Create singleton
scraping_manager = ScrapingManager()
```

---

### Phase 6: Celery Integration (Days 12-13)

**6.1: Celery Configuration**
```python
# tasks/celery_app.py
from celery import Celery
from celery.schedules import crontab
import os

# Create Celery app
celery_app = Celery(
    'melting_tasks',
    broker=os.getenv('REDIS_URL', 'redis://localhost:6379/0'),
    backend=os.getenv('REDIS_URL', 'redis://localhost:6379/0')
)

# Configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='America/New_York',
    enable_utc=True,

    # Task priority settings
    task_default_priority=5,
    task_acks_late=True,
    task_reject_on_worker_lost=True,

    # Retry settings
    task_autoretry_for=(Exception,),
    task_retry_kwargs={'max_retries': 3, 'countdown': 60},

    # Scheduled tasks
    beat_schedule={
        'batch-scrape-stale-companies': {
            'task': 'tasks.scraping_tasks.batch_scrape_stale_companies',
            'schedule': crontab(hour=3, minute=0),  # 3am EST daily
        },
    }
)
```

**6.2: Scraping Tasks**
```python
# tasks/scraping_tasks.py
from .celery_app import celery_app
from melting.core.scraping import scraping_manager, scraping_queue_dao
from melting.core.notifications import notification_manager
from melting.core.companies import companies_dao
from datetime import datetime, timedelta

@celery_app.task(bind=True, max_retries=3, priority=1)
async def scrape_company_task(self, company_id: str, user_id: str = None):
    """
    Celery task for scraping a single company

    Priority levels:
    1 = urgent (user waiting)
    2 = refresh (stale data)
    3 = batch (scheduled)
    """
    try:
        # Mark as in progress
        await scraping_queue_dao.mark_in_progress(company_id)

        # Run scraping
        result = await scraping_manager.scrape_company(company_id)

        # Mark as completed
        await scraping_queue_dao.mark_completed(company_id, result["jobs_found"])

        # Send notification if user is waiting
        if user_id:
            await notification_manager.notify_scraping_complete(
                user_id=user_id,
                company_id=company_id,
                jobs_found=result["jobs_found"]
            )

        return result

    except Exception as e:
        # Mark as failed
        await scraping_queue_dao.mark_failed(company_id, str(e))

        # Retry with exponential backoff
        raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))

@celery_app.task
async def batch_scrape_stale_companies():
    """
    Scheduled task to refresh stale companies (>3 days old)
    Runs daily at 3am EST
    """
    # Find companies not scraped in 3 days
    stale_threshold = datetime.now() - timedelta(days=3)
    stale_companies = await companies_dao.get_stale_companies(stale_threshold)

    print(f"Found {len(stale_companies)} stale companies to refresh")

    # Enqueue scraping jobs with low priority
    for company in stale_companies:
        await scraping_queue_dao.enqueue(
            company_id=company["id"],
            priority=3  # Batch priority
        )

        # Trigger Celery task
        scrape_company_task.apply_async(
            args=[company["id"]],
            priority=3
        )
```

---

### Phase 7: API Routes (Day 14)

**7.1: Scraping API**
```python
# api/routes/scraping.py
from fastapi import APIRouter, Depends
from melting.core.auth import get_current_user
from melting.core.scraping import scraping_queue_dao
from melting.tasks.scraping_tasks import scrape_company_task

router = APIRouter(prefix="/api/scraping", tags=["scraping"])

@router.post("/enqueue/{company_id}")
async def enqueue_scraping(
    company_id: str,
    current_user = Depends(get_current_user)
):
    """
    Enqueue scraping job for a company
    Returns immediately, sends notification when complete
    """
    from melting.core.companies import companies_dao

    # Check if company exists
    company = await companies_dao.get_by_id(company_id)
    if not company:
        return {"status": "failed", "message": "Company not found"}

    # Check if already scraped recently
    last_scraped = company.get("last_scraped_at")
    if last_scraped:
        hours_since_scraped = (datetime.now() - last_scraped).total_seconds() / 3600
        if hours_since_scraped < 24:
            return {
                "status": "success",
                "message": "Company was scraped recently, using cached data",
                "last_scraped_at": last_scraped
            }

    # Enqueue scraping job
    await scraping_queue_dao.enqueue(company_id, priority=1)  # Urgent

    # Trigger Celery task
    scrape_company_task.apply_async(
        args=[company_id, current_user["id"]],
        priority=1
    )

    return {
        "status": "success",
        "message": f"Scraping {company['name']} jobs, you'll be notified when complete",
        "company_id": company_id
    }

@router.get("/status/{company_id}")
async def get_scraping_status(
    company_id: str,
    current_user = Depends(get_current_user)
):
    """Get scraping status for a company"""
    status = await scraping_queue_dao.get_status(company_id)
    return {
        "status": "success",
        "data": status
    }
```

---

### Phase 8: Testing (Days 15-16)

**8.1: Module Tests**
```python
# tests/module/test_scraping_manager.py
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_scrape_company_greenhouse():
    """Test scraping a company with Greenhouse"""

    with patch('melting.core.scraping.scrapers.greenhouse_scraper.httpx.AsyncClient') as mock_client:
        # Mock HTML response
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = """
        <div class="opening">
            <a class="opening-title" href="/jobs/123">Backend Engineer</a>
            <span class="location">San Francisco</span>
        </div>
        """
        mock_client.return_value.__aenter__.return_value.get = AsyncMock(return_value=mock_response)

        # Test scraping
        from melting.core.scraping import scraping_manager
        result = await scraping_manager.scrape_company(company_id="test-company-id")

        assert result["jobs_found"] > 0
        assert result["scraper_used"] == "GreenhouseScraper"

@pytest.mark.asyncio
async def test_scrape_company_generic():
    """Test scraping a company with generic scraper"""
    # TODO: Test generic scraper with LLM mocking
    pass
```

---

## Cost Analysis

### Monthly Costs (1000 companies/day, 30% generic)

| Component | Cost |
|-----------|------|
| **LLM Parsing (GPT-4o-mini)** | $5.40/month |
| **Celery Worker Server** | $20/month |
| **Redis (managed)** | $10/month |
| **Total** | **~$35/month** |

**Cost per company:**
- ATS scrapers (Greenhouse/Lever/Ashby): **$0** (free)
- Generic scraper: **$0.0006** (LLM parsing)

**Very affordable!** 🎉

---

## User Flow

### When User Requests Jobs

```
1. User: "Find jobs at Stripe"
   ↓
2. API checks database for Stripe jobs
   ↓
3. If no jobs OR last_scraped > 3 days:
   - Add to scraping queue (priority=1, urgent)
   - Return: "Scraping Stripe jobs, you'll be notified when complete"
   ↓
4. Celery worker picks up task
   ↓
5. Scraping manager:
   - Finds domain (stripe.com)
   - Tries Greenhouse → Success!
   - Scrapes 45 jobs
   - Saves to database
   ↓
6. Send notification: "Found 45 jobs at Stripe"
   ↓
7. User sees notification, clicks to view jobs
```

---

## Timeline

| Phase | Duration | Deliverable |
|-------|----------|-------------|
| **Phase 1: Foundation** | 2 days | Database migration, models, DAOs |
| **Phase 2: Domain Finder** | 1 day | Domain finding utility |
| **Phase 3: ATS Scrapers** | 3 days | Greenhouse, Lever, Ashby scrapers |
| **Phase 4: Generic Scraper** | 3 days | Playwright + LLM parsing |
| **Phase 5: Scraping Manager** | 2 days | Orchestration logic |
| **Phase 6: Celery** | 2 days | Background tasks + scheduling |
| **Phase 7: API Routes** | 1 day | API endpoints |
| **Phase 8: Testing** | 2 days | Module + E2E tests |
| **Total** | **16 days** | **Complete scraping system** |

---

## Success Criteria

✅ Can scrape jobs from Greenhouse, Lever, Ashby (BeautifulSoup)
✅ Can scrape jobs from generic websites (Playwright + LLM)
✅ Background scraping with Celery (no user waiting)
✅ Automatic refresh every 3 days
✅ User notifications when scraping completes
✅ Cost: < $50/month for 1000 companies/day
✅ All tests passing

---

## Next Steps

1. **Review this plan** - Any changes needed?
2. **Start Phase 1** - Database migration
3. **Build incrementally** - Test each phase before moving on

Ready to start building? 🚀
