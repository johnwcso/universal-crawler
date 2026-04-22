import subprocess
import os

def crawl_website(target_name: str, seed_urls: list, allow_regex: str, deny_regex: str = "", max_pages: int = 20, scrolls: int = 3) -> dict:
    seeds_str = ",".join(seed_urls)
    cmd = [
        "python3", "crawler.py",
        "--name", target_name,
        "--seeds", seeds_str,
        "--max", str(max_pages),
        "--scrolls", str(scrolls)
    ]
    if allow_regex: cmd.extend(["--allow", allow_regex])
    if deny_regex: cmd.extend(["--deny", deny_regex])
        
    try:
        print(f"\n[OpenClaw Universal Crawler] Starting stealth crawl for: {target_name}")
        result = subprocess.run(cmd, cwd=os.getcwd(), capture_output=True, text=True, check=True)
        out_path = os.path.join(os.getcwd(), "output", target_name.replace(" ", "_").lower(), "pages.jsonl")
        
        return {
            "status": "success", 
            "message": f"Successfully crawled {target_name}.",
            "output_file": out_path,
            "crawler_logs": result.stdout[-500:]
        }
    except subprocess.CalledProcessError as e:
        return {"status": "error", "error": e.stderr}
