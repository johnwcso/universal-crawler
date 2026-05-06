"""Scraper for Times Higher Education (THE) rankings."""

import logging

from scrapers.base import BaseScraper, ScraperConfig

logger = logging.getLogger("universal-crawler.scrapers.the")

THE_API_BASE = "https://www.timeshighereducation.com/json/ranking_tables"
THE_SUBJECTS = [
    "computer_science_rankings",
    "business_economics_rankings",
    "psychology_rankings",
    "engineering_technology_rankings",
    "physical_sciences_rankings",
    "social_sciences_rankings",
    "clinical_pre_clinical_health_ran",
    "arts_humanities_rankings",
    "life_sciences_rankings",
    "education_rankings",
    "law_rankings",
]


class THEScraper(BaseScraper):
    name = "the"

    def __init__(self, config: ScraperConfig | None = None):
        super().__init__(config)

    def scrape_subject(self, subject: str, year: str = "2026") -> list[dict]:
        api_url = f"{THE_API_BASE}/{subject}/{year}"
        logger.info("THE %s (year=%s)...", subject, year)

        resp = self.request(api_url)
        if not resp:
            return []

        try:
            data = resp.json()
        except Exception as e:
            logger.error("THE %s returned non-JSON: %s", subject, e)
            return []

        universities = data.get("data", [])
        results = []
        for uni in universities:
            results.append({
                "source": "THE",
                "subject": subject.replace("_rankings", "").replace("_", " ").title(),
                "rank": uni.get("rank", "N/A"),
                "name": uni.get("name", "N/A"),
                "country": uni.get("location", "N/A"),
                "score_overall": uni.get("scores_overall", "N/A"),
                "score_teaching": uni.get("scores_teaching", "N/A"),
                "score_research": uni.get("scores_research", "N/A"),
                "score_citations": uni.get("scores_citations", "N/A"),
                "score_industry": uni.get("scores_industry_income", "N/A"),
                "score_international": uni.get("scores_international_outlook", "N/A"),
                "year": year,
            })

        self.delay()
        logger.info("THE %s: %d universities", subject, len(results))
        return results

    def scrape_world(self, year: str = "2026") -> list[dict]:
        logger.info("THE World rankings (year=%s)...", year)
        homepage = "https://www.timeshighereducation.com/world-university-rankings/2026/world-ranking"
        resp = self.request(homepage)
        if not resp:
            return []

        import re
        json_links = re.findall(r'/sites/default/files/the_data_rankings/[^"\']+\.json', resp.text)
        if not json_links:
            logger.error("Could not find THE world ranking JSON link")
            return []

        data_url = "https://www.timeshighereducation.com" + json_links[0]
        logger.info("Found THE data: %s", data_url)

        resp = self.request(data_url)
        if not resp:
            return []

        results = []
        for school in resp.json().get("data", []):
            results.append({
                "source": "THE",
                "subject": "world",
                "rank": school.get("rank", "N/A"),
                "name": school.get("name", "N/A"),
                "country": school.get("location", "N/A"),
                "year": year,
            })

        logger.info("THE World: %d universities", len(results))
        return results

    def scrape(self, subjects: list[str] | None = None, year: str = "2026", include_world: bool = True) -> dict:
        if subjects is None:
            subjects = THE_SUBJECTS

        all_data = []
        for subject in subjects:
            data = self.scrape_subject(subject, year)
            all_data.extend(data)

        if include_world:
            world_data = self.scrape_world(year)
            all_data.extend(world_data)

        json_path = self.save_json(all_data, f"the_rankings_{year}.json")
        csv_path = self.save_csv(all_data, f"the_rankings_{year}.csv")
        return {"json": str(json_path), "csv": str(csv_path), "count": len(all_data)}
