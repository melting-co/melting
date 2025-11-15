"""
Test script for job board discovery utility.

Tests pattern matching with known companies.
"""
import asyncio
from melting.core.common.job_board_discovery import discover_job_boards, _generate_company_slugs


async def test_slug_generation():
    """Test company slug generation"""
    print("\n=== Testing Slug Generation ===\n")

    test_cases = [
        "CircleSo",
        "Circle So",
        "LilaSciences",
        "Lila Sciences",
        "Gensyn",
        "OpenAI",
        "Anthropic"
    ]

    for company_name in test_cases:
        slugs = _generate_company_slugs(company_name)
        print(f"{company_name:20} -> {slugs}")


async def test_discovery():
    """Test job board discovery with known companies"""
    print("\n=== Testing Job Board Discovery ===\n")

    # Known companies with Greenhouse boards
    test_companies = [
        ("CircleSo", None),
        ("Gensyn", None),
        ("LilaSciences", None),
        ("Anthropic", "anthropic.com"),
    ]

    for company_name, website in test_companies:
        print(f"\n--- Testing: {company_name} ---")

        # Try pattern matching only first
        result = await discover_job_boards(
            company_name=company_name,
            company_website=website,
            use_openai_fallback=False  # Test pattern matching only
        )

        print(f"Source: {result['source']}")
        print(f"OpenAI used: {result['api_calls_made']['openai']}")
        print(f"URLs found:")
        for key, value in result['urls'].items():
            if value:
                print(f"  {key}: {value}")

        if not any(result['urls'].values()):
            print("  (none found via pattern matching)")


async def main():
    await test_slug_generation()
    await test_discovery()


if __name__ == "__main__":
    asyncio.run(main())
