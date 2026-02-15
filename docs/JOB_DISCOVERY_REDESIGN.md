# Job Discovery Redesign: Website-First Approach

## Problem

The current job discovery service uses an **API-first** strategy: when no career page URL is known for a company, it generates slug candidates from the company name and domain, then queries all supported ATS platforms (Greenhouse, Lever, Ashby, Dover, YC) in parallel hoping for a match.

This produces **false positives for companies with common or ambiguous names**, particularly non-tech companies. For example, an architecture firm based in NYC returned a job listing in Dublin, Ireland — almost certainly a slug collision with a different company on the same ATS platform.

The slug generation is fundamentally a guess. A company called "Summit Architecture" generates slugs like `"summit"`, `"summit-architecture"`, `"summitarchitecture"` — any of which could match unrelated companies across ATS platforms. The domain verification step (comparing against metadata in Ashby/Lever HTML) exists but is inconsistent across platforms and is a post-hoc check on a guess.

## Current Flow

```
No career_page_url provided
    |
    v
Generate slug candidates from company_name + domain
    |
    v
Try all ATS APIs in parallel (Ashby, Lever, Greenhouse, Dover, YC)
    |
    v
If found: verify via domain comparison (inconsistent across ATS platforms)
    |
    v
If not found: fall back to Playwright browser scraping
```

The problem is in step 2 — querying ATS platforms with guessed slugs before verifying that the company actually uses that platform.

## Planned Approach: Website-First Discovery

Instead of guessing ATS slugs, start from the company's verified website and follow the path a real user would take to find their job listings.

### Core Flow

```
1. Open company homepage in Playwright
2. Find the careers/jobs link (keyword scoring on page links)
3. Follow the link, observe where it goes
4. Route based on the result:

   a. Careers page redirects to a known ATS domain?
      -> Close browser, use ATS client with the verified slug

   b. Careers page stays on company domain but embeds an ATS iframe/widget?
      -> Close browser, use ATS client with the verified slug

   c. Careers page stays on company domain, no ATS detected?
      -> Continue with Playwright + LLM extraction (existing path)

   d. No careers link found on homepage?
      -> Try fallback URL patterns (careers.{domain}, {domain}/careers, {domain}/jobs, etc.)

   e. Still no careers page found?
      -> Fall back to API-based ATS slug discovery (existing approach, as last resort)
```

### Why This Is Better

- **Eliminates false positives from slug collisions.** You only hit an ATS API when you've confirmed the company's website actually points to that ATS.
- **Produces verified ATS slugs.** When a careers page redirects to `https://jobs.lever.co/acme-architecture`, you know the exact slug. No guessing.
- **Catches ATS platforms we don't handle yet.** If a careers page redirects to Workday, iCIMS, SmartRecruiters, etc., we can log it and handle it with Playwright extraction rather than silently returning wrong results from a different platform.
- **Matches real user behavior.** A person looking for jobs at a company would go to their website first. This approach mirrors that.

### Tradeoffs

- **Slower for the common case.** Every discovery now requires at least one browser page load (the company homepage) before potentially handing off to an ATS client. This adds roughly 5-10 seconds compared to the pure API approach.
- **Requires a running browser instance for every discovery request**, even for companies that use well-known ATS platforms. The browser session is lightweight (1-2 page loads to find and follow a careers link), but it's still more resource-intensive than HTTP-only discovery.
- **Some company websites are slow, broken, or block automated browsers.** The existing Playwright scraper already deals with this, but it becomes a factor for every request rather than just the fallback path.

These are acceptable tradeoffs. False positives are actively harmful — they waste users' time and erode trust in the results. A few extra seconds of discovery time is a better outcome than returning jobs from the wrong company.

## ATS Redirect Detection

When the browser follows a careers link, check whether the final URL lands on a known ATS domain. This is straightforward URL pattern matching on the navigation result — the same `detect_job_board()` function used today can determine the ATS type and extract the slug from the final URL.

Known ATS domains to check:
- `jobs.ashbyhq.com` (Ashby)
- `jobs.lever.co` (Lever)
- `boards.greenhouse.io`, `job-boards.greenhouse.io` (Greenhouse)
- `app.dover.com` (Dover)
- `ycombinator.com/companies/*/jobs`, `workatastartup.com` (YC)

If the final URL matches any of these, close the browser and use the corresponding ATS client with the slug extracted from the URL.

## ATS Iframe/Widget Detection

Some companies host their careers page on their own domain but embed an ATS board within it. This requires inspecting the rendered page DOM after Playwright loads it.

Known patterns to detect:
- **Standard iframes**: `<iframe src="https://jobs.lever.co/...">` or similar for other ATS platforms
- **Greenhouse embed script**: Injects a `<div id="grnhse_app">` element, loaded via `https://boards.greenhouse.io/embed/job_board/js?for={slug}`
- **Lazily-loaded iframes**: `src` attribute set via JavaScript after page load (Playwright handles this since it executes JS)
- **ATS widget scripts**: Some platforms inject content via `<script>` tags rather than iframes

