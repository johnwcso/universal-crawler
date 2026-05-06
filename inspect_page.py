#!/usr/bin/env python3
"""Dump page structure to find selectors."""
import asyncio, json, sys
from pathlib import Path
from playwright.async_api import async_playwright

url = sys.argv[1] if len(sys.argv) > 1 else "https://news.google.com.hk"
print(f"Analyzing: {url}")

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await ctx.new_page()
        page.set_default_timeout(20000)

        resp = await page.goto(url, wait_until="domcontentloaded")
        print(f"Status: {resp.status}")
        print(f"Title: {await page.title()}")
        await asyncio.sleep(4)

        # Get all heading elements
        headings = await page.evaluate("""() => {
            const out = {};
            for (const tag of ['h1','h2','h3','h4']) {
                out[tag] = Array.from(document.querySelectorAll(tag)).map(e => e.textContent.trim().substring(0,100)).filter(t => t);
            }
            return out;
        }""")
        print(f"\n=== HEADINGS ===")
        for tag, texts in headings.items():
            if texts:
                print(f"  {tag}: {len(texts)} items")
                for t in texts[:5]:
                    print(f"    - {t}")

        # Check for article elements
        articles = await page.evaluate("""() => {
            const selectors = ['article', '[class*="headline"]', '[class*="title"]', '[class*="story"]', '[class*="news"]', '[data-testid]', 'a[href*="/article"]', 'a[href*="/story"]'];
            const out = {};
            for (const s of selectors) {
                const els = document.querySelectorAll(s);
                out[s] = els.length;
            }
            return out;
        }""")
        print(f"\n=== ELEMENT COUNTS ===")
        for sel, count in articles.items():
            if count > 0:
                print(f"  {sel}: {count}")

        # Get text content of first few articles
        first_items = await page.evaluate("""() => {
            const items = document.querySelectorAll('article');
            return Array.from(items).slice(0, 5).map(a => ({
                text: a.textContent.trim().substring(0, 200),
                hrefs: Array.from(a.querySelectorAll('a')).map(l => l.href).slice(0,2)
            }));
        }""")
        if first_items:
            print(f"\n=== FIRST {len(first_items)} ARTICLES ===")
            for i, item in enumerate(first_items, 1):
                print(f"  Article {i}: {item['text'][:120]}...")
                print(f"    Links: {item['hrefs']}")
        
        await browser.close()

asyncio.run(main())
