/**
 * Job data extraction from page metadata.
 *
 * Pure extraction functions — no Chrome APIs, no side effects.
 *
 * Extraction pipeline:
 *   1. JSON-LD JobPosting structured data (works for most ATS platforms)
 *   1b. Site-specific DOM extraction (for sites with missing/incomplete metadata)
 *   2. Open Graph meta tags + document.title parsing
 *   3. document.title pattern matching (fallback)
 *
 * To add a new site-specific extractor:
 *   1. Add a function extract<SiteName>Dom() in the "Site-specific extractors" section
 *   2. Register it in extractFromSiteDom() with a hostname check
 */

// ============================================================================
// Main entry point
// ============================================================================

function extractJobData() {
  // Tier 1: JSON-LD JobPosting
  const jsonLd = extractJsonLdJobPosting();
  if (jsonLd) return { ...jsonLd, tier: 1 };

  // Tier 1b: Site-specific DOM extraction for sites with missing/incomplete metadata
  const siteDom = extractFromSiteDom();
  if (siteDom) return { ...siteDom, tier: 1 };

  // Tier 2: OG tags + title parsing
  const ogData = extractFromOgTags();
  if (ogData.title || ogData.company) return { ...ogData, tier: 2 };

  // Tier 3: document.title pattern matching only
  const titleData = extractFromTitle();
  return { ...titleData, tier: 3 };
}

// ============================================================================
// Generic extractors (work across all sites)
// ============================================================================

function extractJsonLdJobPosting() {
  const scripts = document.querySelectorAll('script[type="application/ld+json"]');

  for (const script of scripts) {
    let parsed;
    try {
      parsed = JSON.parse(script.textContent);
    } catch (e) {
      // Malformed JSON-LD — skip, don't block tier 2/3
      continue;
    }

    // Handle @graph arrays
    const items = Array.isArray(parsed) ? parsed
      : parsed["@graph"] ? parsed["@graph"]
      : [parsed];

    for (const item of items) {
      if (item["@type"] === "JobPosting") {
        const title = item.title || "";
        const company = item.hiringOrganization?.name || "";
        let company_domain = null;

        // Extract domain from hiringOrganization.sameAs
        const sameAs = item.hiringOrganization?.sameAs;
        if (sameAs) {
          try {
            const url = new URL(sameAs);
            company_domain = url.hostname.replace(/^www\./, "");
          } catch (e) {
            // Invalid URL in sameAs — skip domain extraction
          }
        }

        return { title, company, company_domain };
        // Take first JobPosting if multiple
      }
    }
  }

  return null;
}

function extractFromOgTags() {
  const ogTitle = document.querySelector('meta[property="og:title"]')?.content || "";

  // Try document.title first — often more complete (e.g. Greenhouse includes
  // "Job Application for X at Y" while OG title only has "X - Department")
  const titleParsed = parseJobTitle(document.title);
  if (titleParsed.company) {
    return { title: titleParsed.title, company: titleParsed.company, company_domain: null };
  }

  // Fall back to OG title
  if (ogTitle) {
    const ogParsed = parseJobTitle(ogTitle);
    return { title: ogParsed.title, company: ogParsed.company, company_domain: null };
  }

  return { title: titleParsed.title, company: "", company_domain: null };
}

function extractFromTitle() {
  const parsed = parseJobTitle(document.title);
  return { title: parsed.title, company: parsed.company, company_domain: null };
}

