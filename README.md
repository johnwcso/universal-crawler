# Universal Crawler & Ranking Scraper Suite

Production-grade web crawler and university ranking scraper suite built for AI agents (OpenClaw).

## Quick Start

```bash
pip install -r requirements.txt
playwright install chromium
```

## Crawler — Deep Website Scanning

```bash
# Basic crawl
python3 crawler.py --name "Example Site" --seeds "https://example.com" --allow "example\.com" --max 20

# Aggressive but polite
python3 crawler.py --name "Docs" --seeds "https://docs.example.com" --max 200 --depth 5 --concurrency 5 --delay 0.5

# With deny rules
python3 crawler.py --name "Blog" --seeds "https://blog.example.com" --deny "login|signup|feed" --max 50
```

### Crawler Options

| Flag | Default | Description |
|---|---|---|
| `--name` | (required) | Human-readable target name |
| `--seeds` | (required) | Comma-separated starting URLs |
| `--allow` | "" | Regex — only crawl matching URLs |
| `--deny` | "" | Regex — exclude matching URLs |
| `--max` | 20 | Maximum pages to crawl |
| `--depth` | 3 | Max BFS crawl depth |
| `--scrolls` | 3 | Auto-scrolls per page (infinite scroll) |
| `--concurrency` | 3 | Concurrent page fetches |
| `--delay` | 1.0 | Seconds between requests |
| `--retries` | 3 | Retry attempts with exponential backoff |
| `--no-robots` | off | Ignore robots.txt |
| `--no-resume` | off | Skip checkpoint resume |

## Ranking Scrapers

```bash
# Single source
python3 run_scrapers.py --source qs --year 2025
python3 run_scrapers.py --source the --year 2026
python3 run_scrapers.py --source usnews

# All sources
python3 run_scrapers.py --source all --year 2025
```

Outputs JSON + CSV to `output/<source>/`.

## Configuration

Edit `config.yaml` for user-agent, headers, and cookies. For sensitive cookies (e.g., Akamai bypass tokens), use environment variables:

```bash
export CRAWLER_COOKIES_USNEWS_COM='[{"name":"bms","value":"...","domain":".usnews.com","path":"/"}]'
```

## OpenClaw Integration

Clone into your OpenClaw `skills/` directory. Exposes two agent tools:
- **`crawl_website`** — Deep crawl any site, returns clean JSONL text
- **`scrape_rankings`** — Fetch university rankings from QS, THE, or US News

## Architecture

```
crawler.py          → Universal Playwright crawler (BFS, depth-limited, rate-limited)
scrapers/base.py    → Shared retry/logging/output for all scrapers
scrapers/qs_*.py    → QS World University Rankings
scrapers/the_*.py   → Times Higher Education Rankings
scrapers/usnews_*.py→ US News Best Colleges
run_scrapers.py     → CLI entry point for all scrapers
skill.py            → OpenClaw skill wrapper
config.yaml         → Centralized configuration
```
