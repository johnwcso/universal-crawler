#!/usr/bin/env python3
"""Universal Playwright Crawler — production-grade version.

Features:
  - URL normalization (strip tracking params, deduplicate)
  - BFS depth limiting
  - Configurable rate limiting (politeness delay)
  - Retry with exponential backoff
  - Readability-based text extraction (trafilatura)
  - Sitemap.xml discovery & seed enrichment
  - Config-driven cookies (env vars or config file, never hardcoded)
  - Bounded concurrency (semaphore-bounded page tasks)
  - robots.txt respect
  - Content-type filtering (skip non-HTML)
  - Checkpoint/resume (visited set persisted to disk)
  - Structured logging
"""

import asyncio
import json
import logging
import os
import re
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import yaml
from playwright.async_api import async_playwright, Page
from playwright_stealth import Stealth
from trafilatura import extract

logger = logging.getLogger("universal-crawler")

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "gbraid", "wbraid", "_ga", "_gl", "ref", "fb_ref",
    "fb_source", "mc_cid", "mc_eid",
}

STRIP_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".zip", ".tar", ".gz", ".mp4", ".mp3", ".css", ".js",
}


def normalize_url(url: str) -> str | None:
    """Normalize URL: lowercase scheme/host, strip tracking params, drop known non-HTML extensions."""
    parsed = urlparse(url)
    path = parsed.path.lower()

    if any(path.endswith(ext) for ext in STRIP_EXTENSIONS):
        return None

    query_parts = parse_qs(parsed.query, keep_blank_values=True)
    filtered = {k: v for k, v in query_parts.items() if k.lower() not in TRACKING_PARAMS}
    normalized_query = urlencode(filtered, doseq=True) if filtered else ""

    normalized = urlunparse((
        parsed.scheme.lower(),
        parsed.hostname.lower() if parsed.hostname else parsed.netloc.lower(),
        parsed.path,
        parsed.params,
        normalized_query,
        "",
    ))
    return normalized.rstrip("/") or normalized


def load_config(path: str = "config.yaml") -> dict:
    cfg_path = Path(path)
    if cfg_path.exists():
        with open(cfg_path) as f:
            return yaml.safe_load(f) or {}
    return {}


def get_cookies(cfg: dict, domain: str) -> list[dict]:
    """Load cookies from config or environment variables."""
    cookie_list = cfg.get("cookies", {}).get(domain, [])

    env_cookies = os.environ.get(f"CRAWLER_COOKIES_{domain.upper().replace('.', '_')}")
    if env_cookies:
        for c in json.loads(env_cookies):
            if c not in cookie_list:
                cookie_list.append(c)

    return cookie_list


@dataclass
class CrawlResult:
    url: str
    title: str
    text: str
    depth: int
    status: int
    timestamp: float = field(default_factory=time.time)


