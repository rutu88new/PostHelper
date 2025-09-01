
import asyncio
import logging
import os
from typing import Dict, List
import yaml
from urllib.parse import urljoin
from telegram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from .storage import Storage
from .scraper import fetch, parse_listing, parse_post
from .utils import sleep_safely

def setup_logging(data_dir: str, level: str = "INFO"):
    os.makedirs(data_dir, exist_ok=True)
    logfile = os.path.join(data_dir, "bot.log")
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(logfile, encoding="utf-8"),
            logging.StreamHandler()
        ]
    )

def load_config(path: str) -> Dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

async def run_once(cfg: Dict):
    base_url = cfg["scraper"]["base_url"].rstrip("/")
    max_pages = int(cfg["scraper"]["max_pages_per_category"])
    delay = float(cfg["scraper"]["request_delay_seconds"])
    timeout = int(cfg["scraper"]["http_timeout_seconds"])
    preferred_hosts = [h.lower() for h in cfg["scraper"]["preferred_hosts"]]
    include_all_mirrors = bool(cfg["scraper"]["include_all_mirrors"])
    max_preview_images = int(cfg["scraper"]["max_preview_images"])

    storage = Storage(cfg["storage"]["sqlite_path"])
    bot = Bot(token=cfg["telegram"]["bot_token"])

    from .poster import post_to_channel

    for cat in cfg["scraper"]["categories"]:
        for page in range(1, max_pages+1):
            list_url = urljoin(base_url, cat)
            if page > 1:
                list_url = list_url.rstrip("/") + f"/page/{page}/"
            logging.info(f"Listing: {list_url}")
            try:
                html = fetch(list_url, timeout)
            except Exception as e:
                logging.error(f"Failed to fetch listing {list_url}: {e}")
                continue
            items = parse_listing(base_url, list_url, html)
            logging.info(f"Found {len(items)} posts on listing page")
            if not items:
                logging.warning(f"No items found on {list_url}, site structure may have changed")
            
            # Process only the first new game found
            processed_new_game = False
            for post_url, title, date_text in items:
                if storage.seen(post_url):
                    logging.debug(f"Already seen {post_url}")
                    continue
                
                if processed_new_game:
                    logging.info(f"Skipping additional new posts - processing only one per run")
                    break
                
                logging.info(f"Processing new post: {title} - {post_url}")
                # Fetch and parse post
                try:
                    p_html = fetch(post_url, timeout)
                    payload = parse_post(base_url, post_url, p_html, preferred_hosts, max_preview_images=max_preview_images)
                    
                    # Use the extracted title from payload, fallback to listing title
                    scraped_title = payload.get("title", "").strip()
                    final_title = scraped_title if scraped_title and len(scraped_title) > 3 else title
                    final_date = payload.get("date") or date_text
                    
                    # Validate that we got useful data
                    if not final_title or len(final_title.strip()) < 3:
                        logging.warning(f"No valid title extracted for {post_url}, skipping")
                        continue
                    
                    # Log what we extracted for debugging
                    logging.info(f"Extracted title: '{final_title}'")
                    logging.info(f"Version: '{payload.get('version', 'N/A')}'")
                    if payload.get("description"):
                        logging.info(f"Description: '{payload['description'][:100]}...' ({len(payload['description'])} chars)")
                    else:
                        logging.warning(f"No description found for {post_url}")
                    if payload.get("tags"):
                        logging.info(f"Tags: {payload['tags']}")
                    if payload.get("preview_images"):
                        logging.info(f"Found {len(payload['preview_images'])} preview images")
                    else:
                        logging.warning(f"No preview images found for {post_url}")
                    
                    # Check download links
                    primary_links = payload.get("links", {}).get("primary", {})
                    logging.info(f"Download links found: Windows={bool(primary_links.get('windows'))}, Mac={bool(primary_links.get('mac'))}, Android={bool(primary_links.get('android'))}")
                    
                    has_download = (primary_links.get("windows") or 
                                  primary_links.get("android") or 
                                  primary_links.get("mac"))
                    
                    if not has_download:
                        logging.warning(f"No download links found for {post_url}, skipping")
                        continue
                    
                    storage.add_post(post_url, final_title, final_date, cat, payload, posted=0)
                    logging.info(f"Successfully stored post: {final_title}")
                    processed_new_game = True
                    
                except Exception as e:
                    logging.exception(f"Failed to parse post {post_url}: {e}")
                
                sleep_safely(delay)
            
            # If we processed a new game, stop checking other categories and pages
            if processed_new_game:
                logging.info("Processed one new game, stopping to avoid batch processing")
                break
        
        # If we processed a new game, stop checking other categories
        if processed_new_game:
            break

    # Post only one unposted item to avoid spam
    unposted_items = list(storage.get_unposted(limit=1))
    if unposted_items:
        url, payload = unposted_items[0]
        try:
            await post_to_channel(bot, cfg["telegram"]["channel_id"], payload, pin=bool(cfg["telegram"]["pin_post"]))
            storage.mark_posted(url)
            logging.info(f"Successfully posted to Telegram: {payload.get('title')}")
        except Exception as e:
            logging.exception(f"Failed to post {url}: {e}")
            # Mark as posted to prevent multiple attempts even on failure
            storage.mark_posted(url)
            # Clean up any downloaded images
            from .poster import cleanup_downloaded_images
            cleanup_downloaded_images(payload.get("preview_images", []))
    else:
        logging.info("No new games to post")
        # Clean up any orphaned images from failed extractions
        import os
        images_dir = os.path.join(os.path.dirname(__file__), "..", "data", "images")
        if os.path.exists(images_dir):
            from .poster import cleanup_downloaded_images
            orphaned_images = [os.path.join(images_dir, f) for f in os.listdir(images_dir) if f.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp'))]
            if orphaned_images:
                cleanup_downloaded_images(orphaned_images)
                logging.info(f"Cleaned up {len(orphaned_images)} orphaned images")

async def scheduler_mode(cfg: Dict):
    scheduler = AsyncIOScheduler()
    cron = cfg["runtime"]["schedule_cron"]
    scheduler.add_job(lambda: asyncio.create_task(run_once(cfg)), "cron",
                      **dict(zip(["minute","hour","day","month","day_of_week"], cron.split())))
    scheduler.start()
    logging.info("Scheduler started. Press Ctrl+C to exit.")
    try:
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        pass

def main():
    cfg = load_config(os.path.join(os.path.dirname(__file__), "..", "config.yaml"))
    data_dir = cfg["storage"]["data_dir"]
    setup_logging(data_dir, cfg["runtime"]["log_level"])
    if cfg["runtime"]["enable_scheduler"]:
        asyncio.run(scheduler_mode(cfg))
    else:
        asyncio.run(run_once(cfg))

if __name__ == "__main__":
    main()
