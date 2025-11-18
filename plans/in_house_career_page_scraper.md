# In-House Career Page Scraper - Implementation Plan

**Goal**: Build a generic scraper that can find and extract job listings from any company's career page
**Priority**: P0 - Blocking deployment
**Complexity**: High (but keep it simple!)

---

## Overview

Given a company name and domain, we need to:
1. Find the careers/jobs page on their website
2. Extract all job listings
3. Parse job details using LLM
4. Store in database

**Key Principle: SIMPLEST approach that works!**

---

## High-Level Flow

```
Input: Company name + domain
  ↓
1. Find jobs page (sitemap crawl OR pattern matching)
  ↓
2. Load page with Playwright (handle JS rendering)
  ↓
3. Extract HTML content
  ↓
4. Send to OpenAI to extract job listings as JSON
  ↓
5. Store jobs in database
  ↓
Output: List of jobs added
```

---

## Technical Decisions

### 1. Scraping Tool: Playwright vs Selenium

**DECISION: Use Playwright**

Reasons:
- ✅ Async/await native (fits our architecture)
- ✅ Faster and more reliable than Selenium
- ✅ Better documentation
- ✅ Auto-waits for elements (less flaky tests)
- ✅ Built-in network interception
- ❌ Requires browser installation (but simple: `playwright install`)

```bash
pip install playwright
playwright install chromium  # Only need chromium for headless
```

### 2. HTML Processing: Markdown conversion vs Direct HTML

**DECISION: Try OpenAI direct HTML first, fallback to markdown if needed**

Option A: Direct HTML to OpenAI
```python
html = await page.content()
# Send HTML directly to GPT-4
jobs = await openai_extract_jobs(html)
```

Option B: HTML → Markdown → OpenAI
```python
html = await page.content()
markdown = html_to_markdown(html)  # Using html2text or similar
jobs = await openai_extract_jobs(markdown)
```

**Start with Option A** (simpler), use Option B if HTML is too noisy.

### 3. Jobs Page Discovery Strategy

**DECISION: Hybrid approach - patterns first, then sitemap crawl if needed**

Strategy:
1. **Try common patterns first** (fast, works 80% of time)
   - `/careers`
   - `/jobs`
   - `/work-with-us`
   - `/join-us`
   - `/open-positions`
   - `/team/careers`

2. **Crawl sitemap if patterns fail** (slower, but comprehensive)
   - Parse `/sitemap.xml`
   - Look for URLs containing keywords: "career", "job", "hiring"

3. **Fallback: Homepage link scraping**
   - Find links on homepage containing "career", "jobs", "hiring"

---

## Implementation Plan

### Phase 1: Core Scraper Infrastructure

#### File: `src/melting/core/scraping/career_page_scraper.py`

```python
"""
Generic career page scraper using Playwright + OpenAI
"""
from playwright.async_api import async_playwright, Browser, Page
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)

class CareerPageScraper:
    """
    Scrapes job listings from company career pages
    """

    def __init__(self):
        self.browser: Optional[Browser] = None

    async def initialize(self):
        """Start browser instance"""
        playwright = await async_playwright().start()
        self.browser = await playwright.chromium.launch(headless=True)

    async def close(self):
        """Close browser instance"""
        if self.browser:
            await self.browser.close()

    async def scrape_company_jobs(
        self,
        company_name: str,
        domain: str
    ) -> List[Dict]:
        """
        Main entry point: scrape all jobs from company career page

        Returns:
            List of job dictionaries with fields:
            - title
            - location
            - description
            - posting_date
            - job_url
            - company_name
            - company_domain
        """
        # Step 1: Find career page URL
        career_url = await self.find_career_page(domain)

        if not career_url:
            raise ValueError(f"Could not find career page for {domain}")

        # Step 2: Load page and extract HTML
        html = await self.load_page_html(career_url)

        # Step 3: Use OpenAI to extract job listings
        jobs = await self.extract_jobs_with_llm(html, company_name, domain)

        return jobs
```

#### Key Methods to Implement

