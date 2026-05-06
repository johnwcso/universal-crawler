"""Scraper for QS World University Rankings (via hidden API endpoint)."""

import logging
import re
from pathlib import Path

from scrapers.base import BaseScraper, ScraperConfig

logger = logging.getLogger("universal-crawler.scrapers.qs")

QS_API = "https://www.topuniversities.com/rankings/endpoint"


class QSScraper(BaseScraper):
    name = "qs"

    def __init__(self, config: ScraperConfig | None = None, max_pages: int = 0):
        super().__init__(config)
        self.max_pages = max_pages

    @staticmethod
    def clean_html(raw: str) -> str:
        if not raw:
            return "N/A"
        return re.sub(r'<[^>]+>', '', str(raw)).strip()

    def scrape_subject(self, subject: str = "computer-science-information-systems", year: str = "2025") -> list[dict]:
        logger.info("QS %s rankings (year=%s)...", subject, year)
        all_schools = []
        page = 0

        while True:
            params = {
                "ranking_type": "subject",
                "subject": subject,
                "year": year,
                "page": page,
            }
            resp = self.request(QS_API, params=params)
            if not resp:
                logger.error("QS API failed at page %d", page)
                break

            try:
                data = resp.json()
            except Exception:
                logger.error("QS API returned non-JSON at page %d", page)
                break

            items = data.get("data", [])
            if not items:
                break

            for school in items:
                all_schools.append({
                    "source": "QS",
                    "subject": subject.replace("-", " ").title(),
                    "name": self.clean_html(school.get("title", "")),
                    "rank": self.clean_html(school.get("rank_display", "N/A")),
                    "country": school.get("country", "N/A"),
                    "year": year,
                })

            page += 1
            self.delay()
            logger.info("  QS page %d: fetched %d schools (total: %d)", page, len(items), len(all_schools))

            if self.max_pages and page >= self.max_pages:
                break

        logger.info("QS total: %d schools for %s", len(all_schools), subject)
        return all_schools

    def scrape_global(self, year: str = "2025") -> list[dict]:
        logger.info("QS Global rankings (year=%s)...", year)
        all_schools = []
        page = 0

        while True:
            params = {
                "ranking_type": "global",
                "year": year,
                "page": page,
            }
            resp = self.request(QS_API, params=params)
            if not resp:
                break

            items = resp.json().get("data", [])
            if not items:
                break

            for school in items:
                all_schools.append({
                    "source": "QS",
                    "subject": "global",
                    "name": self.clean_html(school.get("title", "")),
                    "rank": self.clean_html(school.get("rank_display", "N/A")),
                    "country": school.get("country", "N/A"),
                    "year": year,
                })

            page += 1
            self.delay()

            if self.max_pages and page >= self.max_pages:
                break

        logger.info("QS Global total: %d schools", len(all_schools))
        return all_schools

    def scrape(self, subjects: list[str] | None = None, year: str = "2025") -> dict:
        if subjects is None:
            subjects = ["computer-science-information-systems"]

        all_data = []
        for subject in subjects:
            data = self.scrape_subject(subject, year)
            all_data.extend(data)

        json_path = self.save_json(all_data, f"qs_rankings_{year}.json")
        csv_path = self.save_csv(all_data, f"qs_rankings_{year}.csv")
        return {"json": str(json_path), "csv": str(csv_path), "count": len(all_data)}
