#!/usr/bin/env python3
"""Runner for ranking scrapers. Use from CLI or as a subprocess target."""

import argparse
import logging

from scrapers.base import ScraperConfig
from scrapers.qs_scraper import QSScraper
from scrapers.the_scraper import THEScraper
from scrapers.usnews_scraper import USNewsScraper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)


def main():
    parser = argparse.ArgumentParser(description="Run ranking scrapers")
    parser.add_argument("--source", required=True, choices=["qs", "the", "usnews", "all"])
    parser.add_argument("--year", default="2025")
    parser.add_argument("--max-pages", type=int, default=0, help="0 = all pages")
    parser.add_argument("--delay", type=float, default=1.0)
    args = parser.parse_args()

    config = ScraperConfig(delay=args.delay)

    if args.source in ("qs", "all"):
        scraper = QSScraper(config, max_pages=args.max_pages or None)
        result = scraper.scrape(year=args.year)
        print(f"QS: {result['count']} records → {result['json']}")

    if args.source in ("the", "all"):
        scraper = THEScraper(config)
        result = scraper.scrape(year=args.year)
        print(f"THE: {result['count']} records → {result['json']}")

    if args.source in ("usnews", "all"):
        scraper = USNewsScraper(config, max_pages=args.max_pages or None)
        result = scraper.scrape()
        print(f"US News: {result['count']} records → {result['json']}")


if __name__ == "__main__":
    main()
