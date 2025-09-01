
import os
import requests
from utils.scraper import scrape_giphy_channel
from utils.telegram_api import TelegramAPI
from utils.media import process_media
from utils.db import DB

# Set environment variables directly in the script
os.environ["BOT_TOKEN"] = "8169476976:AAHcM7_U1Rqr30S59krOg-ShYZXiSLYL-3w"
os.environ["TARGET_CHANNEL_ID"] = "-1003033487284"

BOT_TOKEN = os.getenv("BOT_TOKEN")
TARGET_CHANNEL_ID = os.getenv("TARGET_CHANNEL_ID")

def main():
    if not BOT_TOKEN or not TARGET_CHANNEL_ID:
        print("Error: Missing BOT_TOKEN or TARGET_CHANNEL_ID")
        return
    
    url = input("Enter Giphy user URL (e.g., https://giphy.com/@username or https://giphy.com/username): ").strip()
    
    if not url:
        print("Error: No URL provided")
        return
    
    try:
        db = DB("used_ids.db")
        tg = TelegramAPI(BOT_TOKEN)

        items, title = scrape_giphy_channel(url)
        new_items = [item for item in items if not db.is_used(item["id"])]

        print(f"Found {len(items)} total items, {len(new_items)} are new (not previously used)")

        if len(new_items) < 40:
            print(f"Warning: Only {len(new_items)} new items available, but need 40. Using all available new items.")
            if len(new_items) == 0:
                print("No new items found. All items from this source have been used.")
                return

        # Filter out suspicious items that look like placeholders
        filtered_items = []
        for item in new_items:
            # Skip items with suspicious IDs or URLs
            if any(skip in str(item).lower() for skip in ['transparent', 'pixel', 'comscore', 'fullstory', 'javascript']):
                continue
            if len(item["id"]) < 8:  # Skip very short IDs
                continue
            filtered_items.append(item)

        print(f"Filtered to {len(filtered_items)} valid items from {len(new_items)} total")
        
        # Take up to 40 new items for processing
        items_to_process = filtered_items[:40] if len(filtered_items) >= 40 else filtered_items
        sticker_files = []
        
        print(f"Processing {len(items_to_process)} items...")
        
        for i, item in enumerate(items_to_process):
            try:
                print(f"Processing item {i+1}/{len(items_to_process)}: {item['id']} ({'animated' if item.get('is_animated') else 'static'})...")
                
                # Pass animation info to process_media
                filepath = process_media(item["url"], item["id"], item.get('is_animated', False))
                
                if filepath and os.path.exists(filepath):
                    sticker_files.append(filepath)
                    db.mark_used(item["id"])
                    print(f"Successfully processed {item['id']} -> {filepath}")
                else:
                    print(f"Failed to create file for {item['id']}")
            except Exception as e:
                print(f"Failed to process {item['id']}: {e}")
                continue
        
        print(f"Successfully processed {len(sticker_files)} stickers:")
        video_count = sum(1 for f in sticker_files if f.endswith('.webm'))
        static_count = len(sticker_files) - video_count
        print(f"  - {video_count} video stickers")
        print(f"  - {static_count} static stickers")

        if not sticker_files:
            print("No stickers processed.")
            return

        print(f"Creating sticker pack with {len(sticker_files)} stickers...")
        base_name = f"{title.replace(' ', '_').lower()}_pack"
        
        # The actual name will be generated in create_or_update_pack method
        # We'll use a simple pattern here for the announcement
        import time
        timestamp = str(int(time.time()))[-6:]
        bot_id = BOT_TOKEN.split(':')[0]
        final_set_name = f"{base_name}_{timestamp}_by_bot{bot_id}"
        
        final_set_name = tg.create_or_update_pack(base_name, title + " @hardstickers", sticker_files)

        preview = sticker_files[0]
        tg.post_announcement(TARGET_CHANNEL_ID, title, final_set_name, preview)

        # Cleanup temp files but preserve database and important files
        print("Cleaning up temporary files...")
        
        # Clean up processed sticker files
        for f in sticker_files:
            try:
                os.remove(f)
                print(f"Removed: {f}")
            except Exception as e:
                print(f"Failed to remove {f}: {e}")
        
        # Clean up temp files with specific patterns
        import glob
        temp_patterns = ['*_temp.*', '*_input.*']
        
        for pattern in temp_patterns:
            temp_files = glob.glob(pattern)
            for temp_file in temp_files:
                try:
                    os.remove(temp_file)
                    print(f"Removed temp file: {temp_file}")
                except Exception as e:
                    print(f"Failed to remove temp file {temp_file}: {e}")
        
        print("Cleanup completed!")
        print("Successfully completed!")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
