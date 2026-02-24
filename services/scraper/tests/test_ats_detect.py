"""Tests for ATS URL detection functions."""

import pytest

from ats import ashby, dover, greenhouse, lever, yc
from ats.registry import detect


class TestAshbyDetect:
    def test_standard_url(self):
        match = ashby.detect("https://jobs.ashbyhq.com/ditto")
        assert match is not None
        assert match.ats_type == "ashby"
        assert match.slug == "ditto"
        assert match.url == "https://jobs.ashbyhq.com/ditto"

    def test_url_with_job_path(self):
        match = ashby.detect("https://jobs.ashbyhq.com/ditto/abc-123")
        assert match is not None
        assert match.slug == "ditto"

    def test_no_slug(self):
        assert ashby.detect("https://jobs.ashbyhq.com/") is None

    def test_non_ashby_url(self):
        assert ashby.detect("https://example.com/jobs") is None

    def test_empty_url(self):
        assert ashby.detect("") is None

    def test_none_url(self):
        assert ashby.detect(None) is None


class TestGreenhouseDetect:
    def test_job_boards_url(self):
        match = greenhouse.detect("https://job-boards.greenhouse.io/circleso")
        assert match is not None
        assert match.ats_type == "greenhouse"
        assert match.slug == "circleso"
        assert match.url == "https://job-boards.greenhouse.io/circleso"

    def test_boards_url(self):
        match = greenhouse.detect("https://boards.greenhouse.io/figma")
        assert match is not None
        assert match.slug == "figma"

    def test_embed_url(self):
        match = greenhouse.detect(
            "https://job-boards.greenhouse.io/embed/job_board?for=chronograph"
        )
        assert match is not None
        assert match.slug == "chronograph"

    def test_embed_url_missing_for_param(self):
        assert greenhouse.detect("https://job-boards.greenhouse.io/embed/job_board") is None

    def test_no_slug(self):
        assert greenhouse.detect("https://boards.greenhouse.io/") is None

    def test_non_greenhouse_url(self):
        assert greenhouse.detect("https://example.com/jobs") is None


class TestLeverDetect:
    def test_standard_url(self):
        match = lever.detect("https://jobs.lever.co/duffel")
        assert match is not None
        assert match.ats_type == "lever"
        assert match.slug == "duffel"
        assert match.url == "https://jobs.lever.co/duffel"

    def test_url_with_job_path(self):
        match = lever.detect("https://jobs.lever.co/duffel/abc-123")
        assert match is not None
        assert match.slug == "duffel"

    def test_no_slug(self):
        assert lever.detect("https://jobs.lever.co/") is None

    def test_non_lever_url(self):
        assert lever.detect("https://example.com/jobs") is None


class TestDoverDetect:
    def test_jobs_url(self):
        match = dover.detect("https://app.dover.com/jobs/tinyfish")
        assert match is not None
        assert match.ats_type == "dover"
        assert match.slug == "tinyfish"
        assert match.url == "https://app.dover.com/jobs/tinyfish"

    def test_apply_url(self):
        match = dover.detect("https://app.dover.com/apply/tinyfish/abc-123")
        assert match is not None
        assert match.slug == "tinyfish"

    def test_root_url(self):
        assert dover.detect("https://app.dover.com/") is None

    def test_non_dover_url(self):
        assert dover.detect("https://example.com/jobs") is None


class TestYCDetect:
    def test_standard_url(self):
        match = yc.detect("https://www.ycombinator.com/companies/agave/jobs")
        assert match is not None
        assert match.ats_type == "yc"
        assert match.slug == "agave"
        assert match.url == "https://www.ycombinator.com/companies/agave/jobs"

    def test_workatastartup_url(self):
        match = yc.detect("https://www.workatastartup.com/companies/agave/jobs")
        assert match is not None
        assert match.slug == "agave"

    def test_no_companies_path(self):
        assert yc.detect("https://www.ycombinator.com/about") is None

    def test_no_slug(self):
        assert yc.detect("https://www.ycombinator.com/companies") is None

    def test_non_yc_url(self):
        assert yc.detect("https://example.com/jobs") is None


class TestRegistryDetect:
    """Test that registry.detect() routes to the correct ATS module."""

    def test_ashby_url(self):
        match = detect("https://jobs.ashbyhq.com/stripe")
        assert match is not None
        assert match.ats_type == "ashby"

    def test_greenhouse_url(self):
        match = detect("https://job-boards.greenhouse.io/figma")
        assert match is not None
        assert match.ats_type == "greenhouse"

    def test_lever_url(self):
        match = detect("https://jobs.lever.co/notion")
        assert match is not None
        assert match.ats_type == "lever"

    def test_yc_url(self):
        match = detect("https://www.ycombinator.com/companies/agave/jobs")
        assert match is not None
        assert match.ats_type == "yc"

    def test_dover_url(self):
        match = detect("https://app.dover.com/jobs/tinyfish")
        assert match is not None
        assert match.ats_type == "dover"

    def test_custom_career_page(self):
        assert detect("https://stripe.com/jobs") is None

    def test_empty_url(self):
        assert detect("") is None
