# Universal Playwright Crawler

A robust, standalone asynchronous web crawler built with Python and Playwright. It handles JavaScript-rendered content, navigates intelligently using Regex `allow`/`deny` rules, and extracts clean, readable text into a `.jsonl` format.

## Standalone Usage
```bash
python3 crawler.py --name "My Target" --seeds "https://example.com" --allow "example\.com" --max 20
```

## OpenClaw Skill Integration
This repository is natively formatted as an OpenClaw skill. Clone it directly into your OpenClaw `skills/` directory to give your agents the ability to autonomously read and scrape websites!