class UniversalCrawler:
    def __init__(
        self,
        name: str,
        seeds: list[str],
        allow_regex: str = "",
        deny_regex: str = "",
        max_pages: int = 20,
        max_depth: int = 3,
        scrolls: int = 3,
        concurrency: int = 3,
        delay: float = 1.0,
        retries: int = 3,
        timeout_ms: int = 60000,
        resume: bool = True,
        respect_robots: bool = True,
        config_path: str = "config.yaml",
        wait_for: str = "",
    ):
        self.name = name
        self.out_dir = Path("output") / name.replace(" ", "_").lower()
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.out_file = self.out_dir / "pages.jsonl"
        self.checkpoint_file = self.out_dir / "checkpoint.json"

        self.max_pages = max_pages
        self.max_depth = max_depth
        self.scrolls = scrolls
        self.concurrency = concurrency
        self.delay = delay
        self.retries = retries
        self.timeout_ms = timeout_ms
        self.resume = resume
        self.respect_robots = respect_robots
        self.wait_for = wait_for

        self.allow_pattern = re.compile(allow_regex) if allow_regex else None
        self.deny_pattern = re.compile(deny_regex) if deny_regex else None

        self.cfg = load_config(config_path)

        self.visited: set[str] = set()
        self.queue: deque[tuple[str, int]] = deque()
        self.results: list[CrawlResult] = []
        self.robots_parsers: dict[str, RobotFileParser] = {}
        self._semaphore: asyncio.Semaphore | None = None
        self._page_count = 0

        for seed in seeds:
            norm = normalize_url(seed)
            if norm:
                self.queue.append((norm, 0))

    async def _load_checkpoint(self):
        if self.resume and self.checkpoint_file.exists():
            with open(self.checkpoint_file) as f:
                data = json.load(f)
            self.visited = set(data.get("visited", []))
            existing_urls = {r["url"] for r in self.results}
            for url, depth in data.get("queue", []):
                norm = normalize_url(url)
                if norm and norm not in self.visited and norm not in existing_urls:
                    self.queue.append((norm, depth))
            self.results = []
            if self.out_file.exists():
                with open(self.out_file, encoding="utf-8") as f:
                    for line in f:
                        try:
                            self.results.append(CrawlResult(**json.loads(line)))
                        except (json.JSONDecodeError, TypeError):
                            pass
            logger.info("Resumed from checkpoint: %d visited, %d queued", len(self.visited), len(self.queue))

    def _save_checkpoint(self):
        with open(self.checkpoint_file, "w") as f:
            json.dump({
                "visited": list(self.visited),
                "queue": list(self.queue),
            }, f)

    def _check_robots(self, url: str) -> bool:
        parsed = urlparse(url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        if base not in self.robots_parsers:
            rp = RobotFileParser()
            rp.set_url(f"{base}/robots.txt")
            try:
                rp.read()
            except Exception:
                rp.allow_all = True
            self.robots_parsers[base] = rp
        return self.robots_parsers[base].can_fetch("*", url)

    def _should_crawl(self, url: str, depth: int) -> bool:
        norm = normalize_url(url)
        if not norm:
            return False
        if norm in self.visited:
            return False
        if depth > self.max_depth:
            return False
        if self.allow_pattern and not self.allow_pattern.search(norm):
            return False
        if self.deny_pattern and self.deny_pattern.search(norm):
            return False
        if self.respect_robots and not self._check_robots(norm):
            return False
        return True

    async def _discover_sitemap(self, base_url: str) -> list[str]:
        """Attempt to find and parse sitemap.xml for additional seed URLs."""
        parsed = urlparse(base_url)
        sitemap_url = f"{parsed.scheme}://{parsed.netloc}/sitemap.xml"
        extra = []
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                ctx = await browser.new_context()
                page = await ctx.new_page()
                resp = await page.goto(sitemap_url, wait_until="domcontentloaded", timeout=15000)
                if resp and resp.status == 200:
                    content = await page.content()
                    urls = re.findall(r"<loc>([^<]+)</loc>", content)
                    for u in urls:
                        norm = normalize_url(u.strip())
                        if norm and self._should_crawl(norm, 0):
                            extra.append(norm)
                            self.queue.append((norm, 0))
                await browser.close()
        except Exception as e:
            logger.debug("Sitemap discovery failed for %s: %s", base_url, e)
        if extra:
            logger.info("Discovered %d URLs from sitemap.xml", len(extra))
        return extra

    async def _fetch_page(self, page: Page, url: str) -> CrawlResult | None:
        """Fetch a single page with retries and exponential backoff."""
        last_err = None
        for attempt in range(1, self.retries + 1):
            try:
                response = await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)

                if response and response.status in (403, 503, 429):
                    wait = 2 ** attempt + 2
                    logger.warning("Status %d for %s, retrying in %ds...", response.status, url, wait)
                    await asyncio.sleep(wait)
                    continue

                if not response or response.status >= 400:
                    logger.warning("Failed (%d) for %s", response.status if response else 0, url)
                    return None

                content_type = response.headers.get("content-type", "")
                if "text/html" not in content_type and "application/xhtml" not in content_type:
                    return None

                await asyncio.sleep(2)

                if self.scrolls > 0:
                    for i in range(self.scrolls):
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await asyncio.sleep(1)
                        try:
                            await page.wait_for_load_state("networkidle", timeout=3000)
                        except Exception:
                            pass

                await asyncio.sleep(1)

                try:
                    await page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass

                if self.wait_for:
                    try:
                        await page.wait_for_selector(self.wait_for, timeout=10000)
                    except Exception:
                        logger.warning("Wait-for selector '%s' not found", self.wait_for)

                html = await page.content()
                title = await page.title()

                text = extract(html, include_comments=False, include_tables=True) or ""
                if not text or len(text) < 100:
                    text = await page.evaluate("document.body.innerText")
                    text = re.sub(r'\n\s*\n', '\n\n', text).strip()

                if "Oops, something went wrong" in text or len(text) < 50:
                    logger.warning("Page content incomplete, retrying...")
                    await asyncio.sleep(3)
                    html = await page.content()
                    text = extract(html, include_comments=False, include_tables=True) or ""
                    if not text or len(text) < 100:
                        text = await page.evaluate("document.body.innerText")
                        text = re.sub(r'\n\s*\n', '\n\n', text).strip()

                result = CrawlResult(
                    url=url,
                    title=title,
                    text=text,
                    depth=0,
                    status=response.status,
                )
                return result

            except Exception as e:
                last_err = str(e).split("\n")[0]
                wait = 2 ** attempt
                logger.warning("Attempt %d/%d failed for %s: %s", attempt, self.retries, url, last_err)
                await asyncio.sleep(wait)

        logger.error("All %d retries exhausted for %s", self.retries, url)
        return None

    async def _process_page(self, page: Page, url: str, depth: int) -> list[str]:
        """Process a single page and return discovered links."""
        async with self._semaphore:
            result = await self._fetch_page(page, url)
            if not result:
                return []

            result.depth = depth
            self.visited.add(url)
            self.results.append(result)
            self._page_count += 1

            with open(self.out_file, "a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "url": result.url,
                    "title": result.title,
                    "text": result.text,
                    "depth": result.depth,
                    "status": result.status,
                    "timestamp": result.timestamp,
                }) + "\n")

            logger.info("[%s] (%d/%d) 200 %s (Length: %d, depth: %d)",
                        self.name, self._page_count, self.max_pages, url, len(result.text), depth)

            self._save_checkpoint()

            discovered = []
            if self._page_count < self.max_pages:
                hrefs = await page.evaluate("""() => {
                    return Array.from(document.querySelectorAll('a')).map(a => a.href);
                }""")
                for href in hrefs:
                    norm = normalize_url(href)
                    if norm and norm not in self.visited and norm not in [q[0] for q in self.queue]:
                        new_depth = depth + 1
                        if new_depth <= self.max_depth:
                            if self.allow_pattern and not self.allow_pattern.search(norm):
                                continue
                            if self.deny_pattern and self.deny_pattern.search(norm):
                                continue
                            if self.respect_robots and not self._check_robots(norm):
                                continue
                            self.queue.append((norm, new_depth))
                            discovered.append(norm)

            await asyncio.sleep(self.delay)
            return discovered

    async def run(self):
        logger.info("Starting crawl '%s' | max %d pages | depth %d | concurrency %d | delay %.1fs",
                     self.name, self.max_pages, self.max_depth, self.concurrency, self.delay)

        await self._load_checkpoint()

        if not self.queue and self.resume and self.checkpoint_file.exists():
            logger.info("Checkpoint indicates all pages already crawled. Skipping.")
            return self.results

        if self.cfg.get("sitemap_discovery", True) and self.queue:
            base = self.queue[0][0]
            await self._discover_sitemap(base)

        self._semaphore = asyncio.Semaphore(self.concurrency)

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled"],
            )

            ua = self.cfg.get("user_agent", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")

            context = await browser.new_context(
                user_agent=ua,
                viewport={"width": 1920, "height": 1080},
                java_script_enabled=True,
                locale="en-US",
            )

            cookie_domains = set()
            for url, _ in self.queue:
                parsed = urlparse(url)
                domain = parsed.hostname or ""
                if domain:
                    cookie_domains.add(domain)

            for domain in cookie_domains:
                cookies = get_cookies(self.cfg, domain)
                if cookies:
                    await context.add_cookies(cookies)
                    logger.info("Injected %d cookies for domain %s", len(cookies), domain)

            extra_headers = self.cfg.get("extra_headers", {
                "Accept-Language": "en-US,en;q=0.9",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
                "Upgrade-Insecure-Requests": "1",
            })
            await context.set_extra_http_headers(extra_headers)

            try:
                stealth = Stealth()
                await stealth.apply_stealth_async(context)
            except Exception as e:
                logger.warning("Stealth init issue: %s", e)

            page = await context.new_page()
            page.set_default_timeout(self.timeout_ms)

            while self.queue and self._page_count < self.max_pages:
                url, depth = self.queue.popleft()
                if url in self.visited:
                    continue
                if self._page_count >= self.max_pages:
                    break

                await self._process_page(page, url, depth)

            await browser.close()

        with open(self.out_dir / "meta.json", "w", encoding="utf-8") as f:
            json.dump({
                "target_name": self.name,
                "pages_crawled": len(self.results),
                "max_pages": self.max_pages,
                "max_depth": self.max_depth,
                "scrolls": self.scrolls,
                "concurrency": self.concurrency,
                "delay": self.delay,
                "respect_robots": self.respect_robots,
                "completed_at": time.time(),
            }, f, indent=2)

        logger.info("[DONE] %s: %d pages → %s", self.name, len(self.results), self.out_file)
        return self.results


def main():
    import argparse
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    parser = argparse.ArgumentParser(description="Universal Playwright Crawler (Production)")
    parser.add_argument("--name", required=True)
    parser.add_argument("--seeds", required=True)
    parser.add_argument("--allow", default="")
    parser.add_argument("--deny", default="")
    parser.add_argument("--max", type=int, default=20)
    parser.add_argument("--depth", type=int, default=3, help="Max BFS depth (default: 3)")
    parser.add_argument("--scrolls", type=int, default=3)
    parser.add_argument("--concurrency", type=int, default=3, help="Concurrent pages (default: 3)")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between requests in seconds")
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--no-robots", action="store_true", help="Ignore robots.txt")
    parser.add_argument("--no-resume", action="store_true", help="Don't resume from checkpoint")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--wait-for", default="", help="CSS selector to wait for before extracting content")

    args = parser.parse_args()
    seeds = [s.strip() for s in args.seeds.split(",")]

    crawler = UniversalCrawler(
        name=args.name,
        seeds=seeds,
        allow_regex=args.allow,
        deny_regex=args.deny,
        max_pages=args.max,
        max_depth=args.depth,
        scrolls=args.scrolls,
        concurrency=args.concurrency,
        delay=args.delay,
        retries=args.retries,
        resume=not args.no_resume,
        respect_robots=not args.no_robots,
        config_path=args.config,
        wait_for=args.wait_for,
    )
    asyncio.run(crawler.run())


if __name__ == "__main__":
    main()
