"""Module tests for MatchingManager"""
import pytest
from melting.core.matching.matching_manager import MatchingManager
from melting.core.matching.models import ContactMatch, JobMatch, CompanyMatch


class TestMatchingManagerScoreContact:
    """Test score_contact functionality"""

    def test_score_contact_returns_contact_match(self):
        """Test scoring a contact returns a ContactMatch with zero scores (stub)"""
        manager = MatchingManager()
        user = {"id": "user-123", "name": "Test User"}
        contact = {"id": "contact-456", "name": "Test Contact", "title": "Recruiter"}

        result = manager.score_contact(user, contact)

        assert isinstance(result, ContactMatch)
        assert result.total == 0.0
        assert result.role_score == 0.0
        assert result.background_score == 0.0
        assert result.relationship_score == 0.0

    def test_score_contact_with_context(self):
        """Test scoring with optional context"""
        manager = MatchingManager()
        user = {"id": "user-123"}
        contact = {"id": "contact-456"}
        context = {"company_id": "company-789"}

        result = manager.score_contact(user, contact, context)

        # Stub returns zero scores regardless of context
        assert result.total == 0.0


class TestMatchingManagerScoreContacts:
    """Test score_contacts functionality (batch scoring)"""

    def test_score_contacts_returns_list_with_scores(self):
        """Test batch scoring adds match_score and match_breakdown to contacts"""
        manager = MatchingManager()
        user = {"id": "user-123"}
        contacts = [
            {"id": "contact-1", "name": "Alice", "title": "Recruiter"},
            {"id": "contact-2", "name": "Bob", "title": "Engineer"},
        ]

        result = manager.score_contacts(user, contacts)

        assert len(result) == 2
        for contact in result:
            assert "match_score" in contact
            assert contact["match_score"] == 0.0
            assert "match_breakdown" in contact
            assert contact["match_breakdown"]["role"] == 0.0
            assert contact["match_breakdown"]["background"] == 0.0
            assert contact["match_breakdown"]["relationship"] == 0.0

    def test_score_contacts_preserves_original_fields(self):
        """Test that original contact fields are preserved"""
        manager = MatchingManager()
        user = {"id": "user-123"}
        contacts = [{"id": "contact-1", "name": "Alice", "custom_field": "value"}]

        result = manager.score_contacts(user, contacts)

        assert result[0]["id"] == "contact-1"
        assert result[0]["name"] == "Alice"
        assert result[0]["custom_field"] == "value"

    def test_score_contacts_empty_list(self):
        """Test scoring an empty list returns empty list"""
        manager = MatchingManager()
        user = {"id": "user-123"}

        result = manager.score_contacts(user, [])

        assert result == []


class TestMatchingManagerScoreJob:
    """Test score_job functionality"""

    def test_score_job_returns_job_match(self):
        """Test scoring a job returns a JobMatch with zero scores (stub)"""
        manager = MatchingManager()
        user = {"id": "user-123", "skills": ["Python", "FastAPI"]}
        job = {"id": "job-456", "title": "Software Engineer", "location": "Remote"}

        result = manager.score_job(user, job)

        assert isinstance(result, JobMatch)
        assert result.total == 0.0
        assert result.role_score == 0.0
        assert result.location_score == 0.0
        assert result.skills_score == 0.0
        assert result.salary_score == 0.0


class TestMatchingManagerScoreJobs:
    """Test score_jobs functionality (batch scoring)"""

    def test_score_jobs_returns_list_with_scores(self):
        """Test batch scoring adds match_score and match_breakdown to jobs"""
        manager = MatchingManager()
        user = {"id": "user-123"}
        jobs = [
            {"id": "job-1", "title": "Engineer"},
            {"id": "job-2", "title": "Manager"},
        ]

        result = manager.score_jobs(user, jobs)

        assert len(result) == 2
        for job in result:
            assert "match_score" in job
            assert job["match_score"] == 0.0
            assert "match_breakdown" in job
            assert job["match_breakdown"]["role"] == 0.0
            assert job["match_breakdown"]["location"] == 0.0
            assert job["match_breakdown"]["skills"] == 0.0
            assert job["match_breakdown"]["salary"] == 0.0

    def test_score_jobs_empty_list(self):
        """Test scoring an empty list returns empty list"""
        manager = MatchingManager()
        user = {"id": "user-123"}

        result = manager.score_jobs(user, [])

        assert result == []


class TestMatchingManagerScoreCompany:
    """Test score_company functionality"""

    def test_score_company_returns_company_match(self):
        """Test scoring a company returns a CompanyMatch with zero scores (stub)"""
        manager = MatchingManager()
        user = {"id": "user-123"}
        company = {"id": "company-456", "name": "Acme Corp", "industry": "Technology"}

        result = manager.score_company(user, company)

        assert isinstance(result, CompanyMatch)
        assert result.total == 0.0
        assert result.industry_score == 0.0
        assert result.size_score == 0.0
        assert result.location_score == 0.0
        assert result.tech_score == 0.0


class TestMatchingManagerScoreCompanies:
    """Test score_companies functionality (batch scoring)"""

    def test_score_companies_returns_list_with_scores(self):
        """Test batch scoring adds match_score and match_breakdown to companies"""
        manager = MatchingManager()
        user = {"id": "user-123"}
        companies = [
            {"id": "company-1", "name": "Acme"},
            {"id": "company-2", "name": "Globex"},
        ]

        result = manager.score_companies(user, companies)

        assert len(result) == 2
        for company in result:
            assert "match_score" in company
            assert company["match_score"] == 0.0
            assert "match_breakdown" in company
            assert company["match_breakdown"]["industry"] == 0.0
            assert company["match_breakdown"]["size"] == 0.0
            assert company["match_breakdown"]["location"] == 0.0
            assert company["match_breakdown"]["tech"] == 0.0

    def test_score_companies_empty_list(self):
        """Test scoring an empty list returns empty list"""
        manager = MatchingManager()
        user = {"id": "user-123"}

        result = manager.score_companies(user, [])

        assert result == []
