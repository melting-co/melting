"""Tests for ATS job normalization functions."""

import pytest

from ats import ashby, dover, greenhouse, lever, yc


class TestAshbyNormalize:
    def test_basic_job(self):
        jobs = [{"title": "Engineer", "id": "abc", "hostedUrl": "https://jobs.ashbyhq.com/co/abc", "department": "Eng", "employmentType": "FULL_TIME"}]
        result = ashby.normalize(jobs, "co")
        assert len(result) == 1
        assert result[0]["title"] == "Engineer"
        assert result[0]["application_url"] == "https://jobs.ashbyhq.com/co/abc"
        assert result[0]["department"] == "Eng"
        assert result[0]["employment_type"] == "FULL_TIME"

    def test_location_as_dict(self):
        jobs = [{"title": "PM", "id": "x", "hostedUrl": None, "location": {"name": "NYC"}}]
        result = ashby.normalize(jobs, "co")
        assert result[0]["location"] == "NYC"
        assert result[0]["application_url"] == "https://jobs.ashbyhq.com/co/x"

    def test_location_as_string(self):
        jobs = [{"title": "PM", "id": "x", "hostedUrl": "https://url", "location": "Remote"}]
        result = ashby.normalize(jobs, "co")
        assert result[0]["location"] == "Remote"

    def test_empty_list(self):
        assert ashby.normalize([], "co") == []


class TestGreenhouseNormalize:
    def test_basic_job(self):
        jobs = [{"title": "Designer", "absolute_url": "https://url", "location": {"name": "SF"}}]
        result = greenhouse.normalize(jobs, "co")
        assert len(result) == 1
        assert result[0]["title"] == "Designer"
        assert result[0]["application_url"] == "https://url"
        assert result[0]["location"] == "SF"

    def test_null_location(self):
        jobs = [{"title": "Designer", "absolute_url": "https://url", "location": None}]
        result = greenhouse.normalize(jobs, "co")
        assert result[0]["location"] is None

    def test_empty_list(self):
        assert greenhouse.normalize([], "co") == []


class TestLeverNormalize:
    def test_basic_job(self):
        jobs = [{"title": "Backend", "absolute_url": "https://url", "location": "NYC", "department": "Eng", "employment_type": "Full-time", "workplace_type": "Remote"}]
        result = lever.normalize(jobs, "co")
        assert len(result) == 1
        assert result[0]["title"] == "Backend"
        assert result[0]["remote_status"] == "Remote"

    def test_empty_list(self):
        assert lever.normalize([], "co") == []


class TestYCNormalize:
    def test_basic_job(self):
        jobs = [{"title": "Eng", "url": "/companies/co/jobs/123", "location": "SF", "prettyRole": "Engineering", "type": "Full-time"}]
        result = yc.normalize(jobs, "co")
        assert len(result) == 1
        assert result[0]["title"] == "Eng"
        assert result[0]["application_url"] == "https://www.ycombinator.com/companies/co/jobs/123"
        assert result[0]["department"] == "Engineering"

    def test_metadata_extracted(self):
        jobs = [{"title": "Eng", "url": "/jobs/1", "salaryRange": "$100k-150k", "visa": "Yes", "skills": ["Python"]}]
        result = yc.normalize(jobs, "co")
        assert result[0]["scraper_metadata"]["salary_range"] == "$100k-150k"
        assert result[0]["scraper_metadata"]["visa_sponsorship"] == "Yes"
        assert result[0]["scraper_metadata"]["skills"] == ["Python"]

    def test_no_metadata_when_empty(self):
        jobs = [{"title": "Eng", "url": "/jobs/1"}]
        result = yc.normalize(jobs, "co")
        assert result[0]["scraper_metadata"] is None

    def test_empty_list(self):
        assert yc.normalize([], "co") == []


class TestDoverNormalize:
    def test_basic_job(self):
        jobs = [{"title": "Eng", "id": "abc", "department": "Engineering", "locations": [{"name": "NYC", "location_type": "IN_OFFICE"}]}]
        result = dover.normalize(jobs, "co")
        assert len(result) == 1
        assert result[0]["title"] == "Eng"
        assert result[0]["application_url"] == "https://app.dover.com/apply/co/abc/"
        assert result[0]["location"] == "NYC"
        assert result[0]["remote_status"] == "On-site"

    def test_remote_job(self):
        jobs = [{"title": "Eng", "id": "abc", "locations": [{"name": "US", "location_type": "REMOTE"}]}]
        result = dover.normalize(jobs, "co")
        assert result[0]["location"] == "Remote"
        assert result[0]["remote_status"] == "Remote"

    def test_hybrid_job(self):
        jobs = [{"title": "Eng", "id": "abc", "locations": [{"name": "NYC", "location_type": "HYBRID"}]}]
        result = dover.normalize(jobs, "co")
        assert result[0]["remote_status"] == "Hybrid"

    def test_no_locations(self):
        jobs = [{"title": "Eng", "id": "abc", "locations": None}]
        result = dover.normalize(jobs, "co")
        assert result[0]["location"] is None
        assert result[0]["remote_status"] is None

    def test_empty_list(self):
        assert dover.normalize([], "co") == []
