# Playwright In-House Scraper - Implementation Plan

**Goal**: Build a robust, asynchronous in-house career page scraper using Playwright + Celery
**Priority**: P1 - Critical for companies without Greenhouse/Lever/Ashby

---

## User Flow

```
User: "find me all the jobs at Modular"
  ↓
Agent Tool: find_jobs(company_name="Modular")
  ↓
scraping_manager.find_jobs(company_name)
  ↓
1. domain_finder("Modular") → "modular.com"
  ↓
2. job_page_finder("modular.com") → Check for Greenhouse/Lever/Ashby/Careers URLs
  ↓
3. Check last_scraped_at in DB
  ↓
4. IF Greenhouse/Lever/Ashby found → Use existing scrapers (fast, structured)
   ELSE IF recently scraped (< 24 hours) → Return cached jobs from DB
   ELSE → Queue Celery worker for Playwright scraping
  ↓
5. [Celery Worker] Playwright scraper runs in background
   - Opens browser
   - Tries common career page URLs
   - Validates page (has text, reachable)
   - Handles pagination (clicks Load More, scrolls)
   - Extracts HTML → Markdown
   - Sends to LLM → JSON jobs list
   - Saves to DB
  ↓
6. Return jobs to agent tool
```

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                  AGENT TOOL LAYER                    │
│  find_jobs(company_name) - Called by agent          │
└─────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────┐
│              SCRAPING MANAGER (Orchestrator)         │
│  scraping_manager.find_jobs(company_name)           │
│  - Uses domain_finder utility                       │
│  - Uses job_page_finder utility                     │
│  - Checks last_scraped_at                           │
│  - Routes to best scraper (Greenhouse/Lever/Ashby)  │
│  - Falls back to Playwright if needed               │
└─────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────┐
│                  CELERY TASK LAYER                   │
│  playwright_scraper_task.delay(company_id)          │
│  - Runs in background worker                        │
│  - Rate limited (max 3 concurrent)                  │
│  - Timeout: 5 minutes per company                   │
└─────────────────────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────┐
│              PLAYWRIGHT SCRAPER MODULE               │
│  playwright_scraper.scrape_career_page()            │
│  - Opens browser (headless)                         │
│  - Finds career page                                │
│  - Handles pagination                               │
│  - Converts HTML → Markdown                         │
│  - Calls LLM to extract jobs                        │
└─────────────────────────────────────────────────────┘
```

---

## Implementation Plan

### Phase 1: Utilities & Validation

#### 1.1 Page Validator Utility

**File**: `src/melting/core/common/page_validator.py`

```python
"""
Page validation utility - Check if a URL is a valid career page
"""
import httpx
from typing import Dict, Any

async def validate_career_page(url: str) -> Dict[str, Any]:
    """
    Validate if a URL is a valid, reachable career page.

    Checks:
    - URL is reachable (status 200)
    - Page has text content (not empty)
    - Page doesn't redirect to 404 or error page
    - Page contains job-related keywords

    Returns:
        {
            "valid": True/False,
            "status_code": 200,
            "has_content": True/False,
            "has_job_keywords": True/False,
            "reason": "Page is valid" or error description
        }
    """
    result = {
        "valid": False,
        "status_code": None,
        "has_content": False,
        "has_job_keywords": False,
        "reason": None
    }

    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            response = await client.get(url)
            result["status_code"] = response.status_code

            # Check status code
            if response.status_code != 200:
                result["reason"] = f"Status code {response.status_code}"
                return result

            # Check has content
            content = response.text
            if not content or len(content) < 100:
                result["reason"] = "Page has no content"
                return result

            result["has_content"] = True

            # Check for job-related keywords
            content_lower = content.lower()
            job_keywords = ["job", "career", "position", "opening", "hiring", "role", "apply"]
            has_keywords = any(keyword in content_lower for keyword in job_keywords)
            result["has_job_keywords"] = has_keywords

            if not has_keywords:
                result["reason"] = "Page doesn't contain job-related keywords"
                return result

            # All checks passed
            result["valid"] = True
            result["reason"] = "Page is valid"
            return result

    except Exception as e:
        result["reason"] = f"Failed to fetch: {str(e)}"
        return result
