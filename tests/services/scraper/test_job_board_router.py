"""
Unit tests for job_board_router.py

Tests:
- detect_job_board: URL parsing and job board detection
- build_job_board_url: Canonical URL generation
"""

import pytest

from core.job_fetching import detect_job_board, build_job_board_url


class TestDetectJobBoard:
    """Test job board detection from URLs."""

    # Ashby URLs
    def test_detect_ashby_standard(self):
        """Standard Ashby URL is detected."""
        job_board, slug = detect_job_board("https://jobs.ashbyhq.com/stripe")
        assert job_board == "ashby"
        assert slug == "stripe"

    def test_detect_ashby_with_path(self):
        """Ashby URL with additional path segments."""
        job_board, slug = detect_job_board("https://jobs.ashbyhq.com/ramp/jobs")
        assert job_board == "ashby"
        assert slug == "ramp"

    def test_detect_ashby_with_query(self):
        """Ashby URL with query parameters."""
        job_board, slug = detect_job_board("https://jobs.ashbyhq.com/company?location=remote")
        assert job_board == "ashby"
        assert slug == "company"

    # Lever URLs
    def test_detect_lever_standard(self):
        """Standard Lever URL is detected."""
        job_board, slug = detect_job_board("https://jobs.lever.co/notion")
        assert job_board == "lever"
        assert slug == "notion"

    def test_detect_lever_with_job_id(self):
        """Lever URL with job ID path."""
        job_board, slug = detect_job_board("https://jobs.lever.co/prismic/abc123")
        assert job_board == "lever"
        assert slug == "prismic"

    # Greenhouse URLs
    def test_detect_greenhouse_boards_subdomain(self):
        """Greenhouse URL with boards subdomain."""
        job_board, slug = detect_job_board("https://boards.greenhouse.io/figma")
        assert job_board == "greenhouse"
        assert slug == "figma"

    def test_detect_greenhouse_job_boards_subdomain(self):
        """Greenhouse URL with job-boards subdomain."""
        job_board, slug = detect_job_board("https://job-boards.greenhouse.io/olipop")
        assert job_board == "greenhouse"
        assert slug == "olipop"

    def test_detect_greenhouse_with_job_id(self):
        """Greenhouse URL with job ID."""
        job_board, slug = detect_job_board("https://boards.greenhouse.io/company/jobs/123")
        assert job_board == "greenhouse"
        assert slug == "company"

    def test_detect_greenhouse_embed_url(self):
        """Greenhouse embed URL extracts slug from 'for' query param."""
        url = "https://job-boards.greenhouse.io/embed/job_board?for=chronograph&validityToken=abc123"
        job_board, slug = detect_job_board(url)
        assert job_board == "greenhouse"
        assert slug == "chronograph"

    def test_detect_greenhouse_embed_url_without_for_param(self):
        """Greenhouse embed URL without 'for' param returns None."""
        url = "https://job-boards.greenhouse.io/embed/job_board?validityToken=abc123"
        job_board, slug = detect_job_board(url)
        assert job_board is None
        assert slug is None

    # Y Combinator URLs
    def test_detect_yc_standard(self):
        """Standard YC URL is detected."""
        job_board, slug = detect_job_board("https://www.ycombinator.com/companies/agave/jobs")
        assert job_board == "yc"
        assert slug == "agave"

    def test_detect_yc_without_www(self):
        """YC URL without www is detected."""
        job_board, slug = detect_job_board("https://ycombinator.com/companies/kapa-ai/jobs")
        assert job_board == "yc"
        assert slug == "kapa-ai"

    def test_detect_yc_workatastartup(self):
        """workatastartup.com URL is detected as YC."""
        job_board, slug = detect_job_board("https://www.workatastartup.com/companies/sante/jobs")
        assert job_board == "yc"
        assert slug == "sante"

    def test_detect_yc_without_jobs_path(self):
        """YC URL without /jobs suffix still extracts slug."""
        job_board, slug = detect_job_board("https://www.ycombinator.com/companies/agave")
        assert job_board == "yc"
        assert slug == "agave"

    def test_detect_yc_root_not_detected(self):
        """YC root URL is not detected as job board."""
        job_board, slug = detect_job_board("https://www.ycombinator.com/companies")
        assert job_board is None
        assert slug is None

    # Dover URLs
    def test_detect_dover_jobs_url(self):
        """Standard Dover jobs URL is detected."""
        job_board, slug = detect_job_board("https://app.dover.com/jobs/tinyfish")
        assert job_board == "dover"
        assert slug == "tinyfish"

    def test_detect_dover_apply_url(self):
        """Dover apply URL extracts slug correctly."""
        job_board, slug = detect_job_board("https://app.dover.com/apply/tinyfish/abc123")
        assert job_board == "dover"
        assert slug == "tinyfish"

    def test_detect_dover_without_path(self):
        """Dover URL without path returns None."""
        job_board, slug = detect_job_board("https://app.dover.com/")
        assert job_board is None
        assert slug is None

    def test_detect_dover_root_only(self):
        """Dover root URL without jobs/apply path returns None."""
        job_board, slug = detect_job_board("https://app.dover.com/settings")
        assert job_board is None
        assert slug is None

    # Non-job-board URLs
    def test_custom_career_page_not_detected(self):
        """Custom career page is not detected as job board."""
        job_board, slug = detect_job_board("https://stripe.com/jobs")
        assert job_board is None
        assert slug is None

    def test_company_careers_subdomain_not_detected(self):
        """Company careers subdomain is not detected."""
        job_board, slug = detect_job_board("https://careers.google.com")
        assert job_board is None
        assert slug is None

    def test_workday_not_detected(self):
        """Workday URL is not detected (not supported)."""
        job_board, slug = detect_job_board("https://company.wd1.myworkdayjobs.com/careers")
        assert job_board is None
        assert slug is None

    # Edge cases
    def test_empty_url(self):
        """Empty URL returns None."""
        job_board, slug = detect_job_board("")
        assert job_board is None
        assert slug is None

    def test_none_url(self):
        """None URL returns None."""
        job_board, slug = detect_job_board(None)
        assert job_board is None
        assert slug is None

    def test_url_without_path(self):
        """Job board URL without slug returns None."""
        job_board, slug = detect_job_board("https://jobs.ashbyhq.com/")
        assert job_board is None
        assert slug is None

    def test_url_with_trailing_slash(self):
        """URL with trailing slash is handled correctly."""
        job_board, slug = detect_job_board("https://jobs.lever.co/company/")
        assert job_board == "lever"
        assert slug == "company"