**1. Find Career Page**
```python
async def find_career_page(self, domain: str) -> Optional[str]:
    """
    Find the career page URL for a domain

    Strategy:
    1. Try common patterns
    2. Try sitemap.xml
    3. Try homepage link scraping
    """

    # Strategy 1: Common patterns
    patterns = [
        f"https://{domain}/careers",
        f"https://{domain}/jobs",
        f"https://{domain}/work-with-us",
        f"https://{domain}/join-us",
        f"https://{domain}/open-positions",
        f"https://{domain}/team/careers",
    ]

    for url in patterns:
        if await self.url_exists(url):
            logger.info(f"Found career page via pattern: {url}")
            return url

    # Strategy 2: Sitemap crawl
    sitemap_url = await self.find_in_sitemap(domain, keywords=["career", "job", "hiring"])
    if sitemap_url:
        logger.info(f"Found career page via sitemap: {sitemap_url}")
        return sitemap_url

    # Strategy 3: Homepage link scraping
    homepage_url = await self.find_on_homepage(domain, keywords=["career", "job", "hiring"])
    if homepage_url:
        logger.info(f"Found career page via homepage: {homepage_url}")
        return homepage_url

    return None

async def url_exists(self, url: str) -> bool:
    """Check if URL returns 200"""
    try:
        page = await self.browser.new_page()
        response = await page.goto(url, timeout=10000)
        await page.close()
        return response.status == 200
    except Exception:
        return False
```

**2. Load Page HTML**
```python
async def load_page_html(self, url: str) -> str:
    """
    Load page with Playwright and return HTML
    Handles JS rendering, waits for content
    """
    page = await self.browser.new_page()

    try:
        await page.goto(url, wait_until="networkidle")

        # Wait for common job listing elements to load
        # (adjust selectors as needed)
        await page.wait_for_timeout(2000)  # Give JS time to render

        html = await page.content()
        return html

    finally:
        await page.close()
```

**3. Extract Jobs with LLM**
```python
async def extract_jobs_with_llm(
    self,
    html: str,
    company_name: str,
    domain: str
) -> List[Dict]:
    """
    Use OpenAI to extract job listings from HTML
    """
    # Clean HTML (remove scripts, styles, etc.)
    cleaned_html = self.clean_html(html)

    # Truncate if too long (GPT-4 has token limits)
    if len(cleaned_html) > 50000:  # ~12k tokens
        cleaned_html = cleaned_html[:50000]

    # Call OpenAI
    from melting.core.llm.openai_client import openai_client

    prompt = f"""
Extract all job listings from this career page HTML.

Company: {company_name}
Domain: {domain}

For each job listing found, extract:
- title: Job title
- location: Job location (city, state, remote, etc.)
- description: Brief job description (1-2 sentences, not full text)
- posting_date: When job was posted (if available, else null)
- job_url: Direct link to job detail page (if available, else null)

Return a JSON array of job objects. If no jobs found, return empty array.

Example output:
[
  {{
    "title": "Senior Backend Engineer",
    "location": "San Francisco, CA (Remote)",
    "description": "Build scalable APIs and services",
    "posting_date": "2025-11-01",
    "job_url": "https://company.com/jobs/12345"
  }}
]

HTML:
{cleaned_html}
"""

    response = await openai_client.chat_completion(
        messages=[{"role": "user", "content": prompt}],
        model="gpt-4",
        response_format={"type": "json_object"}
    )

    jobs_data = json.loads(response.choices[0].message.content)

    # Add company info to each job
    for job in jobs_data.get("jobs", []):
        job["company_name"] = company_name
        job["company_domain"] = domain

    return jobs_data.get("jobs", [])

def clean_html(self, html: str) -> str:
    """
    Remove scripts, styles, and other noise from HTML
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, 'html.parser')

    # Remove script and style elements
    for script in soup(["script", "style", "nav", "footer", "header"]):
        script.decompose()

    # Get text or keep minimal HTML
    # Option 1: Just text
    # return soup.get_text(separator='\n', strip=True)

    # Option 2: Keep some structure (links, headers)
    return str(soup)
```

---

### Phase 2: Sitemap & Link Crawling Helpers

#### File: `src/melting/core/scraping/sitemap_crawler.py`

