import logging
from fastapi import FastAPI, HTTPException, Request
from . import db, scraper, posting, config
from .utils import pick_best

ADMIN_SECRET = config.ADMIN_SECRET

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("ft_poster")

app = FastAPI(title="FutureTools Daily Poster")

db.init_db()

def post_once():
    """Find the best tool and post it (once). Returns True if posted."""
    logger.info("Fetching recent candidates...")
    candidates = scraper.get_recent_candidates(limit=10)
    logger.info("Found %d candidates", len(candidates))

    # Filter out already posted
    fresh = [c for c in candidates if not db.has_posted(c['source_url'])]

    if not fresh:
        logger.info("No fresh candidates found. Fetching more tools to find unposted ones...")
        # Get more tools (up to 50) to find unposted ones
        candidates = scraper.get_recent_candidates(limit=50)
        fresh = [c for c in candidates if not db.has_posted(c['source_url'])]

        if not fresh:
            logger.info("Still no unposted tools found (all posted).")
            return False

    # Pick best
    best = pick_best(fresh)
    if not best:
        logger.info("No suitable candidate after scoring.")
        return False

    # Post to Telegram
    try:
        posting.send_tool_post(
            title=best['title'],
            description=best['description'],
            pricing=best['pricing'],
            logo_url=best['logo_url'],
            more_info_url=best['source_url'],
            external_url=best.get('external_url'),
            tags=best.get('tags', [])
        )
        # Save to DB to prevent repetition
        db.save_post(best)
        logger.info("Posted: %s", best['title'])
        return True
    except Exception as e:
        logger.exception("Failed to post: %s", e)
        return False

# Send first post on startup
def startup_post():
    """Send post immediately when script runs"""
    logger.info("🚀 Bot started! Finding and posting a tool...")
    try:
        posted = post_once()
        if posted:
            logger.info("✅ Post sent successfully!")
        else:
            logger.info("ℹ️ No new tools to post")
    except Exception as e:
        logger.exception("❌ Failed to send post: %s", e)

@app.on_event("startup")
async def startup_event():
    startup_post()

@app.get("/")
def root():
    return {"ok": True, "service": "FutureTools Daily Poster", "status": "Running on-demand"}

@app.get("/healthz")
def health():
    return {"ok": True}

@app.get("/debug")
def debug_scraper(secret: str):
    """Debug endpoint to check scraper status"""
    if secret != ADMIN_SECRET or not ADMIN_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        # Test sitemap discovery
        sitemap_urls = scraper.get_sitemap_urls()
        tool_pages = scraper.discover_tool_pages()
        candidates = scraper.get_recent_candidates(limit=5)

        # Check database status
        posted_count = len(db.get_all_posted_urls())

        return {
            "sitemap_urls": sitemap_urls,
            "tool_pages_count": len(tool_pages),
            "sample_tool_pages": tool_pages[:10] if tool_pages else [],
            "candidates_found": len(candidates),
            "sample_candidates": candidates[:3] if candidates else [],
            "total_posted_in_db": posted_count,
            "config": {
                "source_url": config.SOURCE_BASE_URL
            }
        }
    except Exception as e:
        logger.exception("Debug endpoint error")
        return {"error": str(e), "traceback": str(e)}

@app.get("/post-now")
def post_now(secret: str = None):
    """Post a tool immediately - can be called without secret for convenience"""
    if secret and secret != ADMIN_SECRET and ADMIN_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")

    posted = post_once()
    return {"posted": posted, "message": "Tool posted!" if posted else "No new tools found"}

@app.get("/run-now")
def run_now(secret: str):
    """Legacy endpoint - redirects to post-now"""
    return post_now(secret)