#!/usr/bin/env python3
import asyncio
import json
import re
import argparse
from urllib.parse import urlparse
from pathlib import Path
from playwright.async_api import async_playwright

async def run_crawler(name, seeds, allow_regex, deny_regex, max_pages):
    out_dir = Path("output") / name.replace(" ", "_").lower()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "pages.jsonl"
    
    # Clear previous run
    if out_file.exists():
        out_file.unlink()

    visited = set()
    queue = seeds.copy()
    crawled_data = []

    allow_pattern = re.compile(allow_regex) if allow_regex else None
    deny_pattern = re.compile(deny_regex) if deny_regex else None

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = await context.new_page()
        page.set_default_timeout(30000)

        print(f"Crawling '{name}' | max {max_pages} pages | output → {out_file}")

        while queue and len(visited) < max_pages:
            url = queue.pop(0)
            if url in visited:
                continue
                
            visited.add(url)
            
            try:
                response = await page.goto(url, wait_until="domcontentloaded")
                if not response or response.status >= 400:
                    print(f"  [{name}] ({len(visited)}/{max_pages}) {response.status if response else 'ERR'} {url}")
                    continue

                # Extract text and title
                title = await page.title()
                # Simple extraction: grab all visible text, replace multiple newlines
                text = await page.evaluate("document.body.innerText")
                text = re.sub(r'\n\s*\n', '\n\n', text).strip()

                page_data = {
                    "url": url,
                    "title": title,
                    "text": text
                }
                
                with open(out_file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(page_data) + "\n")
                
                crawled_data.append(page_data)
                print(f"  [{name}] ({len(visited)}/{max_pages}) 200 {url}")

                # Extract links for the queue
                hrefs = await page.evaluate("""() => {
                    return Array.from(document.querySelectorAll('a')).map(a => a.href);
                }""")

                for href in hrefs:
                    if not href.startswith("http"):
                        continue
                    # Remove anchors
                    clean_href = href.split('#')[0]
                    
                    if clean_href in visited or clean_href in queue:
                        continue
                        
                    if allow_pattern and not allow_pattern.search(clean_href):
                        continue
                        
                    if deny_pattern and deny_pattern.search(clean_href):
                        continue
                        
                    queue.append(clean_href)

            except Exception as e:
                err_msg = str(e).split('\n')[0]
                print(f"  [{name}] ERROR {url}: {err_msg}")

        await browser.close()
        
    # Save metadata
    meta = {
        "target_name": name,
        "pages_crawled": len(crawled_data),
        "seeds": seeds,
        "allow_regex": allow_regex,
        "deny_regex": deny_regex
    }
    with open(out_dir / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        
    print(f"[DONE] {name}: {len(crawled_data)} pages → {out_file}")

def main():
    parser = argparse.ArgumentParser(description="Universal Playwright Crawler")
    parser.add_argument("--name", required=True, help="Name of the target (e.g. 'Stripe Docs')")
    parser.add_argument("--seeds", required=True, help="Comma-separated starting URLs")
    parser.add_argument("--allow", default="", help="Regex pattern that URLs MUST match to be crawled")
    parser.add_argument("--deny", default="", help="Regex pattern that URLs must NOT match (e.g. 'login|signup')")
    parser.add_argument("--max", type=int, default=20, help="Maximum number of pages to crawl")
    
    args = parser.parse_args()
    seeds = [s.strip() for s in args.seeds.split(",")]
    
    asyncio.run(run_crawler(args.name, seeds, args.allow, args.deny, args.max))

if __name__ == "__main__":
    main()
