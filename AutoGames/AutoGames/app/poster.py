from __future__ import annotations
import logging
from typing import Dict, List, Optional
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.constants import ParseMode
from .utils import sanitize_for_html
import asyncio
import os
import glob

def cleanup_downloaded_images(image_paths: List[str]):
    """Clean up local downloaded images after successful posting"""
    for path in image_paths:
        if (path and 
            (path.startswith('/home/runner/workspace/') or 
             path.startswith('./data/') or 
             path.startswith('../data/')) and
            os.path.exists(path)):
            try:
                os.remove(path)
                logging.info(f"Cleaned up downloaded image: {path}")
            except Exception as e:
                logging.warning(f"Failed to cleanup image {path}: {e}")

    # Also cleanup any remaining files in images directory
    images_dir = os.path.join(os.path.dirname(__file__), '..', 'data', 'images')
    if os.path.exists(images_dir):
        try:
            remaining_files = [f for f in os.listdir(images_dir) if f.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp'))]
            for filename in remaining_files:
                file_path = os.path.join(images_dir, filename)
                try:
                    os.remove(file_path)
                    logging.info(f"Cleaned up remaining image: {filename}")
                except Exception as e:
                    logging.warning(f"Failed to cleanup remaining image {filename}: {e}")
        except Exception as e:
            logging.warning(f"Failed to list images directory: {e}")

def build_caption(payload: Dict) -> str:
    title = payload.get("title") or "New Game"
    version = payload.get("version") or ""
    desc = payload.get("description") or ""
    tags = payload.get("tags") or []
    links = payload.get("links", {}).get("primary", {})

    # New formatting as requested
    parts = []

    # Game name in ALL CAPS and BOLD (no underline)
    title_caps = title.upper()
    parts.append(f"<b>{sanitize_for_html(title_caps)}</b>")

    # Description with bold label
    if desc:
        parts.append(f"\n<b>Game's description:</b>")
        parts.append(sanitize_for_html(desc))

    # Version with bold label (separate paragraph after description)
    if version:
        parts.append(f"\n<b>Version:</b> {sanitize_for_html(version)}")

    # Tags with bold label (comma separated, no hashtags)
    if tags:
        # Clean tags and ensure proper HTML escaping
        clean_tags = []
        for tag in tags:
            clean_tag = sanitize_for_html(str(tag).strip())
            if clean_tag:
                clean_tags.append(clean_tag)

        if clean_tags:
            tag_line = ", ".join(clean_tags)
            parts.append(f"\n<b>Tags:</b> {tag_line}")

    # Add download links directly in caption - only show available platforms
    if links:
        download_links = []
        # Check each platform and only add if link exists
        if links.get("windows"):
            # Escape URL properly for HTML
            windows_url = links["windows"].replace('&', '&amp;')
            download_links.append(f'<a href="{windows_url}">🪟 Windows</a>')
        if links.get("mac"):
            mac_url = links["mac"].replace('&', '&amp;')
            download_links.append(f'<a href="{mac_url}">🍎 Mac</a>')
        if links.get("android"):
            android_url = links["android"].replace('&', '&amp;')
            download_links.append(f'<a href="{android_url}">🤖 Android</a>')

        if download_links:
            parts.append(f"\n<b>📥 Download:</b> {' | '.join(download_links)}")

    # Join all parts and ensure it's within Telegram's limit
    caption = "\n".join(parts)

    # Ensure caption length is within Telegram's limit
    if len(caption) > 1024:
        # Truncate safely without breaking HTML tags
        truncated = caption[:1000]  # Leave some room for "..."
        # Find the last complete sentence or line break
        last_period = truncated.rfind('.')
        last_newline = truncated.rfind('\n')
        cut_point = max(last_period, last_newline)
        if cut_point > 800:  # Only use if it's not too short
            truncated = truncated[:cut_point + 1]
        caption = truncated + "..."

    return caption

def build_keyboard(payload: Dict, include_all_mirrors: bool = False) -> InlineKeyboardMarkup:
    # Return empty keyboard since we're putting download links in text
    return InlineKeyboardMarkup([])

async def post_to_channel(bot: Bot, channel_id: str, payload: Dict, pin: bool = False):
    caption = build_caption(payload)
    kb = build_keyboard(payload, include_all_mirrors=False)
    image_paths = payload.get("preview_images") or []

    # Handle both local files and URLs - increase to 10 images
    max_images = 10
    media_items = []

    # First check what files actually exist in the images directory
    images_dir = os.path.join(os.path.dirname(__file__), '..', 'data', 'images')
    available_files = []
    if os.path.exists(images_dir):
        available_files = [f for f in os.listdir(images_dir) if f.endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp'))]
        logging.info(f"Available image files in directory: {available_files}")

    # If we have downloaded files, use those first
    if available_files:
        for filename in available_files[:max_images]:
            abs_path = os.path.join(images_dir, filename)
            try:
                with open(abs_path, 'rb') as f:
                    file_content = f.read()
                    media_items.append((file_content, filename))
                    logging.info(f"Using available local file: {abs_path}")
            except Exception as e:
                logging.error(f"Failed to read local file {abs_path}: {e}")
    else:
        # Fallback to processing the image_paths list
        for path in image_paths[:max_images]:
            if not path:
                continue

            # Handle local file paths
            if (path.startswith('/home/runner/workspace/') or 
                path.startswith('./data/') or 
                path.startswith('../data/')):

                # Convert relative paths to absolute - handle the ../ pattern correctly
                if path.startswith('../'):
                    # This is relative to the app/ directory, so go up one level
                    abs_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', path[3:]))
                elif path.startswith('./'):
                    abs_path = os.path.abspath(os.path.join(os.path.dirname(__file__), path[2:]))
                else:
                    abs_path = path

                # Also try alternative path constructions if file doesn't exist
                if not os.path.exists(abs_path):
                    # Try treating as relative to project root
                    alt_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'images', os.path.basename(abs_path)))
                    if os.path.exists(alt_path):
                        abs_path = alt_path
                        logging.info(f"Found file at alternative path: {alt_path}")

                # Check if file exists
                if os.path.exists(abs_path):
                    try:
                        with open(abs_path, 'rb') as f:
                            # Create InputMediaPhoto from file content
                            file_content = f.read()
                            filename = os.path.basename(abs_path)
                            media_items.append((file_content, filename))
                            logging.info(f"Using local file: {abs_path}")
                    except Exception as e:
                        logging.error(f"Failed to read local file {abs_path}: {e}")
                else:
                    logging.warning(f"Local file does not exist: {abs_path}")

            # Handle web URLs
            elif path.startswith('http://') or path.startswith('https://'):
                if ('imagetwist.com' in path or 
                    any(ext in path.lower() for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp'])):
                    media_items.append((path, None))
                    logging.info(f"Using web URL: {path}")

    logging.info(f"Prepared {len(media_items)} media items for Telegram")

    messages = None
    posting_successful = False

    try:
        if media_items and len(media_items) > 1:
            # Send as media group with multiple images
            media_list = []
            for i, (media_data, filename) in enumerate(media_items):
                try:
                    if filename:  # Local file
                        if i == 0:
                            media_list.append(InputMediaPhoto(media=media_data, caption=caption, parse_mode=ParseMode.HTML, filename=filename))
                        else:
                            media_list.append(InputMediaPhoto(media=media_data, filename=filename))
                    else:  # URL
                        if i == 0:
                            media_list.append(InputMediaPhoto(media=media_data, caption=caption, parse_mode=ParseMode.HTML))
                        else:
                            media_list.append(InputMediaPhoto(media=media_data))
                except Exception as e:
                    logging.warning(f"Failed to create media for item {i}: {e}")
                    continue

            # Only proceed if we have valid media
            if media_list:
                # Send all available images (up to 10) with optimized batching
                media_to_send = media_list[:10]  # Use all extracted images up to 10
                try:
                    messages = await bot.send_media_group(chat_id=channel_id, media=media_to_send, disable_notification=True)
                    logging.info(f"Successfully sent media group with {len(media_to_send)} images")
                    posting_successful = True
                except Exception as e:
                    logging.warning(f"Media group failed: {e}, trying smaller batch")
                    # Try with just 4 images
                    try:
                        smaller_media = media_list[:4]
                        messages = await bot.send_media_group(chat_id=channel_id, media=smaller_media, disable_notification=True)
                        logging.info(f"Successfully sent smaller media group with {len(smaller_media)} images")
                        posting_successful = True
                    except Exception:
                        logging.warning("All media group attempts failed, trying single image")
                        # Try single image fallback
                        try:
                            first_media, first_filename = media_items[0]
                            if first_filename:
                                msg = await bot.send_photo(
                                    chat_id=channel_id, 
                                    photo=first_media,
                                    caption=caption, 
                                    parse_mode=ParseMode.HTML, 
                                    disable_notification=True
                                )
                                messages = [msg]
                                logging.info("Successfully sent single image with caption")
                                posting_successful = True
                        except Exception as e:
                            logging.warning(f"Single image also failed: {e}")
        elif media_items:
            # Single image - send with caption
            try:
                media_data, filename = media_items[0]
                msg = await bot.send_photo(
                    chat_id=channel_id, 
                    photo=media_data, 
                    caption=caption, 
                    parse_mode=ParseMode.HTML, 
                    disable_notification=True
                )
                messages = [msg]
                logging.info("Successfully sent single image")
                posting_successful = True
            except Exception as e:
                logging.error(f"Single image failed: {e}")
                # Don't raise here, let it fall through to text fallback

        # Text fallback only if media posting failed
        if not posting_successful:
            msg = await bot.send_message(
                chat_id=channel_id, 
                text=caption, 
                parse_mode=ParseMode.HTML,
                reply_markup=kb,
                disable_notification=True
            )
            messages = [msg]
            logging.info("Successfully sent text message fallback")
            posting_successful = True

        # Pin the first message if requested and posting was successful
        if pin and messages and posting_successful:
            try:
                await bot.pin_chat_message(chat_id=channel_id, message_id=messages[0].message_id, disable_notification=True)
            except Exception as e:
                logging.warning(f"Failed to pin message: {e}")

        # Clean up downloaded images after successful posting
        if posting_successful:
            cleanup_downloaded_images(image_paths)

    except Exception as e:
        logging.error(f"Critical error during posting: {e}")
        # Final fallback attempt
        try:
            msg = await bot.send_message(
                chat_id=channel_id, 
                text=caption, 
                parse_mode=ParseMode.HTML,
                disable_notification=True
            )
            logging.info("Successfully sent final fallback text message")
            posting_successful = True
            # Still clean up on successful fallback
            cleanup_downloaded_images(image_paths)
        except Exception as fallback_error:
            logging.error(f"All posting attempts failed: {fallback_error}")
            # Clean up images even on complete failure
            cleanup_downloaded_images(image_paths)
            raise

    if not posting_successful:
        # Clean up images even on complete failure
        cleanup_downloaded_images(image_paths)
        raise Exception("All posting attempts failed")