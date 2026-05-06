import subprocess
import os
import json
from pathlib import Path

SKILL_DIR = Path(__file__).parent.resolve()


def crawl_website(
    target_name: str,
    seed_urls: list,
    allow_regex: str = "",
    deny_regex: str = "",
    max_pages: int = 20,
    max_depth: int = 3,
    scrolls: int = 3,
    concurrency: int = 3,
    delay: float = 1.0,
) -> dict:
    """Run the universal Playwright crawler."""
    seeds_str = ",".join(seed_urls)
    cmd = [
        "python3", str(SKILL_DIR / "crawler.py"),
        "--name", target_name,
        "--seeds", seeds_str,
        "--max", str(max_pages),
        "--depth", str(max_depth),
        "--scrolls", str(scrolls),
        "--concurrency", str(concurrency),
        "--delay", str(delay),
    ]
    if allow_regex:
        cmd.extend(["--allow", allow_regex])
    if deny_regex:
        cmd.extend(["--deny", deny_regex])

    try:
        result = subprocess.run(
            cmd,
            cwd=str(SKILL_DIR),
            capture_output=True,
            text=True,
            check=True,
            timeout=600,
        )
        out_path = str(SKILL_DIR / "output" / target_name.replace(" ", "_").lower() / "pages.jsonl")
        return {
            "status": "success",
            "message": f"Crawled {target_name}: {max_pages} pages max, depth {max_depth}",
            "output_file": out_path,
            "logs": result.stdout,
        }
    except subprocess.TimeoutExpired:
        return {"status": "error", "error": "Crawler timed out after 600s (checkpoint saved)"}
    except subprocess.CalledProcessError as e:
        return {"status": "error", "error": e.stderr or e.stdout}


def scrape_rankings(source: str, year: str = "2025", max_pages: int = 0) -> dict:
    """Run a ranking scraper (qs, the, usnews)."""
    cmd = ["python3", str(SKILL_DIR / "run_scrapers.py"), "--source", source, "--year", year]
    if max_pages:
        cmd.extend(["--max-pages", str(max_pages)])

    try:
        result = subprocess.run(
            cmd,
            cwd=str(SKILL_DIR),
            capture_output=True,
            text=True,
            check=True,
            timeout=300,
        )
        out_dir = str(SKILL_DIR / "output" / source)
        return {
            "status": "success",
            "message": f"Scraped {source} rankings for {year}",
            "output_dir": out_dir,
            "logs": result.stdout,
        }
    except subprocess.CalledProcessError as e:
        return {"status": "error", "error": e.stderr or e.stdout}
