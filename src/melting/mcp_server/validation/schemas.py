"""Schema definitions for structured reports."""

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
