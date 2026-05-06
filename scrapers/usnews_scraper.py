"""Scraper for US News Best Colleges rankings."""

import logging

from scrapers.base import BaseScraper, ScraperConfig

logger = logging.getLogger("universal-crawler.scrapers.usnews")

USNEWS_API = "https://www.usnews.com/best-colleges/api/search"


class USNewsScraper(BaseScraper):
    name = "usnews"

    def __init__(self, config: ScraperConfig | None = None, max_pages: int = 0):
        super().__init__(config)
        self.max_pages = max_pages

    def scrape(self, school_type: str = "national-universities") -> dict:
        logger.info("US News %s...", school_type)
        all_schools = []
        page = 1

        while True:
            params = {
                "_sort": "rank",
                "_sortDirection": "asc",
                "schoolType": school_type,
                "_page": page,
            }
            resp = self.request(USNEWS_API, params=params)
            if not resp:
                logger.error("US News API failed at page %d", page)
                break

            data = resp.json()
            items = data.get("data", {}).get("items", [])
            if not items:
                break

            all_schools.extend(items)
            page += 1
            self.delay()
            logger.info("  US News page %d: %d schools (total: %d)", page - 1, len(items), len(all_schools))

            if self.max_pages and page > self.max_pages:
                break

        logger.info("US News total: %d schools", len(all_schools))
        json_path = self.save_json(all_schools, f"usnews_{school_type}.json")

        flat = []
        for school in all_schools:
            inst = school.get("institution", {})
            search = school.get("searchData", {})
            flat.append({
                "source": "US News",
                "rank": inst.get("rankingDisplayRank", "N/A"),
                "name": inst.get("displayName", "N/A"),
                "city": inst.get("city", "N/A"),
                "state": inst.get("state", "N/A"),
                "tuition": search.get("tuition", {}).get("rawValue", "N/A"),
                "enrollment": search.get("enrollment", {}).get("displayValue", [{}])[0].get("value", "N/A"),
                "acceptance_rate": search.get("acceptanceRate", {}).get("displayValue", "N/A"),
            })
        csv_path = self.save_csv(flat, f"usnews_{school_type}.csv")
        return {"json": str(json_path), "csv": str(csv_path), "count": len(all_schools)}
