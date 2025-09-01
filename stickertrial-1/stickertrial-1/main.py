import os
import random
from pathlib import Path
from config import CATEGORIES, SITES, CHANNEL_USERNAME, ANNOUNCEMENT_CHANNEL_ID
from db import init_db, mark_used, already_used_hash
from scraper import scrape_sites
from processor import process_gif
from telegram_bot import create_pack, add_to_pack, post_preview, announce_new_pack

STICKER_DIR = Path("stickers")
STICKER_DIR.mkdir(exist_ok=True)

def cleanup_stickers(sticker_files):
    """Clean up all sticker files after pack creation"""
    print("🗑️ Cleaning up temporary sticker files...")
    for sticker_file in sticker_files:
        try:
            if sticker_file.exists():
                sticker_file.unlink()
                print(f"🗑️ Deleted: {sticker_file.name}")
        except Exception as e:
            print(f"⚠️ Failed to delete {sticker_file.name}: {e}")

def main():
    init_db()

    print("🚀 Starting FAST VIDEO scraping for sticker pack creation...")
    print("⚡ Using lightweight HTTP requests approach - NO BROWSER")

    try:
        # Fast scraping using only HTTP requests
        selected_gifs, category = scrape_sites(SITES, target_count=80)
    except Exception as e:
        print(f"❌ Scraping failed: {e}")
        print("🔄 Using backup URLs...")
        from scraper import get_working_urls
        selected_gifs = get_working_urls()
        category = random.choice(CATEGORIES)
        print(f"✅ Using {len(selected_gifs)} backup URLs for category: {category}")

    target_stickers = 40

    if len(selected_gifs) < target_stickers:
        print(f"❌ ERROR: Only found {len(selected_gifs)} VIDEO GIFs from {category} category, need at least {target_stickers}")
        return

    print(f"✅ Found {len(selected_gifs)} VIDEO GIFs from {category} category!")
    print(f"Processing videos for sticker pack (targeting {target_stickers} successful conversions)...")

    # Use the scraped category for pack naming
    pack_num = random.randint(1, 9999)

    # Get bot username from Telegram API
    bot_token = os.getenv("BOT_TOKEN")
    import requests
    response = requests.get(f"https://api.telegram.org/bot{bot_token}/getMe")
    bot_username = response.json()["result"]["username"]

    # Clean category name for valid sticker pack naming
    clean_category = category.lower().replace('-', '').replace(' ', '_').replace('_', '')
    shortname = f"{clean_category}_{pack_num}_by_{bot_username}"
    title = f"{category.title().replace('-', ' ')} @hardstickers"

    sticker_files = []
    processed_count = 0
    gif_index = 0
    processed_hashes = set()

    # Keep trying until we get exactly 40 processed stickers
    while processed_count < target_stickers and gif_index < len(selected_gifs):
        try:
            gif_url = selected_gifs[gif_index]
            print(f"\n🎬 Processing VIDEO GIF {gif_index+1}/{len(selected_gifs)}: {gif_url[:60]}...")

            # Use .webm extension for video stickers initially
            out_path = STICKER_DIR / f"sticker_{processed_count}.webm"
            phash = process_gif(gif_url, out_path)

            # Check for duplicates using hash
            hash_str = str(phash)
            if hash_str in processed_hashes or already_used_hash(hash_str):
                print(f"⚠️ Duplicate detected, skipping...")
                if out_path.exists():
                    out_path.unlink()
                gif_index += 1
                continue

            # Mark as used and add to processed set
            mark_used(gif_url, hash_str)
            processed_hashes.add(hash_str)
            sticker_files.append(out_path)
            processed_count += 1
            print(f"✅ Success! {processed_count}/{target_stickers} videos processed")

        except Exception as e:
            print(f"❌ Failed to process VIDEO GIF {gif_index+1}: {e}")
            print(f"⏭️ Skipping and continuing with next video...")

        gif_index += 1

    if processed_count < target_stickers:
        print(f"⚠️ Only processed {processed_count} video stickers, need exactly {target_stickers}")
        print("This may be due to many duplicates or processing failures.")

        if processed_count < 20:
            print("❌ Not enough stickers to create a meaningful pack")
            cleanup_stickers(sticker_files)
            return

    if not sticker_files:
        print("❌ ERROR: No video stickers processed successfully")
        return

    print(f"\n🎯 Creating Telegram sticker pack '{title}' with {len(sticker_files)} stickers...")

    # Create the pack with first sticker
    pack_created = create_pack(shortname, title, sticker_files[0])

    if not pack_created:
        print("❌ Failed to create sticker pack! Check bot permissions and try again.")
        cleanup_stickers(sticker_files)
        return

    print("✅ Sticker pack created successfully!")

    # Add remaining stickers with enhanced error handling
    successful_adds = 0
    failed_stickers = []

    for i, sticker_file in enumerate(sticker_files[1:], 1):
        print(f"📤 Adding sticker {i+1}/{len(sticker_files)-1} to pack...")

        # Retry mechanism for failed stickers
        success = False
        retry_count = 0
        max_retries = 2

        while not success and retry_count < max_retries:
            success = add_to_pack(shortname, sticker_file)
            if success:
                successful_adds += 1
                print(f"✅ Added sticker {i+1}")
                break
            else:
                retry_count += 1
                if retry_count < max_retries:
                    print(f"🔄 Retrying sticker {i+1} (attempt {retry_count + 1}/{max_retries})...")
                else:
                    print(f"❌ Failed to add sticker {i+1} after {max_retries} attempts")
                    failed_stickers.append(sticker_file)

    total_successful = successful_adds + 1  # +1 for the first sticker

    print(f"\n📊 Pack creation summary:")
    print(f"   • Total stickers processed: {len(sticker_files)}")
    print(f"   • Successfully added to pack: {total_successful}")
    print(f"   • Failed to add: {len(failed_stickers)}")

    # Share pack in channel if configured
    if CHANNEL_USERNAME:
        post_preview(shortname, CHANNEL_USERNAME)
        print(f"📤 Shared pack in {CHANNEL_USERNAME}")

    # Announce in configured announcement channel
    announce_new_pack(shortname, category)

    cleanup_stickers(sticker_files)
    print(f"✅ Process completed!")
    print(f"📦 Sticker pack: https://t.me/addstickers/{shortname}")

if __name__ == "__main__":
    main()