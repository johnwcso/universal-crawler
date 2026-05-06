---
name: universal-crawler
version: 2.0.0
description: Production-grade Playwright web crawler and ranking scraper suite. Features: BFS depth limiting, rate limiting, retry with backoff, readability extraction, sitemap discovery, robots.txt respect, checkpoint/resume, and unified ranking scrapers (QS, THE, US News).
author: johnwcso
---

# Universal Crawler & Ranking Scraper Suite

## Crawler (Deep Website Scanning)

```bash
python3 crawler.py --name "My Target" --seeds "https://example.com" --allow "example\.com" --max 20 --depth 3
```

Key features:
- `--depth N` — Max BFS crawl depth (default: 3)
- `--concurrency N` — Concurrent page fetches (default: 3)
- `--delay N` — Seconds between requests (default: 1.0)
- `--retries N` — Retry attempts with exponential backoff (default: 3)
- `--no-robots` — Ignore robots.txt
- `--no-resume` — Skip checkpoint resume

## Ranking Scrapers

```bash
python3 run_scrapers.py --source qs --year 2025
python3 run_scrapers.py --source the --year 2026
python3 run_scrapers.py --source usnews
python3 run_scrapers.py --source all
```

## Config

Edit `config.yaml` for user-agent, cookies, and headers. For sensitive cookies, use environment variables:
```bash
export CRAWLER_COOKIES_USNEWS_COM='[{"name":"bms","value":"...","domain":".usnews.com","path":"/"}]'
```

## OpenClaw Integration

This is an OpenClaw skill. Clone into your `skills/` directory. Exposes two tools:
- `crawl_website` — Deep crawl any site
- `scrape_rankings` — Fetch university rankings (qs, the, usnews)