This area needs experimentation. The plan is to collect real examples of company sites that embed ATS boards and catalog the DOM patterns that appear after Playwright renders them. Implementation should handle the most common patterns first and expand coverage over time.

## Fallback to API-Based Discovery

If the website-first approach finds no careers page (no link on the homepage, no results from fallback URL patterns), fall back to the existing API-based slug discovery as a last resort.

This preserves coverage for companies that have ATS listings but don't link to them from their website. The false positive risk remains for this path, but it's now gated behind a genuine attempt to find the real careers page first — so it only applies to the subset of companies with no discoverable careers presence on their own site.

## Implementation Scope

The changes are confined to the scraper microservice (`services/scraper/`):

- **`core/job_fetching/job_fetcher.py`**: Reorder the routing logic. Website-first becomes the primary path; API-based discovery becomes the fallback.
- **`scrapers/career_page/scraper.py`**: The existing career page scraper already handles homepage link scoring, fallback URLs, and iframe detection. It becomes the entry point for all discovery, not just the fallback.
- **`core/job_fetching/job_board_router.py`**: The `detect_job_board()` function is reused as-is to identify ATS redirects.
- **ATS iframe/widget detection**: New logic to inspect the rendered DOM for embedded ATS content. This extends the existing iframe check in the career page scraper.

The main app, webhook handling, ATS clients, and job normalization are unchanged. The interface between the scraper and main app (webhook payloads) stays the same — only the internal routing within the scraper changes.

---

## Phase 2: Scraper Service Overhaul

After the website-first discovery redesign is in place, the scraper service (`services/scraper/`) needs a broader rebuild. The discovery change is the immediate priority because it fixes a user-facing correctness problem, but the items below address accumulated technical debt and gaps in the service.

### 1. Add Persistence

The scraper currently uses SQLite with WAL mode for the job queue, but there's no durable persistence for discovery results, crawl history, or operational state across restarts. Add proper persistence so that:
- Previously discovered career page URLs are cached and reused (avoids re-discovering the same company's careers page on every refresh).
- Scrape history is retained (when a company was last scraped, what was found, what ATS type was detected).
- Queue state survives service restarts cleanly.

### 2. Clean Up Service Structure

The directory layout under `services/scraper/` has grown organically. Restructure it for readability:
- Clear separation between the API layer, core logic, ATS connectors, and browser-based scrapers.
- Consistent file naming and module organization.
- Each module should have a single, obvious responsibility.

### 3. Sharpen Playwright Usage

The Playwright browser automation code works but has accumulated complexity. Tighten it up:
- Reduce unnecessary page interactions and waits.
- Consolidate browser context management (pool creation, reuse, cleanup).
- Make error handling for browser crashes, timeouts, and navigation failures more predictable.
- Remove any defensive code that's no longer needed after the website-first redesign.

### 4. Remove Unnecessary Comments

Strip out comments that restate what the code does, outdated TODOs, and commented-out code blocks. Keep only comments that explain *why* something non-obvious is done.

### 5. Add Testing

The scraper service currently has minimal test coverage. Add tests for:
- ATS client response parsing (unit tests with fixture data for each platform).
- Job board detection and slug extraction.
- Career page link scoring logic.
- Webhook payload construction and signing.
- End-to-end discovery flow with mocked browser and ATS responses.

### 6. Reduce Code Volume

Look for opportunities to make the service more concise:
- Deduplicate shared patterns across ATS clients (common HTTP fetching, response normalization).
- Simplify the worker/queue interaction if the abstractions are heavier than they need to be.
- Collapse small utility modules that don't justify their own files.

### 7. Remove Dead Code

Audit the service for unused modules, functions, imports, and configuration. Remove anything that isn't actively called. This includes:
- Legacy scraping strategies that have been superseded.
- Unused helper functions or constants.
- Configuration options that are never read.

### 8. Consolidate LLM Extraction in the Scraper

Determine whether all LLM-based extraction (job listing parsing, job detail extraction) happens in the scraper service or if some still runs in the main app. If extraction logic is split across both, consolidate it in the scraper so that:
- The main app receives structured, already-extracted job data — it never runs LLM calls for scraping purposes.
- LLM prompts, model selection, and extraction logic live in one place.
- The main app's LLM usage is reserved for user-facing features (outreach drafting, template rendering, etc.), not scraping infrastructure.

### 9. Harden Service-to-App Communication

Review and tighten the webhook interface between the scraper service and main app:
- Ensure webhook payloads are well-documented with a clear schema (fields, types, which are optional).
- Verify HMAC signature validation is consistent and tested.
- Make error/failure payloads informative enough for the main app to surface useful messages to users (e.g., "company website unreachable" vs. "no careers page found" vs. "ATS API error").
- Consider versioning the webhook payload format so the scraper and main app can evolve independently without breaking each other.