```

**Usage:**
```python
validation = await validate_career_page("https://modular.com/careers")
if validation["valid"]:
    # Proceed with scraping
else:
    # Skip or try different URL
```

#### 1.2 Job Page Finder Utility

**File**: `src/melting/core/common/job_page_finder.py`

This already exists as `job_board_discovery.py`, but we need to ensure it returns ALL URLs (Greenhouse, Lever, Ashby, AND careers page).

**Enhancement needed:**
- Return careers_page_url in addition to job board URLs
- Validate each URL before returning

---

### Phase 2: Celery Infrastructure

#### 2.1 Celery App Configuration

**File**: `src/melting/celery_app.py`

```python
"""
Celery application for background tasks
"""
from celery import Celery
from celery.signals import worker_init
import os

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Create Celery app
celery_app = Celery(
    'melting',
    broker=os.getenv('REDIS_URL', 'redis://localhost:6379/0'),
    backend=os.getenv('REDIS_URL', 'redis://localhost:6379/0'),
    include=['melting.tasks.playwright_scraper_task']
)

# Celery configuration
celery_app.conf.update(
    # Task execution settings
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,

    # Task time limits
    task_time_limit=300,  # 5 minutes hard limit
    task_soft_time_limit=240,  # 4 minutes soft limit

    # Rate limiting for Playwright tasks
    task_routes={
        'melting.tasks.playwright_scraper_task.scrape_company_with_playwright': {
            'queue': 'playwright',
            'rate_limit': '3/m',  # Max 3 tasks per minute (concurrent limit)
        }
    },

    # Worker settings
    worker_prefetch_multiplier=1,  # Don't prefetch tasks
    worker_max_tasks_per_child=50,  # Restart worker after 50 tasks (prevent memory leaks)
)

@worker_init.connect
def init_worker(**kwargs):
    """Initialize worker - install Playwright browsers on first run"""
    try:
        import subprocess
        subprocess.run(['playwright', 'install', 'chromium'], check=True)
        print("Playwright browsers installed")
    except Exception as e:
        print(f"Failed to install Playwright browsers: {e}")
```

**Required dependencies:**
```bash
pip install celery redis
```

#### 2.2 Playwright Scraper Celery Task

**File**: `src/melting/tasks/playwright_scraper_task.py`

```python
"""
Celery task for Playwright-based career page scraping
"""
from melting.celery_app import celery_app
from melting.core.common.logging import app_logger
import asyncio

@celery_app.task(
    name='melting.tasks.playwright_scraper_task.scrape_company_with_playwright',
    bind=True,
    max_retries=2,
    default_retry_delay=60  # Retry after 1 minute
)
def scrape_company_with_playwright(self, company_id: str):
    """
    Background task: Scrape company jobs using Playwright

    Args:
        company_id: Company ID to scrape

    Returns:
        Dict with scraping results
    """
    try:
        # Run async scraper in sync Celery task
        from melting.core.scraping.playwright_scraper import PlaywrightScraper

        async def run_scraper():
            scraper = PlaywrightScraper()
            await scraper.initialize()
            try:
                result = await scraper.scrape_company(company_id)
                return result
            finally:
                await scraper.close()

        result = asyncio.run(run_scraper())

        app_logger.info(
            f"Playwright scraping complete for company {company_id}: "
            f"{result['jobs_found']} jobs found"
        )

        return result

    except Exception as e:
        app_logger.error(f"Playwright scraping failed for company {company_id}: {e}")
        # Retry task
        raise self.retry(exc=e)
```

---

### Phase 3: Playwright Scraper Module

#### 3.1 Playwright Scraper

**File**: `src/melting/core/scraping/playwright_scraper.py`

```python
"""
Playwright-based career page scraper

Uses Playwright to:
- Open browser
- Find career page
- Handle JavaScript/pagination
- Extract HTML
- Convert to markdown
- Use LLM to extract jobs
"""
from playwright.async_api import async_playwright, Browser, Page
from typing import List, Dict, Optional
from melting.core.common.logging import app_logger
from melting.core.exceptions import ValidationException, SystemOperationException