```python
"""
Sitemap parsing utilities
"""
import xml.etree.ElementTree as ET
import httpx

async def parse_sitemap(domain: str) -> List[str]:
    """
    Parse sitemap.xml and return all URLs
    """
    sitemap_url = f"https://{domain}/sitemap.xml"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(sitemap_url, timeout=10)
            if response.status_code != 200:
                return []

            root = ET.fromstring(response.content)

            # Handle both sitemap index and regular sitemap
            urls = []
            for elem in root.iter():
                if 'loc' in elem.tag:
                    urls.append(elem.text)

            return urls

        except Exception as e:
            logger.warning(f"Failed to parse sitemap for {domain}: {e}")
            return []

async def find_urls_with_keywords(
    urls: List[str],
    keywords: List[str]
) -> List[str]:
    """
    Filter URLs containing any of the keywords
    """
    matching_urls = []

    for url in urls:
        url_lower = url.lower()
        if any(keyword in url_lower for keyword in keywords):
            matching_urls.append(url)

    return matching_urls
```

---

### Phase 3: Integration into Scraping Manager

#### File: `src/melting/core/scraping/scraping_manager.py`

Add new method:

```python
async def scrape_in_house_jobs(
    self,
    company_id: str,
    company_name: str,
    domain: str
) -> Dict:
    """
    Scrape jobs from company's in-house career page

    Returns:
        {
            "status": "success" | "failed",
            "jobs_found": int,
            "jobs_added": int,
            "error": str (if failed)
        }
    """
    from melting.core.scraping.career_page_scraper import CareerPageScraper

    scraper = CareerPageScraper()

    try:
        await scraper.initialize()

        # Scrape jobs
        jobs = await scraper.scrape_company_jobs(company_name, domain)

        if not jobs:
            return {
                "status": "success",
                "jobs_found": 0,
                "jobs_added": 0,
                "message": "No jobs found on career page"
            }

        # Store jobs in database
        jobs_added = 0
        for job_data in jobs:
            # Check if job already exists (by URL or title+company)
            existing = await self.jobs_dao.find_by_url_or_title(
                url=job_data.get("job_url"),
                title=job_data["title"],
                company_id=company_id
            )

            if not existing:
                await self.jobs_dao.create({
                    "company_id": company_id,
                    "title": job_data["title"],
                    "location": job_data.get("location"),
                    "description": job_data.get("description"),
                    "posting_date": job_data.get("posting_date"),
                    "job_url": job_data.get("job_url"),
                    "source": "in_house_scraper",
                    "raw_data": job_data
                })
                jobs_added += 1

        return {
            "status": "success",
            "jobs_found": len(jobs),
            "jobs_added": jobs_added
        }

    except Exception as e:
        logger.error(f"Failed to scrape in-house jobs for {company_name}: {e}")
        return {
            "status": "failed",
            "jobs_found": 0,
            "jobs_added": 0,
            "error": str(e)
        }

    finally:
        await scraper.close()
```

---

### Phase 4: API Endpoint

#### File: `src/melting/api/routes/companies.py`

Add new endpoint:

```python
@router.post("/companies/{company_id}/scrape-jobs")
@handle_exceptions()
async def scrape_company_jobs(
    company_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Scrape jobs from company's in-house career page

    Request body: Not needed (uses company data from DB)

    Response:
        {
            "status": "success",
            "message": "Found 12 jobs, added 8 new jobs",
            "data": {
                "jobs_found": 12,
                "jobs_added": 8
            }
        }
    """
    from melting.core.scraping import scraping_manager
    from melting.core.companies import companies_dao

    # Get company info
    company = await companies_dao.get_by_id(company_id)
    if not company:
        raise ValidationException("Company not found")

    if not company.get("domain"):
        raise ValidationException("Company domain is required for scraping")

    # Scrape jobs
    result = await scraping_manager.scrape_in_house_jobs(
        company_id=company_id,
        company_name=company["name"],
        domain=company["domain"]
    )

    if result["status"] == "failed":
        raise SystemOperationException(
            f"Failed to scrape jobs for {company['name']}"
        )

    return {
        "status": "success",
        "message": f"Found {result['jobs_found']} jobs, added {result['jobs_added']} new jobs",
        "data": {
            "jobs_found": result["jobs_found"],
            "jobs_added": result["jobs_added"]
        }
    }
```

---

## Database Schema Considerations

Make sure `jobs` table has:

```sql
-- jobs table
CREATE TABLE IF NOT EXISTS jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    company_id UUID REFERENCES companies(id),
    title TEXT NOT NULL,
    location TEXT,
    description TEXT,
    posting_date DATE,
    job_url TEXT,  -- Direct link to job posting
    source TEXT,   -- 'greenhouse', 'lever', 'in_house_scraper', etc.
    raw_data JSONB,  -- Store original scraped data
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Index for deduplication
CREATE INDEX IF NOT EXISTS idx_jobs_url ON jobs(job_url);
CREATE INDEX IF NOT EXISTS idx_jobs_company_title ON jobs(company_id, title);
```

