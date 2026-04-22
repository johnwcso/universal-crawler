import subprocess
import os

# Path to the root of the universal-crawler project
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def crawl_website(target_name: str, seed_urls: list, allow_regex: str, deny_regex: str = "", max_pages: int = 20) -> dict:
    """Executes the universal Playwright crawler as a subprocess."""
    seeds_str = ",".join(seed_urls)
    
    cmd = [
        "python3", "crawler.py",
        "--name", target_name,
        "--seeds", seeds_str,
        "--max", str(max_pages)
    ]
    
    if allow_regex:
        cmd.extend(["--allow", allow_regex])
    if deny_regex:
        cmd.extend(["--deny", deny_regex])
        
    try:
        print(f"\n[OpenClaw Universal Crawler] Starting crawl for: {target_name}")
        result = subprocess.run(
            cmd, 
            cwd=PROJECT_ROOT, 
            capture_output=True, 
            text=True, 
            check=True
        )
        
        folder_name = target_name.replace(" ", "_").lower()
        out_path = os.path.join(PROJECT_ROOT, "output", folder_name, "pages.jsonl")
        
        return {
            "status": "success", 
            "message": f"Successfully crawled {target_name}.",
            "output_file": out_path,
            "crawler_logs": result.stdout[-500:] # Return the last 500 chars of the log so the agent knows it worked
        }
    except subprocess.CalledProcessError as e:
        return {"status": "error", "error": e.stderr}