class PlaywrightScraper:
    """
    Playwright-based scraper for JS-heavy career pages
    """

    def __init__(self):
        self.browser: Optional[Browser] = None
        self.playwright = None

    async def initialize(self):
        """Start Playwright browser"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage']  # For Docker/production
        )
        app_logger.info("Playwright browser initialized")

    async def close(self):
        """Close browser and Playwright"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        app_logger.info("Playwright browser closed")

    async def scrape_company(self, company_id: str) -> Dict:
        """
        Main entry point: Scrape all jobs for a company

        Returns:
            {
                "company_name": str,
                "jobs_found": int,
                "jobs_added": int,
                "career_url": str,
                "status": "success" | "failed"
            }
        """
        from melting.core.dao import companies_dao, jobs_dao
        from melting.connectors.openai_client import openai_client

        # 1. Get company
        company = await companies_dao.get_by_id(company_id)
        if not company or not company.domain:
            raise ValidationException("Company not found or missing domain")

        app_logger.info(f"Starting Playwright scrape for {company.name} ({company.domain})")

        # 2. Find career page
        career_url = await self._find_career_page(company.domain)
        if not career_url:
            raise ValidationException(f"Could not find career page for {company.name}")

        app_logger.info(f"Found career page: {career_url}")

        # 3. Load page with Playwright (handles JS)
        markdown = await self._load_and_extract_markdown(career_url)

        # 4. Use LLM to extract jobs from markdown
        jobs_data = await self._extract_jobs_with_llm(markdown, company.name)

        app_logger.info(f"Extracted {len(jobs_data)} jobs from {career_url}")

        # 5. Save jobs to database
        jobs_added = 0
        for job_data in jobs_data:
            # Use existing _upsert_job logic from scraping_manager
            from melting.core.scraping.scraping_manager import scraping_manager
            result = await scraping_manager._upsert_job(
                company_id=company_id,
                job_data=job_data,
                source='in_house_playwright',
                force_update=False
            )
            if result == 'new':
                jobs_added += 1

        # 6. Update company last_scraped_at
        await companies_dao.update(company_id, {'last_scraped_at': 'NOW()'})

        return {
            "company_name": company.name,
            "jobs_found": len(jobs_data),
            "jobs_added": jobs_added,
            "career_url": career_url,
            "status": "success"
        }

    async def _find_career_page(self, domain: str) -> Optional[str]:
        """
        Find career page using pattern matching + validation
        """
        from melting.core.common.page_validator import validate_career_page

        patterns = [
            f"https://{domain}/careers",
            f"https://{domain}/jobs",
            f"https://{domain}/work-with-us",
            f"https://{domain}/join-us",
            f"https://{domain}/company/careers",
            f"https://{domain}/about/careers",
        ]

        for url in patterns:
            validation = await validate_career_page(url)
            if validation["valid"]:
                return url

        return None

    async def _load_and_extract_markdown(self, url: str) -> str:
        """
        Load page with Playwright, handle pagination, convert to markdown
        """
        page = await self.browser.new_page()

        try:
            # Navigate to page
            await page.goto(url, wait_until="networkidle", timeout=30000)

            # Wait for content to load
            await page.wait_for_timeout(2000)

            # Scroll to bottom to trigger lazy loading
            await self._scroll_to_bottom(page)

            # Click "Load More" / "Show All" buttons if present
            await self._click_load_more_buttons(page)

            # Extract HTML
            html = await page.content()

            # Convert HTML to markdown
            markdown = await self._html_to_markdown(html)

            return markdown

        finally:
            await page.close()

    async def _scroll_to_bottom(self, page: Page):
        """Scroll to bottom of page to load lazy-loaded content"""
        await page.evaluate("""
            async () => {
                await new Promise((resolve) => {
                    let totalHeight = 0;
                    const distance = 100;
                    const timer = setInterval(() => {
                        window.scrollBy(0, distance);
                        totalHeight += distance;

                        if (totalHeight >= document.body.scrollHeight) {
                            clearInterval(timer);
                            resolve();
                        }
                    }, 100);
                });
            }
        """)
        await page.wait_for_timeout(1000)

    async def _click_load_more_buttons(self, page: Page):
        """Click 'Load More', 'Show All', etc. buttons"""
        load_more_selectors = [
            'button:has-text("Load More")',
            'button:has-text("Show All")',
            'button:has-text("View All")',
            'a:has-text("Load More")',
            'a:has-text("Show All")',
        ]

        for selector in load_more_selectors:
            try:
                # Try to find and click button
                button = await page.query_selector(selector)
                if button:
                    await button.click()
                    await page.wait_for_timeout(2000)  # Wait for new jobs to load
                    app_logger.info(f"Clicked '{selector}' button")
            except Exception:
                # Button not found or not clickable, continue
                pass

    async def _html_to_markdown(self, html: str) -> str:
        """
        Convert HTML to markdown (text + links)

        Libraries to consider:
        - html2text
        - markdownify
        - beautifulsoup + custom extraction
        """
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, 'html.parser')

        # Remove scripts, styles, nav, footer
        for tag in soup(['script', 'style', 'nav', 'footer', 'header']):
            tag.decompose()

        # Extract text and links
        # For now, just get text (we can enhance this later)
        text = soup.get_text(separator='\n', strip=True)

        # Limit size (LLM token limits)
        if len(text) > 50000:
            text = text[:50000]

        return text

    async def _extract_jobs_with_llm(self, markdown: str, company_name: str) -> List[Dict]:
        """
        Use OpenAI to extract jobs from markdown
        """
        from melting.connectors.openai_client import openai_client

        # Reuse the existing extract_jobs_from_career_page method
        # But we need to adapt it to work with markdown instead of URL

        # For now, use a similar prompt
        import json
        from openai import AsyncOpenAI
        import os

        client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a job listing extraction expert. Extract ALL job listings from the provided text.\n\n"
                        "Return ONLY a valid JSON object in this exact format:\n"
                        "{\n"
                        '  "jobs": [\n'
                        "    {\n"
                        '      "title": "Senior Backend Engineer",\n'
                        '      "location": "San Francisco, CA (Remote)",\n'
                        '      "description": "Build scalable APIs",\n'
                        '      "posting_date": null,\n'
                        '      "job_url": null\n'
                        "    }\n"
                        "  ]\n"
                        "}\n\n"
                        "If NO jobs found, return {\"jobs\": []}"
                    )
                },
                {
                    "role": "user",
                    "content": f"Company: {company_name}\n\nCareer Page Content:\n{markdown[:20000]}"  # Limit to avoid token limits
                }
            ],
            max_tokens=4000
        )

        content = response.choices[0].message.content.strip()

        # Strip markdown fences
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        # Parse JSON
        data = json.loads(content)
        return data.get("jobs", [])
