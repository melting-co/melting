"""Unit tests for DigestManager matching logic."""

import pytest
from melting.core.digest_manager import DigestManager


@pytest.mark.unit
class TestMatchCompanies:
    def setup_method(self):
        self.manager = DigestManager()

    def test_empty_profile_returns_first_five(self):
        companies = [{"name": f"Company {i}", "industry": "Tech"} for i in range(10)]
        result = self.manager._match_companies(companies, {})
        assert len(result) == 5

    def test_empty_profile_none_returns_first_five(self):
        companies = [{"name": f"Company {i}", "industry": "Tech"} for i in range(10)]
        result = self.manager._match_companies(companies, None)
        assert len(result) == 5

    def test_industry_match_ranks_higher(self):
        companies = [
            {"name": "NoMatch Corp", "industry": "Healthcare", "signal_count": 1, "hiring_count": 0, "funding_count": 0},
            {"name": "Match Corp", "industry": "SaaS", "signal_count": 1, "hiring_count": 0, "funding_count": 0},
        ]
        profile = {"industries": ["SaaS"], "target_roles": [], "locations": [], "company_stages": []}
        result = self.manager._match_companies(companies, profile)
        assert result[0]["name"] == "Match Corp"
        assert "Matches your target industry: SaaS" in result[0]["match_reasons"]

    def test_hiring_boosts_score(self):
        companies = [
            {"name": "Not Hiring", "industry": "Tech", "signal_count": 1, "hiring_count": 0, "funding_count": 0},
            {"name": "Is Hiring", "industry": "Tech", "signal_count": 1, "hiring_count": 5, "funding_count": 0},
        ]
        profile = {"industries": ["Tech"], "target_roles": [], "locations": [], "company_stages": []}
        result = self.manager._match_companies(companies, profile)
        assert result[0]["name"] == "Is Hiring"

    def test_funding_boosts_score(self):
        companies = [
            {"name": "No Funding", "industry": "Tech", "signal_count": 1, "hiring_count": 0, "funding_count": 0},
            {"name": "Just Funded", "industry": "Tech", "signal_count": 1, "hiring_count": 0, "funding_count": 2},
        ]
        profile = {"industries": ["Tech"], "target_roles": [], "locations": [], "company_stages": []}
        result = self.manager._match_companies(companies, profile)
        assert result[0]["name"] == "Just Funded"

    def test_empty_companies_returns_empty(self):
        result = self.manager._match_companies([], {"industries": ["Tech"]})
        assert result == []

    def test_fewer_than_five_returns_all(self):
        companies = [{"name": "Only One", "industry": "Tech", "signal_count": 1, "hiring_count": 0, "funding_count": 0}]
        result = self.manager._match_companies(companies, {"industries": ["Tech"]})
        assert len(result) == 1


@pytest.mark.unit
class TestMatchJobs:
    def setup_method(self):
        self.manager = DigestManager()

    def test_empty_profile_returns_first_three(self):
        jobs = [{"title": f"Job {i}"} for i in range(10)]
        result = self.manager._match_jobs(jobs, {})
        assert len(result) == 3

    def test_empty_profile_none_returns_first_three(self):
        jobs = [{"title": f"Job {i}"} for i in range(10)]
        result = self.manager._match_jobs(jobs, None)
        assert len(result) == 3

    def test_title_match_ranks_higher(self):
        jobs = [
            {"title": "Marketing Manager", "description": "", "location": "", "remote_policy": ""},
            {"title": "Software Engineer", "description": "", "location": "", "remote_policy": ""},
        ]
        profile = {"target_roles": ["Software Engineer"], "top_skills": [], "locations": [], "remote_preference": ""}
        result = self.manager._match_jobs(jobs, profile)
        assert result[0]["title"] == "Software Engineer"
        assert any("Matches target role" in r for r in result[0]["match_reasons"])

    def test_skill_overlap_boosts_score(self):
        jobs = [
            {"title": "Engineer", "description": "Must know Java and SQL", "location": "", "remote_policy": ""},
            {"title": "Engineer", "description": "Must know Python and React", "location": "", "remote_policy": ""},
        ]
        profile = {"target_roles": [], "top_skills": ["Python", "React"], "locations": [], "remote_preference": ""}
        result = self.manager._match_jobs(jobs, profile)
        assert result[0]["description"] == "Must know Python and React"

    def test_remote_preference_match(self):
        jobs = [
            {"title": "Engineer", "description": "", "location": "NYC", "remote_policy": "onsite"},
            {"title": "Engineer", "description": "", "location": "Remote", "remote_policy": "remote"},
        ]
        profile = {"target_roles": [], "top_skills": [], "locations": [], "remote_preference": "remote"}
        result = self.manager._match_jobs(jobs, profile)
        assert result[0]["remote_policy"] == "remote"

    def test_location_match(self):
        jobs = [
            {"title": "Engineer", "description": "", "location": "Chicago, IL", "remote_policy": "onsite"},
            {"title": "Engineer", "description": "", "location": "San Francisco, CA", "remote_policy": "onsite"},
        ]
        profile = {"target_roles": [], "top_skills": [], "locations": ["San Francisco"], "remote_preference": ""}
        result = self.manager._match_jobs(jobs, profile)
        assert "San Francisco" in result[0]["location"]

    def test_empty_jobs_returns_empty(self):
        result = self.manager._match_jobs([], {"target_roles": ["Engineer"]})
        assert result == []

    def test_fewer_than_three_returns_all(self):
        jobs = [{"title": "Only One", "description": "", "location": "", "remote_policy": ""}]
        result = self.manager._match_jobs(jobs, {"target_roles": ["Only One"]})
        assert len(result) == 1
