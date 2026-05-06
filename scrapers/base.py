"""Shared base class for all ranking scrapers."""

import csv
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path

from curl_cffi import requests as curl_requests

logger = logging.getLogger("universal-crawler.scrapers")


@dataclass
class ScraperConfig:
    delay: float = 1.0
    retries: int = 3
    backoff_base: float = 2.0
    user_agent: str = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
    impersonate: str = "chrome130"
    output_dir: str = "output"


class BaseScraper:
    """Base class providing shared retry, logging, and output logic."""

    name: str = "base"

    def __init__(self, config: ScraperConfig | None = None):
        self.config = config or ScraperConfig()
        self.session = curl_requests.Session()
        self.session.headers.update({
            "User-Agent": self.config.user_agent,
            "Accept": "application/json, text/html, */*",
        })
        self.output_dir = Path(self.config.output_dir) / self.name
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def request(self, url: str, method: str = "GET", **kwargs) -> curl_requests.Response | None:
        """HTTP request with exponential backoff retry."""
        last_err = None
        for attempt in range(1, self.config.retries + 1):
            try:
                resp = self.session.request(
                    method, url,
                    impersonate=self.config.impersonate,
                    **kwargs,
                )
                if resp.status_code == 200:
                    return resp
                if resp.status_code in (429, 503, 502, 504):
                    wait = self.config.backoff_base ** attempt
                    logger.warning("%s %s returned %d, retrying in %.1fs...",
                                   method, url, resp.status_code, wait)
                    time.sleep(wait)
                    continue
                logger.error("%s %s failed with %d", method, url, resp.status_code)
                return None
            except Exception as e:
                last_err = str(e)
                wait = self.config.backoff_base ** attempt
                logger.warning("%s %s attempt %d failed: %s, retrying in %.1fs...",
                               method, url, attempt, last_err, wait)
                time.sleep(wait)
        logger.error("All retries exhausted for %s %s", method, url)
        return None

    def save_json(self, data, filename: str):
        out_path = self.output_dir / filename
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info("Saved %d records to %s", len(data) if isinstance(data, list) else 1, out_path)
        return out_path

    def save_csv(self, data: list[dict], filename: str):
        if not data:
            logger.warning("No data to save for %s", filename)
            return None
        out_path = self.output_dir / filename
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
        logger.info("Saved %d records to %s", len(data), out_path)
        return out_path

    def scrape(self) -> dict:
        """Override in subclass. Should return {"json": [...], "csv": [...]} or similar."""
        raise NotImplementedError

    def delay(self):
        if self.config.delay > 0:
            time.sleep(self.config.delay)
