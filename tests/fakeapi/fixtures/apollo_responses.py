"""
Sample Apollo API responses for testing.

These match the actual Apollo API response structure.
"""

COMPANY_SEARCH_RESPONSE = {
    "organizations": [
        {
            "id": "5f5e2b3b4f6c7d8e9a0b1c2d",
            "name": "Acme Corp",
            "domain": "acme.com",
            "primary_domain": "acme.com",
            "website_url": "https://www.acme.com",
            "linkedin_url": "https://www.linkedin.com/company/acme",
            "estimated_num_employees": 500,
            "industry": "Software",
            "keywords": ["saas", "enterprise"],
            "city": "San Francisco",
            "state": "California",
            "country": "United States",
            "logo_url": "https://www.acme.com/logo.png",
        }
    ],
    "pagination": {
        "page": 1,
        "per_page": 10,
        "total_entries": 1,
        "total_pages": 1,
    },
}

ORGANIZATION_ENRICH_RESPONSE = {
    "organization": {
        "id": "5f5e2b3b4f6c7d8e9a0b1c2d",
        "name": "Acme Corp",
        "domain": "acme.com",
        "website_url": "https://www.acme.com",
        "linkedin_url": "https://www.linkedin.com/company/acme",
        "twitter_url": "https://twitter.com/acme",
        "facebook_url": "https://facebook.com/acme",
        "estimated_num_employees": 500,
        "industry": "Software",
        "keywords": ["saas", "enterprise", "b2b"],
        "city": "San Francisco",
        "state": "California",
        "country": "United States",
        "street_address": "123 Market St",
        "postal_code": "94105",
        "founded_year": 2015,
        "annual_revenue": 50000000,
        "total_funding": 25000000,
        "latest_funding_round_date": "2023-01-15",
        "latest_funding_stage": "Series B",
        "phone": "+1-415-555-0100",
        "technologies": ["python", "react", "aws"],
        "short_description": "Acme Corp builds enterprise software.",
    }
}

PEOPLE_SEARCH_RESPONSE = {
    "people": [
        {
            "id": "6a7b8c9d0e1f2a3b4c5d6e7f",
            "first_name": "Jane",
            "last_name": "Smith",
            "name": "Jane Smith",
            "title": "VP of Engineering",
            "email": "jane.smith@acme.com",
            "email_status": "verified",
            "linkedin_url": "https://www.linkedin.com/in/janesmith",
            "city": "San Francisco",
            "state": "California",
            "country": "United States",
            "organization": {
                "id": "5f5e2b3b4f6c7d8e9a0b1c2d",
                "name": "Acme Corp",
                "domain": "acme.com",
            },
        }
    ],
    "pagination": {
        "page": 1,
        "per_page": 10,
        "total_entries": 1,
        "total_pages": 1,
    },
}

PERSON_MATCH_RESPONSE = {
    "person": {
        "id": "6a7b8c9d0e1f2a3b4c5d6e7f",
        "first_name": "Jane",
        "last_name": "Smith",
        "name": "Jane Smith",
        "title": "VP of Engineering",
        "email": "jane.smith@acme.com",
        "email_status": "verified",
        "linkedin_url": "https://www.linkedin.com/in/janesmith",
        "phone_numbers": [{"raw_number": "+1-415-555-0101"}],
        "organization": {
            "id": "5f5e2b3b4f6c7d8e9a0b1c2d",
            "name": "Acme Corp",
            "domain": "acme.com",
        },
    }
}