---

## Testing Strategy

### Manual Testing

```bash
# Test finding career page
curl -X POST http://localhost:8000/api/companies/{company_id}/scrape-jobs

# Test with known companies
# - Stripe: https://stripe.com/jobs
# - Vercel: https://vercel.com/careers
# - Linear: https://linear.app/careers
```

### Module Test

```python
# tests/module/test_career_page_scraper.py

@pytest.mark.asyncio
async def test_find_career_page():
    scraper = CareerPageScraper()
    await scraper.initialize()

    # Test with known domain
    url = await scraper.find_career_page("stripe.com")
    assert url is not None
    assert "jobs" in url or "careers" in url

    await scraper.close()

@pytest.mark.asyncio
async def test_extract_jobs_from_html():
    # Test with fixture HTML
    html = load_fixture("stripe_careers.html")

    scraper = CareerPageScraper()
    jobs = await scraper.extract_jobs_with_llm(html, "Stripe", "stripe.com")

    assert len(jobs) > 0
    assert "title" in jobs[0]
    assert "location" in jobs[0]
```

---

## Error Handling & Edge Cases

### Handle These Cases:

1. **No career page found**
   - Return empty list, don't throw error
   - Log for monitoring

2. **Career page found but no jobs**
   - Return empty list
   - Maybe company isn't hiring

3. **HTML too large**
   - Truncate HTML before sending to OpenAI
   - Focus on main content area

4. **JavaScript-heavy pages**
   - Playwright handles this automatically
   - Wait for networkidle

5. **Rate limiting**
   - Add delays between requests
   - Respect robots.txt

6. **Invalid HTML**
   - BeautifulSoup is forgiving
   - Catch parsing errors

---

## Cost Considerations

### OpenAI Costs

- GPT-4 pricing: ~$0.03 per 1K tokens
- Typical career page: ~10K tokens (input) + 1K tokens (output) = $0.33 per company
- For 100 companies: ~$33

**Optimization: Use GPT-4o-mini for extraction**
- 10x cheaper: $0.03 per company
- For 100 companies: ~$3

### Playwright Overhead

- Running headless browser is CPU/memory intensive
- Consider running scraping jobs in background queue (Celery/RQ)

---

## Future Improvements (Not MVP)

1. **Caching career page URLs**
   - Store found career URLs in `companies.career_page_url`
   - Skip discovery step on subsequent scrapes

2. **Scraping scheduler**
   - Daily/weekly scraping of all companies
   - Background job queue

3. **Better HTML cleaning**
   - Focus on job listing elements specifically
   - Use selectors if common patterns found

4. **Multi-page pagination handling**
   - Some career pages have pagination
   - Click "Load More" or "Next Page"

5. **Structured data extraction**
   - Look for JSON-LD schema markup
   - Many sites include structured job data

---

## Implementation Checklist

- [ ] Install Playwright: `pip install playwright && playwright install chromium`
- [ ] Create `career_page_scraper.py` with core scraping logic
- [ ] Create `sitemap_crawler.py` with sitemap parsing
- [ ] Implement `find_career_page()` with 3-strategy approach
- [ ] Implement `load_page_html()` with Playwright
- [ ] Implement `extract_jobs_with_llm()` with OpenAI
- [ ] Add `scrape_in_house_jobs()` to scraping_manager
- [ ] Create API endpoint in `companies.py`
- [ ] Update `jobs` table schema if needed
- [ ] Write module tests
- [ ] Test with 5-10 real companies
- [ ] Document any companies that fail + why
- [ ] Add error handling and logging
- [ ] Review costs (use GPT-4o-mini if possible)

---

## Success Criteria

✅ Can scrape 80%+ of major tech company career pages
✅ Extracts title, location, description, URL for each job
✅ Deduplicates jobs (don't add same job twice)
✅ Handles errors gracefully (doesn't crash on bad HTML)
✅ Costs < $0.10 per company on average
✅ Completes in < 30 seconds per company

---

## Notes

- **Keep it simple!** Don't over-engineer the HTML parsing
- Use GPT-4o-mini instead of GPT-4 to save costs
- Playwright is async-native, fits our architecture
- Test with real companies early and often
- Some companies will fail - that's okay, document and move on
