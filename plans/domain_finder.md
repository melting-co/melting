DataLinx-Style Architecture for Domain Finder (Apollo + OpenAI with Caching)

  Based on DataLinx patterns, here's how to architect this feature:

  File Organization

  src/melting/
  ├── connectors/                      # 🔌 External API integrations
  │   ├── __init__.py
  │   ├── apollo_client.py             # Apollo.io API client
  │   └── openai_client.py             # OpenAI API client (or reuse existing)
  │
  ├── core/
  │   ├── dao/
  │   │   ├── companies_dao.py         # Already exists - add domain caching
  │   │   ├── rate_limits_dao.py       # Rate limiting (already exists)
  │   │   └── api_usage_dao.py         # API usage tracking (already exists)
  │   │
  │   ├── utils/
  │   │   └── domain_finder.py         # ✅ Domain finding utility (orchestration)
  │   │
  │   ├── companies/
  │   │   └── company_manager.py       # Uses domain_finder utility
  │   │
  │   └── rate_limiting/
  │       └── rate_limit_manager.py    # Rate limit enforcement
  │
  └── api/
      └── routes/
          └── companies.py             # API endpoint calls company_manager

  Architecture Layers

  ┌─────────────────────────────────────────────────────┐
  │                    API LAYER                         │
  │  api/routes/companies.py                            │
  │  - POST /api/companies (create company)             │
  │  - Calls company_manager                            │
  ├─────────────────────────────────────────────────────┤
  │                  MANAGER LAYER                       │
  │  core/companies/company_manager.py                  │
  │  - create_company(name) → calls domain_finder       │
  │  - Uses companies_dao for persistence               │
  ├─────────────────────────────────────────────────────┤
  │                  UTILITY LAYER                       │
  │  core/utils/domain_finder.py                        │
  │  - find_domain(company_name) → orchestrates flow    │
  │  - Check cache → Try Apollo → Try OpenAI            │
  ├─────────────────────────────────────────────────────┤
  │                CONNECTOR LAYER                       │
  │  connectors/apollo_client.py                        │
  │  - search_company(name) → Apollo API                │
  │  connectors/openai_client.py                        │
  │  - infer_domain(name) → OpenAI API                  │
  ├─────────────────────────────────────────────────────┤
  │                    DAO LAYER                         │
  │  core/dao/companies_dao.py                          │
  │  - get_by_name(name) → Check cache                  │
  │  - update_domain(id, domain) → Cache result         │
  │  core/dao/rate_limits_dao.py                        │
  │  core/dao/api_usage_dao.py                          │
  └─────────────────────────────────────────────────────┘

  ---
  Implementation Files

  1. Connector: Apollo Client (connectors/apollo_client.py)

  """
  Apollo.io API Client

  Handles company search and enrichment via Apollo.io API.
  """
  import os
  from typing import Optional, Dict, Any
  import httpx

  from melting.core.common.logging import app_logger
  from melting.core.exceptions import SystemOperationException

  logger = app_logger


  class ApolloClient:
      """Client for Apollo.io API operations"""

      def __init__(self):
          self.api_key = os.getenv("APOLLO_API_KEY")
          if not self.api_key:
              logger.warning("APOLLO_API_KEY not configured. Apollo features will be disabled.")
          self.base_url = "https://api.apollo.io/v1"

      async def search_company(self, company_name: str) -> Optional[Dict[str, Any]]:
          """
          Search for company by name using Apollo.io.
          
          Args:
              company_name: Company name to search
              
          Returns:
              Company data with domain, or None if not found
              
          Raises:
              SystemOperationException: If API call fails
          """
          if not self.api_key:
              logger.warning("Apollo API key not configured, skipping Apollo search")
              return None

          try:
              async with httpx.AsyncClient(timeout=30.0) as client:
                  response = await client.post(
                      f"{self.base_url}/organizations/search",
                      headers={
                          "X-Api-Key": self.api_key,
                          "Content-Type": "application/json"
                      },
                      json={
                          "q_organization_name": company_name,
                          "per_page": 1  # Only need best match
                      }
                  )

                  if response.status_code == 200:
                      data = response.json()
                      organizations = data.get("organizations", [])

                      if organizations:
                          org = organizations[0]
                          return {
                              "name": org.get("name"),
                              "domain": org.get("primary_domain") or org.get("website_url"),
                              "industry": org.get("industry"),
                              "size": org.get("estimated_num_employees"),
                              "apollo_id": org.get("id"),
                              "confidence": "high"  # Apollo is authoritative
                          }

                      logger.info(f"Apollo found no results for company: {company_name}")
                      return None

                  elif response.status_code == 429:
                      # Rate limit hit
                      logger.warning(f"Apollo rate limit exceeded")
                      return None
                  else:
                      logger.error(f"Apollo API error: {response.status_code} - {response.text}")
                      return None

          except httpx.TimeoutException:
              logger.warning(f"Apollo API timeout for company: {company_name}")
              return None
          except Exception as e:
              raise SystemOperationException(f"Apollo company search failed", e)


  # Singleton instance
  apollo_client = ApolloClient()

  2. Connector: OpenAI Client Enhancement (connectors/openai_client.py)

  """
  OpenAI API Client

  Handles LLM-based operations including domain inference.
  """
  import os
  from typing import Optional
  from openai import AsyncOpenAI

  from melting.core.common.logging import app_logger
  from melting.core.exceptions import SystemOperationException

  logger = app_logger


  class OpenAIClient:
      """Client for OpenAI API operations"""

      def __init__(self):
          self.api_key = os.getenv("OPENAI_API_KEY")
          if not self.api_key:
              logger.warning("OPENAI_API_KEY not configured. OpenAI features will be disabled.")
              self.client = None
          else:
              self.client = AsyncOpenAI(api_key=self.api_key)

      async def infer_domain(self, company_name: str) -> Optional[str]:
          """
          Infer company domain using GPT.
          
          Args:
              company_name: Company name
              
          Returns:
              Inferred domain (e.g., "stripe.com") or None if inference fails
              
          Raises:
              SystemOperationException: If API call fails
          """
          if not self.client:
              logger.warning("OpenAI client not configured, skipping domain inference")
              return None

          try:
              response = await self.client.chat.completions.create(
                  model="gpt-4o-mini",  # Fast, cheap model for simple inference
                  messages=[
                      {
                          "role": "system",
                          "content": (
                              "You are a domain name expert. Given a company name, "
                              "respond with ONLY the most likely company domain name "
                              "(e.g., 'stripe.com' for 'Stripe'). "
                              "Do not include http://, www., or any explanations. "
                              "Just the domain."
                          )
                      },
                      {
                          "role": "user",
                          "content": f"Company name: {company_name}"
                      }
                  ],
                  temperature=0,  # Deterministic
                  max_tokens=20   # Domain names are short
              )

              domain = response.choices[0].message.content.strip().lower()

              # Basic validation - should look like a domain
              if "." in domain and len(domain) < 100 and not " " in domain:
                  logger.info(f"OpenAI inferred domain for {company_name}: {domain}")
                  return domain
              else:
                  logger.warning(f"OpenAI returned invalid domain: {domain}")
                  return None

          except Exception as e:
              raise SystemOperationException(f"OpenAI domain inference failed", e)


  # Singleton instance
  openai_client = OpenAIClient()

  3. Utility: Domain Finder (core/utils/domain_finder.py)

  """
  Domain Finder Utility

  Finds company domains using multi-tier strategy:
  1. Check database cache
  2. Try Apollo.io API (primary)
  3. Fallback to OpenAI inference
  4. Cache successful results

  This is a UTILITY (not a manager) because it's a helper function
  used by company_manager, not a business logic orchestrator itself.
  """
  from typing import Optional, Dict, Any

  from melting.connectors.apollo_client import apollo_client
  from melting.connectors.openai_client import openai_client
  from melting.core.dao.companies_dao import companies_dao
  from melting.core.dao.rate_limits_dao import rate_limits_dao
  from melting.core.dao.api_usage_dao import api_usage_dao
  from melting.core.common.logging import app_logger
  from melting.core.exceptions import ValidationException

  logger = app_logger


  async def find_domain(
      company_name: str,
      user_id: str,
      force_refresh: bool = False
  ) -> Dict[str, Any]:
      """
      Find company domain using tiered strategy with caching.
      
      Strategy:
      1. Check database cache (unless force_refresh=True)
      2. Try Apollo.io API (authoritative source)
      3. Fallback to OpenAI inference
      4. Cache successful results
      
      Args:
          company_name: Company name to find domain for
          user_id: User ID for rate limiting
          force_refresh: Skip cache and force fresh API lookup
          
      Returns:
          {
              "domain": "stripe.com",
              "source": "cache|apollo|openai",
              "api_calls_made": {
                  "apollo": True/False,
                  "openai": True/False
              },
              "confidence": "high|medium|low"
          }
          
      Raises:
          ValidationException: If all methods fail
      """
      result = {
          "domain": None,
          "source": None,
          "api_calls_made": {
              "apollo": False,
              "openai": False
          },
          "confidence": None
      }

      # Step 1: Check database cache
      if not force_refresh:
          cached = await companies_dao.get_by_name(company_name)
          if cached and cached.get("domain"):
              logger.info(f"Domain found in cache for {company_name}: {cached['domain']}")
              result["domain"] = cached["domain"]
              result["source"] = "cache"
              result["confidence"] = "high"  # Cached from previous successful lookup
              return result

      # Step 2: Try Apollo.io (primary source)
      try:
          # Check Apollo rate limit
          if await rate_limits_dao.check_limit(user_id, "apollo"):
              apollo_data = await apollo_client.search_company(company_name)

              # Track API usage
              await api_usage_dao.log_usage(user_id, "apollo", "company_search")
              result["api_calls_made"]["apollo"] = True

              if apollo_data and apollo_data.get("domain"):
                  domain = apollo_data["domain"]
                  logger.info(f"Apollo found domain for {company_name}: {domain}")

                  result["domain"] = domain
                  result["source"] = "apollo"
                  result["confidence"] = "high"

                  # Cache the result
                  await companies_dao.upsert_domain(company_name, domain, "apollo")

                  return result
          else:
              logger.warning(f"Apollo rate limit exceeded for user {user_id}")

      except Exception as e:
          logger.error(f"Apollo search failed for {company_name}: {e}")
          # Continue to fallback

      # Step 3: Fallback to OpenAI inference
      try:
          # Check OpenAI rate limit
          if await rate_limits_dao.check_limit(user_id, "openai"):
              inferred_domain = await openai_client.infer_domain(company_name)

              # Track API usage
              await api_usage_dao.log_usage(user_id, "openai", "domain_inference")
              result["api_calls_made"]["openai"] = True

              if inferred_domain:
                  logger.info(f"OpenAI inferred domain for {company_name}: {inferred_domain}")

                  result["domain"] = inferred_domain
                  result["source"] = "openai"
                  result["confidence"] = "medium"  # LLM inference is less reliable

                  # Cache the result
                  await companies_dao.upsert_domain(company_name, inferred_domain, "openai")

                  return result
          else:
              logger.warning(f"OpenAI rate limit exceeded for user {user_id}")

      except Exception as e:
          logger.error(f"OpenAI inference failed for {company_name}: {e}")

      # Step 4: All methods failed
      logger.warning(f"Could not find domain for {company_name} using any method")
      raise ValidationException(
          f"Could not find domain for {company_name}. "
          "Please provide the company website manually."
      )

  4. DAO Updates (core/dao/companies_dao.py)

  """Companies DAO with domain caching"""

  class CompaniesDAO:
      """Companies data access object"""

      # ... existing methods ...

      async def get_by_name(self, company_name: str) -> Optional[Dict[str, Any]]:
          """Get company by name (for cache lookup)"""
          conn = await get_db_pool()
          async with conn.acquire() as db:
              row = await db.fetchrow(
                  """
                  SELECT id, name, domain, domain_source, industry, size
                  FROM companies
                  WHERE LOWER(name) = LOWER($1)
                  LIMIT 1
                  """,
                  company_name
              )
              return dict(row) if row else None

      async def upsert_domain(
          self,
          company_name: str,
          domain: str,
          source: str
      ) -> None:
          """
          Insert or update company domain (caching strategy).
          
          Args:
              company_name: Company name
              domain: Domain found
              source: Where domain came from (apollo, openai, manual)
          """
          conn = await get_db_pool()
          async with conn.acquire() as db:
              await db.execute(
                  """
                  INSERT INTO companies (name, domain, domain_source, updated_at)
                  VALUES ($1, $2, $3, NOW())
                  ON CONFLICT (name)
                  DO UPDATE SET
                      domain = EXCLUDED.domain,
                      domain_source = EXCLUDED.domain_source,
                      updated_at = NOW()
                  """,
                  company_name, domain, source
              )


  # Singleton
  companies_dao = CompaniesDAO()

  5. Manager Usage (core/companies/company_manager.py)

  """Company Manager - uses domain_finder utility"""

  from melting.core.utils.domain_finder import find_domain
  from melting.core.dao.companies_dao import companies_dao
  from melting.core.exceptions import ValidationException


  class CompanyManager:
      """Manages company operations"""

      async def create_company(
          self,
          user_id: str,
          name: str,
          domain: Optional[str] = None
      ) -> Dict[str, Any]:
          """
          Create company, finding domain if not provided.
          
          Args:
              user_id: User creating the company
              name: Company name
              domain: Optional domain (if not provided, will be found automatically)
              
          Returns:
              Created company data
          """
          # If domain not provided, find it
          if not domain:
              domain_result = await find_domain(name, user_id)
              domain = domain_result["domain"]

          # Create company
          company_id = await companies_dao.create({
              "name": name,
              "domain": domain,
              "domain_source": "manual" if domain else None
          })

          return await companies_dao.get_by_id(company_id)


  # Singleton
  company_manager = CompanyManager()

  ---
  Key DataLinx Patterns Applied

  ✅ 1. Connectors for External APIs

  - connectors/apollo_client.py - Apollo.io integration
  - connectors/openai_client.py - OpenAI integration
  - Pattern: External services in connectors/, not core/

  ✅ 2. Utilities for Orchestration

  - core/utils/domain_finder.py - Orchestrates the lookup flow
  - Pattern: Utilities coordinate between connectors and DAOs
  - Not a manager: This is a helper function, not business logic

  ✅ 3. DAOs for Persistence

  - companies_dao.upsert_domain() - Cache domain lookups
  - Pattern: All database operations go through DAOs

  ✅ 4. Managers Use Utilities

  - company_manager calls find_domain() utility
  - Pattern: Managers orchestrate business logic, utilities are helpers

  ✅ 5. Singleton Pattern

  - All connectors, DAOs exported as singletons
  - Pattern: Single instance per application

  ---
  Summary: DataLinx Architecture for Domain Finding

  Layers (top to bottom):
  1. API → companies.py (HTTP endpoints)
  2. Manager → company_manager.py (business logic)
  3. Utility → domain_finder.py (orchestration)
  4. Connectors → apollo_client.py, openai_client.py (external APIs)
  5. DAOs → companies_dao.py, rate_limits_dao.py (persistence)

  Key Differences from Your Initial Idea:
  - ✅ domain_finder.py goes in core/utils/ (NOT a manager, it's a utility)
  - ✅ Apollo/OpenAI are connectors/ (external integrations)
  - ✅ Caching logic in DAO (not in utility)
  - ✅ Rate limiting checked in utility (before calling connectors)

  This follows the exact pattern DataLinx uses for external API integrations with caching and fallbacks!er