function parseJobTitle(rawTitle) {
  const title = rawTitle.trim();
  if (!title) return { title: "", company: "" };

  // Pattern 1: "Job Application for X at Y"
  const appMatch = title.match(/^Job Application for (.+?) at (.+)$/i);
  if (appMatch) return { title: appMatch[1].trim(), company: appMatch[2].trim() };

  // Pattern 2: "X at Y | Z" or "X at Y • Z | W" (Wellfound includes location after •)
  const atPipeMatch = title.match(/^(.+?) at (.+?)\s*[|•·]/);
  if (atPipeMatch) return { title: atPipeMatch[1].trim(), company: atPipeMatch[2].trim() };

  // Pattern 3: "X | Y | Z" (e.g., "Software Engineer | Opal | LinkedIn")
  const pipeMatch = title.match(/^(.+?)\s*\|\s*(.+?)\s*\|/);
  if (pipeMatch) return { title: pipeMatch[1].trim(), company: pipeMatch[2].trim() };

  // Pattern 4: "X @ Y"
  const atSignMatch = title.match(/^(.+?)\s*@\s*(.+)$/);
  if (atSignMatch) return { title: atSignMatch[1].trim(), company: atSignMatch[2].trim() };

  // Pattern 5: "X - Y" (e.g., "Builder (Staff) - Neon")
  const dashMatch = title.match(/^(.+?)\s*-\s*(.+)$/);
  if (dashMatch) return { title: dashMatch[1].trim(), company: dashMatch[2].trim() };

  // Fallback: entire title as job title, empty company
  return { title, company: "" };
}

// ============================================================================
// Site-specific DOM extractors
//
// For sites where generic extraction (JSON-LD, OG tags, title parsing) fails
// or returns incomplete data. Each function returns {title, company, company_domain}
// or null to fall through to the next tier.
// ============================================================================

/**
 * Dispatcher — routes to per-site extractors based on hostname.
 * Add new sites here as hostname checks + extractor calls.
 */
function extractFromSiteDom() {
  const hostname = window.location.hostname;
  if (hostname.includes("linkedin.com")) return extractLinkedInDom();
  if (hostname.includes("zensearch.jobs")) return extractZenSearchDom();
  if (hostname.includes("wellfound.com")) return extractWellfoundDom();
  return null;
}

/** LinkedIn: search results pages lack JSON-LD and title is just "Job Title | LinkedIn". */
function extractLinkedInDom() {
  const titleEl =
    document.querySelector(".job-details-jobs-unified-top-card__job-title h1") ||
    document.querySelector(".job-details-jobs-unified-top-card__job-title") ||
    document.querySelector(".jobs-unified-top-card__job-title h1") ||
    document.querySelector(".jobs-unified-top-card__job-title") ||
    document.querySelector(".t-24.t-bold.inline");

  const companyEl =
    document.querySelector(".job-details-jobs-unified-top-card__company-name a") ||
    document.querySelector(".job-details-jobs-unified-top-card__company-name") ||
    document.querySelector(".jobs-unified-top-card__company-name a") ||
    document.querySelector(".jobs-unified-top-card__company-name");

  const title = titleEl?.textContent?.trim() || "";
  const company = companyEl?.textContent?.trim() || "";

  if (title && company) return { title, company, company_domain: null };

  // Fallback: h1 + company link in the detail section
  const detail =
    document.querySelector(".scaffold-layout__detail") ||
    document.querySelector(".jobs-search__job-details");
  if (detail) {
    const h1 = detail.querySelector("h1");
    const companyLink = detail.querySelector('a[href*="/company/"]');
    const t = h1?.textContent?.trim() || "";
    const c = companyLink?.textContent?.trim() || "";
    if (t && c) return { title: t, company: c, company_domain: null };
  }

  return null;
}

/** ZenSearch: SPA with static title "Jobs | Zen", no JSON-LD or OG tags. */
function extractZenSearchDom() {
  // Title and company live inside [data-sentry-component="TitleAndCompanyTopLevel"]
  const container = document.querySelector('[data-sentry-component="TitleAndCompanyTopLevel"]');
  if (container) {
    const title = container.querySelector(".zen-h3")?.textContent?.trim() || "";
    const company = container.querySelector(".zen-h4")?.textContent?.trim() || "";
    if (title && company) return { title, company, company_domain: null };
  }

  return null;
}

/** Wellfound: has JSON-LD but SPA may not have it ready; title includes location. */
function extractWellfoundDom() {
  // h1.inline = clean job title, h3.inline = clean company name (no location suffix)
  const title = document.querySelector("h1.inline")?.textContent?.trim() || "";
  const company = document.querySelector("h3.inline")?.textContent?.trim() || "";
  if (title && company) return { title, company, company_domain: null };

  return null;
}

// ============================================================================
// Exports
// ============================================================================

export { extractJobData, extractJsonLdJobPosting, extractFromSiteDom, extractFromOgTags, extractFromTitle, parseJobTitle };