```

---

### Phase 4: Scraping Manager Orchestration

#### 4.1 Add `find_jobs()` Method to Scraping Manager

**File**: `src/melting/core/scraping/scraping_manager.py`

```python
async def find_jobs(
    self,
    company_name: str,
    force_rescrape: bool = False
) -> Dict:
    """
    Find all jobs for a company using best available method.

    Priority:
    1. Use Greenhouse/Lever/Ashby if available (fast, structured)
    2. Check if recently scraped (< 24 hours) - return cached jobs
    3. Queue Playwright scraper as fallback (slow, but comprehensive)

    Args:
        company_name: Company name
        force_rescrape: If True, ignore cache and rescrape

    Returns:
        {
            "status": "success" | "queued" | "failed",
            "company": {...},
            "jobs": [...],
            "jobs_count": int,
            "scraper_used": "greenhouse" | "lever" | "ashby" | "playwright" | "cached",
            "task_id": str (if queued)
        }
    """
    from melting.core.common.domain_finder import find_domain
    from melting.core.common.job_board_discovery import discover_job_boards
    from melting.core.dao import companies_dao, jobs_dao
    from melting.tasks.playwright_scraper_task import scrape_company_with_playwright
    from datetime import datetime, timedelta

    # Step 1: Find or get company domain
    try:
        domain_result = await find_domain(company_name, force_refresh=False)
        domain = domain_result["domain"]
    except Exception as e:
        raise ValidationException(f"Could not find domain for {company_name}")

    # Step 2: Get or create company
    from melting.core.companies import company_manager
    company_result = await company_manager.get_or_create_company(
        company_name=company_name,
        auto_discover_job_boards=True
    )
    company = company_result["company"]
    company_id = company["id"]

    # Step 3: Check job board URLs
    job_board_urls = company.get("job_board_urls", {})

    # Step 4: Use Greenhouse/Lever/Ashby if available
    if job_board_urls.get("greenhouse"):
        result = await self.scrape_company_greenhouse_jobs(company_id, force_rescrape)
        result["scraper_used"] = "greenhouse"
        result["status"] = "success"
        return result

    elif job_board_urls.get("lever"):
        result = await self.scrape_company_lever_jobs(company_id, force_rescrape)
        result["scraper_used"] = "lever"
        result["status"] = "success"
        return result

    elif job_board_urls.get("ashby"):
        result = await self.scrape_company_ashby_jobs(company_id, force_rescrape)
        result["scraper_used"] = "ashby"
        result["status"] = "success"
        return result

    # Step 5: Check if recently scraped (< 24 hours)
    company_obj = await companies_dao.get_by_id(company_id)
    if company_obj.last_scraped_at and not force_rescrape:
        time_since_scrape = datetime.utcnow() - company_obj.last_scraped_at
        if time_since_scrape < timedelta(hours=24):
            # Return cached jobs
            jobs = await jobs_dao.get_by_company_id(company_id)
            app_logger.info(f"Returning cached jobs for {company_name} (scraped {time_since_scrape} ago)")
            return {
                "status": "success",
                "company": company,
                "jobs": [job.model_dump() for job in jobs],
                "jobs_count": len(jobs),
                "scraper_used": "cached"
            }

    # Step 6: Queue Playwright scraper (last resort)
    app_logger.info(f"Queueing Playwright scraper for {company_name}")
    task = scrape_company_with_playwright.delay(company_id)

    return {
        "status": "queued",
        "company": company,
        "jobs": [],
        "jobs_count": 0,
        "scraper_used": "playwright",
        "task_id": task.id,
        "message": f"Scraping queued for {company_name}. This may take 2-5 minutes."
    }
