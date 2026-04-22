#!/usr/bin/env python3
import asyncio
import json
import re
import argparse
from urllib.parse import urlparse
from pathlib import Path
from playwright.async_api import async_playwright
from playwright_stealth import stealth_async

async def run_crawler(name, seeds, allow_regex, deny_regex, max_pages, scrolls):
    out_dir = Path("output") / name.replace(" ", "_").lower()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "pages.jsonl"
    
    if out_file.exists():
        out_file.unlink()

    visited = set()
    queue = seeds.copy()
    crawled_data = []

    allow_pattern = re.compile(allow_regex) if allow_regex else None
    deny_pattern = re.compile(deny_regex) if deny_regex else None

    async with async_playwright() as p:
        # Pass anti-detection args
        browser = await p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        page = await context.new_page()
        
        # Inject stealth scripts to bypass Cloudflare/DataDome
        await stealth_async(page)
        page.set_default_timeout(45000)

        print(f"Crawling '{name}' | max {max_pages} pages | scrolls {scrolls} | output → {out_file}")

        while queue and len(visited) < max_pages:
            url = queue.pop(0)
            if url in visited: continue
            visited.add(url)
            
            try:
                response = await page.goto(url, wait_until="domcontentloaded")
                
                # Cloudflare sometimes gives 403 but loads a challenge. We wait just in case.
                if response and response.status in [403, 503]:
                    print(f"  [{name}] Encountered {response.status}, waiting 5s for potential Cloudflare challenge...")
                    await page.wait_for_timeout(5000)
                elif not response or response.status >= 400:
                    print(f"  [{name}] ({len(visited)}/{max_pages}) {response.status if response else 'ERR'} {url}")
                    continue

                # Auto-Scroll to trigger dynamic JS loading (like US News rankings)
                if scrolls > 0:
                    for i in range(scrolls):
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await page.wait_for_timeout(1500) # Wait for network requests to fire

                title = await page.title()
                text = await page.evaluate("document.body.innerText")
                text = re.sub(r'\n\s*\n', '\n\n', text).strip()

                page_data = {"url": url, "title": title, "text": text}
                with open(out_file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(page_data) + "\n")
                
                crawled_data.append(page_data)
                print(f"  [{name}] ({len(visited)}/{max_pages}) 200 {url}")

                hrefs = await page.evaluate("""() => {
                    return Array.from(document.querySelectorAll('a')).map(a => a.href);
                }""")

                for href in hrefs:
                    if not href.startswith("http"): continue
                    clean_href = href.split('#')[0]
                    if clean_href in visited or clean_href in queue: continue
                    if allow_pattern and not allow_pattern.search(clean_href): continue
                    if deny_pattern and deny_pattern.search(clean_href): continue
                    queue.append(clean_href)

            except Exception as e:
                err_msg = str(e).split('\n')[0]
                print(f"  [{name}] ERROR {url}: {err_msg}")

        await browser.close()
        
    with open(out_dir / "meta.json", "w", encoding="utf-8") as f:
        json.dump({"target_name": name, "pages_crawled": len(crawled_data), "scrolls": scrolls}, f, indent=2)
        
    print(f"[DONE] {name}: {len(crawled_data)} pages → {out_file}")

def main():
    parser = argparse.ArgumentParser(description="Universal Playwright Crawler (Stealth Mode)")
    parser.add_argument("--name", required=True)
    parser.add_argument("--seeds", required=True)
    parser.add_argument("--allow", default="")
    parser.add_argument("--deny", default="")
    parser.add_argument("--max", type=int, default=20)
    parser.add_argument("--scrolls", type=int, default=3, help="Times to scroll to load dynamic content")
    
    args = parser.parse_args()
    seeds = [s.strip() for s in args.seeds.split(",")]
    asyncio.run(run_crawler(args.name, seeds, args.allow, args.deny, args.max, args.scrolls))

if __name__ == "__main__":
    main()
