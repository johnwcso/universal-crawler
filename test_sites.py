#!/usr/bin/env python3
"""Test crawler against user's target sites. Max 10 pages each. News = headlines only."""

import asyncio
import json
import re
from pathlib import Path
from playwright.async_api import async_playwright

TEST_SITES = [
    {
        "name": "Google News HK",
        "url": "https://news.google.com.hk",
        "type": "news",
    },
    {
        "name": "Yahoo Finance",
        "url": "https://finance.yahoo.com",
        "type": "news",
    },
    {
        "name": "eBay",
        "url": "https://www.ebay.com",
        "type": "general",
    },
    {
        "name": "Laser Sailing Events",
        "url": "https://sailing.laserinternational.org/public/site/event-site/175/applist#sec143_31",
        "type": "general",
    },
    {
        "name": "US News",
        "url": "https://www.usnews.com/best-colleges",
        "type": "general",
    },
    {
        "name": "QS Rankings",
        "url": "https://www.topuniversities.com",
        "type": "general",
    },
    {
        "name": "THE Rankings",
        "url": "https://www.timeshighereducation.com/world-university-rankings",
        "type": "general",
    },
]

async def extract_headlines(page):
    """Extract just headlines from news pages."""
    headlines = await page.evaluate("""() => {
        const results = [];
        // Try common headline selectors
        const selectors = [
            'article h3', 'article h2', 'article h1',
            '.title', '.headline', 'h3 a', 'h2 a',
            '[data-testid="card-headline"]', '.story-title',
            '.media__headline', 'h3 span', '.yfinlance-quote a',
            'h3', 'h2'
        ];
        for (const sel of selectors) {
            const els = document.querySelectorAll(sel);
            for (const el of els) {
                const text = el.textContent.trim();
                if (text && text.length > 5 && text.length < 200) {
                    results.push(text);
                }
            }
            if (results.length > 0) break;
        }
        return [...new Set(results)].slice(0, 30);
    }""")
    return headlines

async def extract_content(page):
    """Extract page content: title, headline count, first few links."""
    title = await page.title()
    headlines = await extract_headlines(page)
    
    links = await page.evaluate("""() => {
        return Array.from(document.querySelectorAll('a'))
            .map(a => ({ text: a.textContent.trim().substring(0, 80), href: a.href }))
            .filter(a => a.text && a.href && a.href.startsWith('http'))
            .slice(0, 10);
    }""")
    
    return {"title": title, "headlines": headlines, "links": links}

async def test_site(site_config, max_pages=10):
    name = site_config["name"]
    url = site_config["url"]
    site_type = site_config["type"]
    out_dir = Path("output") / name.replace(" ", "_").lower()
    out_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\n{'='*60}")
    print(f"TESTING: {name} ({url})")
    print(f"{'='*60}")
    
    results = []
    visited = set()
    queue = [url]
    
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
        )
        page = await context.new_page()
        page.set_default_timeout(30000)
        
        page_count = 0
        while queue and page_count < max_pages:
            current_url = queue.pop(0)
            if current_url in visited:
                continue
            visited.add(current_url)
            
            try:
                print(f"\n  [{page_count+1}/{max_pages}] Loading: {current_url}")
                response = await page.goto(current_url, wait_until="domcontentloaded")
                
                if response and response.status >= 400:
                    print(f"  FAILED: Status {response.status}")
                    continue
                
                # Wait for JS to render
                await asyncio.sleep(2)
                
                if site_type == "news":
                    data = await extract_headlines(page)
                    print(f"  Title: {await page.title()}")
                    print(f"  Headlines found: {len(data)}")
                    for i, h in enumerate(data[:10], 1):
                        print(f"    {i}. {h}")
                    
                    (out_dir / f"headlines_page{page_count+1}.json").write_text(
                        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
                    )
                    results.append({"url": current_url, "headlines": data})
                else:
                    data = await extract_content(page)
                    print(f"  Title: {data['title']}")
                    print(f"  Headlines/links found: {len(data['headlines'])}, {len(data['links'])}")
                    if data['headlines']:
                        for i, h in enumerate(data['headlines'][:5], 1):
                            print(f"    {i}. {h}")
                    
                    (out_dir / f"content_page{page_count+1}.json").write_text(
                        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
                    )
                    results.append({"url": current_url, "content": data})
                    
                    # Follow some internal links for general sites
                    for link in data['links'][:3]:
                        if link['href'] not in visited and link['href'] not in queue:
                            # Only follow same-domain links
                            from urllib.parse import urlparse
                            base_domain = urlparse(url).hostname
                            link_domain = urlparse(link['href']).hostname
                            if base_domain and link_domain and base_domain in link_domain:
                                queue.append(link['href'])
                
                page_count += 1
                
            except Exception as e:
                print(f"  ERROR: {str(e)[:150]}")
        
        await browser.close()
    
    # Save combined results
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    
    print(f"\n  RESULT: {page_count} pages crawled, saved to {out_dir}")
    return {"name": name, "pages": page_count, "status": "OK" if page_count > 0 else "FAILED"}

async def main():
    print(f"Testing {len(TEST_SITES)} sites, max 10 pages each...\n")
    summary = []
    
    for site in TEST_SITES:
        try:
            result = await test_site(site)
            summary.append(result)
        except Exception as e:
            print(f"\n  FATAL ERROR for {site['name']}: {str(e)[:200]}")
            summary.append({"name": site["name"], "status": f"CRASHED: {str(e)[:100]}"})
    
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    for s in summary:
        status = s.get("status", "UNKNOWN")
        pages = s.get("pages", "?")
        print(f"  {s['name']}: {status} ({pages} pages)")

asyncio.run(main())