```

---

### Phase 5: Agent Tool Integration

#### 5.1 Agent Tool: `find_jobs`

**File**: `src/melting/agents/tools/job_tools.py`

```python
from langchain.tools import tool
from melting.core.scraping.scraping_manager import scraping_manager

@tool
async def find_jobs(company_name: str) -> str:
    """
    Find all jobs for a company.

    Args:
        company_name: Name of the company (e.g., "Modular", "OpenAI")

    Returns:
        JSON string with job listings or status message
    """
    try:
        result = await scraping_manager.find_jobs(company_name, force_rescrape=False)

        if result["status"] == "queued":
            return json.dumps({
                "status": "queued",
                "message": result["message"],
                "task_id": result["task_id"]
            })

        elif result["status"] == "success":
            return json.dumps({
                "status": "success",
                "jobs_count": result["jobs_count"],
                "scraper_used": result["scraper_used"],
                "jobs": result["jobs"][:10]  # Return first 10 jobs
            })

        else:
            return json.dumps({
                "status": "failed",
                "message": "Failed to find jobs"
            })

    except Exception as e:
        return json.dumps({
            "status": "error",
            "message": str(e)
        })
```

---

## Database Schema Updates

No changes needed! The `companies` table already has:
- `last_scraped_at TIMESTAMP` - Track when last scraped
- `domain VARCHAR(255)` - Company domain
- `job_board_urls JSONB` - Store discovered URLs

---

## Dependencies

```bash
# Add to requirements.txt
playwright==1.40.0
celery==5.3.4
redis==5.0.1
html2text==2020.1.16  # For HTML → Markdown
```

**Install commands:**
```bash
pip install playwright celery redis html2text
playwright install chromium
```

---

## Configuration

### Environment Variables

Add to `.env`:
```bash
# Redis (for Celery)
REDIS_URL=redis://localhost:6379/0