class TestBuildJobBoardUrl:
    """Test canonical URL generation."""

    def test_build_ashby_url(self):
        """Builds correct Ashby URL."""
        url = build_job_board_url("ashby", "stripe")
        assert url == "https://jobs.ashbyhq.com/stripe"

    def test_build_lever_url(self):
        """Builds correct Lever URL."""
        url = build_job_board_url("lever", "notion")
        assert url == "https://jobs.lever.co/notion"

    def test_build_greenhouse_url(self):
        """Builds correct Greenhouse URL."""
        url = build_job_board_url("greenhouse", "figma")
        assert url == "https://job-boards.greenhouse.io/figma"

    def test_build_yc_url(self):
        """Builds correct YC URL."""
        url = build_job_board_url("yc", "agave")
        assert url == "https://www.ycombinator.com/companies/agave/jobs"

    def test_build_dover_url(self):
        """Builds correct Dover URL."""
        url = build_job_board_url("dover", "tinyfish")
        assert url == "https://app.dover.com/jobs/tinyfish"

    def test_unknown_job_board_raises(self):
        """Unknown job board type raises ValueError."""
        with pytest.raises(ValueError, match="Unknown job board type"):
            build_job_board_url("workday", "company")


class TestRoundTrip:
    """Test detect -> build round trip."""

    @pytest.mark.parametrize("original_url,expected_canonical", [
        ("https://jobs.ashbyhq.com/ramp", "https://jobs.ashbyhq.com/ramp"),
        ("https://jobs.lever.co/prismic", "https://jobs.lever.co/prismic"),
        ("https://boards.greenhouse.io/olipop", "https://job-boards.greenhouse.io/olipop"),
        ("https://job-boards.greenhouse.io/figma", "https://job-boards.greenhouse.io/figma"),
        # Embed URL normalizes to standard format
        ("https://job-boards.greenhouse.io/embed/job_board?for=chronograph", "https://job-boards.greenhouse.io/chronograph"),
        # YC URLs
        ("https://www.ycombinator.com/companies/agave/jobs", "https://www.ycombinator.com/companies/agave/jobs"),
        ("https://ycombinator.com/companies/kapa-ai/jobs", "https://www.ycombinator.com/companies/kapa-ai/jobs"),
        # Dover URLs
        ("https://app.dover.com/jobs/tinyfish", "https://app.dover.com/jobs/tinyfish"),
        ("https://app.dover.com/apply/tinyfish/job123", "https://app.dover.com/jobs/tinyfish"),
    ])
    def test_detect_then_build_produces_canonical(self, original_url, expected_canonical):
        """Detecting then building produces canonical URL."""
        job_board, slug = detect_job_board(original_url)
        assert job_board is not None
        canonical = build_job_board_url(job_board, slug)
        assert canonical == expected_canonical
