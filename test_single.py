#!/usr/bin/env python3
"""Quick single-site test."""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright
from urllib.parse import urlparse

url = sys.argv[1] if len(sys.argv) > 1 else "https://news.google.com.hk"
name = urlparse(url).hostname or "test"
print(f"Testing: {url}")

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
        )
        page = await ctx.new_page()
        page.set_default_timeout(20000)

        try:
            print(f"  Navigating...")
            resp = await page.goto(url, wait_until="domcontentloaded")
            print(f"  Status: {resp.status if resp else 'N/A'}")
            print(f"  Title: {await page.title()}")
            
            # Wait for JS rendering
            await asyncio.sleep(3)
            
            # Get headlines
            headlines = await page.evaluate("""() => {
                const results = [];
                const selectors = ['article h3', 'article h2', 'article h1', '.title', '.headline', 'h3 a', 'h2 a', 'h3 span', 'h3'];
                for (const sel of selectors) {
                    const els = document.querySelectorAll(sel);
                    for (const el of els) {
                        const t = el.textContent.trim();
                        if (t && t.length > 5 && t.length < 200) results.push(t);
                    }
                    if (results.length > 0) break;
                }
                return [...new Set(results)].slice(0, 15);
            }""")
            
            print(f"  Headlines: {len(headlines)}")
            for i, h in enumerate(headlines, 1):
                print(f"    {i}. {h}")
            
            # Save
            out = Path("output") / "test" / f"{name}.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps({"url": url, "title": await page.title(), "headlines": headlines}, indent=2), encoding="utf-8")
            print(f"  Saved to {out}")
            print("  SUCCESS")
        except Exception as e:
            print(f"  FAILED: {str(e)[:300]}")
        
        await browser.close()

asyncio.run(main())