# Playwright settings
PLAYWRIGHT_MAX_CONCURRENT=3  # Max concurrent Playwright scrapers
SCRAPE_CACHE_HOURS=24  # Hours before re-scraping same company
```

---

## Running the System

### Start Redis (locally)
```bash
brew install redis
brew services start redis
```

### Start Celery Worker
```bash
celery -A melting.celery_app worker --loglevel=info --queue=playwright
```

### Monitor Celery Tasks
```bash
celery -A melting.celery_app flower  # Web UI at http://localhost:5555
```

---

## Testing Strategy

### Unit Tests
```python
# tests/module/test_playwright_scraper.py
@pytest.mark.asyncio
async def test_find_career_page():
    scraper = PlaywrightScraper()
    await scraper.initialize()

    url = await scraper._find_career_page("stripe.com")
    assert url is not None
    assert "career" in url.lower() or "jobs" in url.lower()

    await scraper.close()

@pytest.mark.asyncio
async def test_page_validator():
    from melting.core.common.page_validator import validate_career_page

    result = await validate_career_page("https://stripe.com/jobs")
    assert result["valid"] == True
    assert result["status_code"] == 200
```

### Integration Test
```python
# tests/integration/test_celery_scraping.py
@pytest.mark.asyncio
async def test_playwright_scraping_task():
    # Queue task
    task = scrape_company_with_playwright.delay("company_id_here")

    # Wait for result
    result = task.get(timeout=300)  # 5 minutes

    assert result["status"] == "success"
    assert result["jobs_found"] > 0
```

---

## Performance Considerations

### Rate Limiting
- **Max 3 concurrent Playwright scrapers** (CPU/memory intensive)
- **Task timeout: 5 minutes** per company
- **Retry on failure: 2 times** with 1-minute delay

### Caching Strategy
- **Cache jobs for 24 hours** (avoid re-scraping)
- **Force rescrape** option for users who want fresh data
- **Background refresh** (optional future feature)

### Cost Optimization
- **Prioritize Greenhouse/Lever/Ashby** (free, fast, structured)
- **Use Playwright only as fallback** (expensive, slow)
- **OpenAI cost: ~$0.10 per company** (for LLM extraction)

---

## Implementation Checklist

### Phase 1: Utilities
- [ ] Create `page_validator.py` utility
- [ ] Test page validator with 5-10 URLs

### Phase 2: Celery Setup
- [ ] Install Redis locally
- [ ] Create `celery_app.py` configuration
- [ ] Create `playwright_scraper_task.py` Celery task
- [ ] Test Celery worker starts successfully

### Phase 3: Playwright Scraper
- [ ] Install Playwright: `playwright install chromium`
- [ ] Create `playwright_scraper.py` module
- [ ] Implement `scrape_company()` method
- [ ] Implement HTML → Markdown conversion
- [ ] Test with 3-5 real companies

### Phase 4: Scraping Manager
- [ ] Add `find_jobs()` method to scraping_manager
- [ ] Add caching logic (check last_scraped_at)
- [ ] Add Celery task queueing
- [ ] Test orchestration flow

### Phase 5: Agent Integration
- [ ] Create agent tool: `find_jobs(company_name)`
- [ ] Test tool with agent
- [ ] Handle "queued" status in agent

### Phase 6: Production
- [ ] Deploy Redis to production
- [ ] Deploy Celery worker to production
- [ ] Monitor Playwright memory usage
- [ ] Set up alerting for failed tasks

---

## Success Criteria

✅ Can scrape JS-heavy career pages (like Modular)
✅ Extracts ALL jobs (not just first page)
✅ Rate limited (max 3 concurrent scrapers)
✅ Cached for 24 hours (avoid re-scraping)
✅ Celery tasks run in background
✅ Agent tool works end-to-end
✅ Costs < $0.10 per company

---

## Notes

- **Playwright is expensive** (CPU, memory) - use sparingly
- **Celery workers need monitoring** - they can crash or hang
- **HTML → Markdown is lossy** - may miss some jobs
- **LLM extraction is probabilistic** - may have errors
- **For MVP**: Focus on Greenhouse/Lever/Ashby first, add Playwright later
