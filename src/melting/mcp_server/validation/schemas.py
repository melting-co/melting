"""Schema definitions for structured reports and reviews."""

CULTURE_REVIEW_SCHEMA = {
    "required": ["vibe_tags", "summary", "pros", "cons", "confidence_score"],
    "optional": ["sources_used", "source_urls"],
    "field_types": {
        "vibe_tags": list,
        "summary": str,
        "pros": list,
        "cons": list,
        "confidence_score": (int, float),
        "sources_used": list,
        "source_urls": list,
    },
}

RESEARCH_REPORT_SCHEMA = {
    "required": ["executive_summary"],
    "optional": [
        "key_facts",
        "leadership",
        "products_technology",
        "funding_investors",
        "customers_use_cases",
        "market_competition",
        "culture",
        "strategic_outlook",
        "sources",
    ],
    "field_types": {
        "executive_summary": str,
        "sources": list,
        "key_facts": dict,
    },
}
