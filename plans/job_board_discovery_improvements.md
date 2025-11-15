# Job Board Discovery Improvements

## Current State

The job board discovery utility (`src/melting/core/common/job_board_discovery.py`) successfully:
- ✅ Discovers job board URLs by testing common patterns
- ✅ Verifies that pages exist (HTTP 200 response)
- ✅ Supports multiple job board platforms (Greenhouse, Lever, Ashby)

## Problem Discovered

During E2E testing of Lever integration (2025-11-14), we discovered an edge case:
- **Prismic** has an Ashby page at `https://jobs.ashbyhq.com/prismic`
- The page exists and returns HTTP 200
- **BUT** the page has NO active job listings (empty page)
- Our discovery utility still marks this as a valid job board URL

This causes issues:
1. False positives in job board discovery
2. Wasted scraping attempts on empty pages
3. Confusing UX (users see a job board URL but get 0 jobs when scraping)

## Required Enhancement

### Goal
Filter out job board pages that exist but have no active listings.

### Implementation Plan

1. **Add Listing Detection to Discovery Utility**
   - After verifying page exists (HTTP 200), parse the page to check for job listings
   - Each job board platform has different HTML structure for "no jobs" state:
     - **Greenhouse**: Look for `.opening` elements or "no current openings" text
     - **Lever**: Look for `.posting` elements or check if posting list is empty
     - **Ashby**: Look for job listing elements in their structure

2. **Update `job_board_discovery.py`**
   ```python
   async def _verify_job_board_has_listings(self, url: str, board_type: str) -> bool:
       """
       Verify that a job board page not only exists, but has active listings.

       Returns:
           True if page has listings, False if page is empty
       """
       # Fetch page
       # Parse HTML based on board_type
       # Check for job listing elements
       # Return True only if listings found
   ```

3. **Update Discovery Flow**
   - Current: `check_url_exists()` → add to discovered_urls
   - New: `check_url_exists()` → `verify_has_listings()` → add to discovered_urls

4. **Add Logging**
   - Log when a page is found but has no listings
   - Example: "Found Ashby page for Prismic but no active listings - skipping"

### Files to Modify

- `src/melting/core/common/job_board_discovery.py`
- Add tests to verify listing detection works correctly

### Edge Cases to Handle

1. **Rate limiting**: Don't fetch page twice (once for existence, once for listings)
   - Solution: Fetch once, check both existence AND listings in same request

2. **Slow pages**: Some job boards load listings via JavaScript
   - Initial solution: Only check HTML response (static content)
   - Future enhancement: Use headless browser if needed

3. **Temporary empty pages**: A company might have no openings today but have openings tomorrow
   - Solution: Still save the URL but mark it as "discovered_but_empty"
   - Allow manual override to keep URL even if empty

### Testing Plan

1. **Test with known empty pages**:
   - Prismic Ashby (confirmed empty as of 2025-11-14)

2. **Test with known active pages**:
   - Prismic Lever (has 4 jobs)
   - Other test companies

3. **Test "no listings" HTML patterns**:
   - Mock responses with different "no jobs" states
   - Verify detection works for each platform

## Priority

**Medium Priority** - This is a quality-of-life improvement, not a blocker:
- Current workaround: Users can manually remove empty job board URLs
- Impact: Reduces false positives and improves UX
- Effort: ~2-3 hours of work

## Future Enhancements

1. **Periodic re-checking**: Check empty pages monthly to see if they now have listings
2. **Listing count estimation**: Return estimated number of listings during discovery
3. **JavaScript rendering**: Use headless browser for job boards that load via JS
