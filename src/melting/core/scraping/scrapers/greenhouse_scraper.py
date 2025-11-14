"""
Greenhouse ATS scraper
"""
from typing import List, Dict, Any
from urllib.parse import urljoin
from bs4 import BeautifulSoup, Tag

from melting.core.scraping.scrapers.base_scraper import BaseScraper


class GreenhouseScraper(BaseScraper):
    """
    Scraper for Greenhouse ATS career pages

    Handles URLs like:
    - https://boards.greenhouse.io/company_name
    - https://boards.greenhouse.io/company_name/jobs/12345
    """

    def can_handle(self, url: str) -> bool:
        """Check if URL is a Greenhouse career page"""
        return 'boards.greenhouse.io' in url.lower()

    async def _parse_jobs(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """Parse jobs from Greenhouse HTML"""
        jobs = []

        # Greenhouse typically uses <div class="opening"> for job listings
        job_elements = soup.find_all('div', class_='opening')

        for job_elem in job_elements:
            job_data = self._extract_job_data(job_elem, base_url)
            if job_data:
                jobs.append(job_data)

        return jobs

    def _extract_job_data(self, job_elem: Tag, base_url: str) -> Dict[str, Any]:
        """Extract job data from a single job element"""
        # Find the job title link (usually the first <a> tag)
        title_link = job_elem.find('a')
        if not title_link:
            return None

        title = title_link.get_text(strip=True)
        relative_url = title_link.get('href', '')
        application_url = urljoin(base_url, relative_url)

        # Try to extract location (common patterns)
        location = None
        location_elem = job_elem.find('span', class_='location')
        if not location_elem:
            location_elem = job_elem.find('div', class_='location')
        if location_elem:
            location = location_elem.get_text(strip=True)

        return {
            'title': title,
            'location': location,
            'application_url': application_url,
            'scraper_metadata': {
                'ats_type': 'greenhouse'
            }
        }
