"""
Domain Finder Utility

Finds company domains using multi-tier strategy:
1. Check database cache
2. Try Apollo.io API (primary)
3. Fallback to OpenAI inference with web search
4. Cache successful results

This is a UTILITY (not a manager) because it's a helper function
used by company_manager, not a business logic orchestrator itself.
"""
from typing import Any, Dict

from melting.connectors.apollo_client import apollo_client
from melting.connectors.openai_client import openai_client
from melting.core.dao.companies_dao import companies_dao
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger


async def find_domain(
    company_name: str,
    force_refresh: bool = False
) -> Dict[str, Any]:
    """
    Find company domain using tiered strategy with caching.

    Strategy:
    1. Check database cache (unless force_refresh=True)
    2. Try Apollo.io API (authoritative source)
    3. Fallback to OpenAI inference with web search
    4. Cache successful results

    Args:
        company_name: Company name to find domain for
        force_refresh: Skip cache and force fresh API lookup

    Returns:
        {
            "domain": "stripe.com",
            "source": "cache|apollo|openai",
            "api_calls_made": {
                "apollo": True/False,
                "openai": True/False
            },
            "confidence": "high|medium"
        }

    Raises:
        ValidationException: If company_name is invalid or all methods fail to find domain
    """
    # Validate input
    if not company_name or not company_name.strip():
        raise ValidationException("Company name cannot be empty")

    if len(company_name) > 500:
        raise ValidationException("Company name too long (max 500 characters)")

    # Normalize company name
    company_name = company_name.strip()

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
        if cached and cached.domain:
            app_logger.info(f"Domain found in cache for {company_name}: {cached.domain}")
            result["domain"] = cached.domain
            result["source"] = "cache"
            result["confidence"] = "high"  # Cached from previous successful lookup
            return result

    # Step 2: Try Apollo.io (primary source)
    try:
        apollo_data = await apollo_client.search_company(company_name)
        result["api_calls_made"]["apollo"] = True

        if apollo_data and apollo_data.get("domain"):
            domain = apollo_data["domain"]
            app_logger.info(f"Apollo found domain for {company_name}: {domain}")

            result["domain"] = domain
            result["source"] = "apollo"
            result["confidence"] = "high"

            # Cache the result
            await companies_dao.upsert_domain(company_name, domain, "apollo")

            return result

    except Exception as e:
        app_logger.error(f"Apollo search failed for {company_name}: {e}")
        # Continue to fallback

    # Step 3: Fallback to OpenAI inference with web search
    try:
        inferred_domain = await openai_client.infer_domain(company_name)
        result["api_calls_made"]["openai"] = True

        if inferred_domain:
            app_logger.info(f"OpenAI inferred domain for {company_name}: {inferred_domain}")

            result["domain"] = inferred_domain
            result["source"] = "openai"
            result["confidence"] = "medium"  # LLM inference is less reliable

            # Cache the result
            await companies_dao.upsert_domain(company_name, inferred_domain, "openai")

            return result

    except Exception as e:
        app_logger.error(f"OpenAI inference failed for {company_name}: {e}")

    # Step 4: All methods failed
    app_logger.warning(f"Could not find domain for {company_name} using any method")

    # Build helpful error message based on which APIs were tried
    attempted_methods = []
    if result["api_calls_made"]["apollo"]:
        attempted_methods.append("Apollo.io")
    if result["api_calls_made"]["openai"]:
        attempted_methods.append("OpenAI")

    methods_str = " and ".join(attempted_methods) if attempted_methods else "available methods"

    raise ValidationException(
        f"Could not find domain for company '{company_name}' using {methods_str}. "
        f"Please provide the company website URL manually or verify the company name is correct."
    )
