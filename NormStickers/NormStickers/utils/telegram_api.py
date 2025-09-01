import requests
import time
import os
import subprocess
from PIL import Image, ImageDraw, ImageFont

class TelegramAPI:
    def __init__(self, token):
        self.token = token
        self.base_url = f"https://api.telegram.org/bot{token}"

        # Get bot info to extract bot ID and username
        try:
            response = requests.get(f"{self.base_url}/getMe", timeout=30)
            if response.status_code == 200:
                bot_info = response.json()
                if bot_info.get('ok'):
                    self.bot_username = bot_info['result']['username']
                    self.bot_id = str(bot_info['result']['id'])
                    print(f"Bot info: @{self.bot_username} (ID: {self.bot_id})")
                else:
                    raise Exception(f"Failed to get bot info: {bot_info}")
            else:
                raise Exception(f"HTTP error getting bot info: {response.status_code}")
        except Exception as e:
            print(f"Warning: Could not get bot info: {e}")
            # Fallback to extract from token
            self.bot_id = token.split(':')[0]
            self.bot_username = f"bot{self.bot_id}"

    def create_or_update_pack(self, base_name, title, sticker_files):
        try:
            # Generate a unique set name
            import time
            timestamp = str(int(time.time()))[-6:]

            # Clean base name to be safe for Telegram
            safe_base = ''.join(c for c in base_name if c.isalnum() or c == '_').lower()
            if not safe_base:
                safe_base = "giphy_pack"

            # Separate video and static stickers
            video_stickers = [f for f in sticker_files if f.endswith('.webm')]
            static_stickers = [f for f in sticker_files if f.endswith('.png')]
            
            print(f"Separated stickers: {len(video_stickers)} video, {len(static_stickers)} static")
            
            # Create separate packs for video and static stickers
            created_packs = []
            
            # Create video sticker pack if we have video stickers
            if video_stickers:
                video_set_name = f"{safe_base}_video_{timestamp}_by_{self.bot_username}"
                video_pack = self._create_single_type_pack(video_set_name, f"{title} (Video)", video_stickers, True)
                if video_pack:
                    created_packs.append(video_pack)
            
            # Create static sticker pack if we have static stickers
            if static_stickers:
                static_set_name = f"{safe_base}_static_{timestamp}_by_{self.bot_username}"
                static_pack = self._create_single_type_pack(static_set_name, f"{title} (Static)", static_stickers, False)
                if static_pack:
                    created_packs.append(static_pack)
            
            # Return the first successfully created pack name
            return created_packs[0] if created_packs else None

        except Exception as e:
            print(f"Error creating sticker pack: {e}")
            return None

    def _create_single_type_pack(self, set_name, title, sticker_files, is_video):
        """Create a sticker pack with uniform sticker type"""
        try:
            print(f"Creating {'video' if is_video else 'static'} sticker pack: {set_name}")
            
            # Use admin user ID as the pack owner (can make changes to sticker packs)
            user_id = 5803122033
            
            for i, sticker_file in enumerate(sticker_files):
                if not os.path.exists(sticker_file):
                    print(f"Skipping missing file: {sticker_file}")
                    continue

                print(f"Processing sticker {i+1}/{len(sticker_files)}: {sticker_file}")

                try:
                    with open(sticker_file, 'rb') as f:
                        # Read file content to verify it's valid
                        file_content = f.read()
                        if len(file_content) < 100:  # File too small
                            print(f"Skipping file {sticker_file} - too small ({len(file_content)} bytes)")
                            continue

                        f.seek(0)  # Reset file pointer

                        if is_video:
                            # For video stickers, use webm_sticker parameter
                            files = {'webm_sticker': (os.path.basename(sticker_file), f, 'video/webm')}
                        else:
                            # For static stickers, use png_sticker parameter
                            files = {'png_sticker': (os.path.basename(sticker_file), f, 'image/png')}

                        if i == 0:
                            # Create new sticker set with first sticker
                            print(f"Creating new {'video' if is_video else 'static'} sticker set")

                            # Don't use sticker_type parameter - it's not supported in createNewStickerSet
                            data = {
                                'user_id': user_id,
                                'name': set_name,
                                'title': title,
                                'emojis': '😄'  # Default emoji
                            }

                            response = requests.post(
                                f"{self.base_url}/createNewStickerSet",
                                data=data,
                                files=files,
                                timeout=90
                            )
                        else:
                            # Add sticker to existing set
                            print(f"Adding {'video' if is_video else 'static'} sticker to existing set")

                            data = {
                                'user_id': user_id,
                                'name': set_name,
                                'emojis': '😄'
                            }

                            response = requests.post(
                                f"{self.base_url}/addStickerToSet",
                                data=data,
                                files=files,
                                timeout=90
                            )

                    print(f"API Response: {response.json()}")

                    if not response.json().get('ok'):
                        error_desc = response.json().get("description", "Unknown error")
                        print(f"API Error: {error_desc}")

                        # Handle specific errors
                        if "STICKERSET_INVALID" in error_desc or "invalid sticker set name" in error_desc:
                            print("Sticker set name is invalid, trying with different name...")
                            # Try with simpler name
                            import random
                            random_id = random.randint(1000, 9999)
                            new_set_name = f"pack_{random_id}_by_{self.bot_username}"
                            print(f"Retrying with new name: {new_set_name}")
                            return self._create_single_type_pack(new_set_name, title, sticker_files, is_video)
                        elif "STICKERSET_NOT_MODIFIED" in error_desc:
                            print("Sticker already exists in set, skipping...")
                            continue
                        elif "USER_NOT_FOUND" in error_desc:
                            print("User ID not found - check if the user ID is correct")
                            return None
                        elif "STICKER_PNG_DIMENSIONS" in error_desc or "STICKER_WEBM_DIMENSIONS" in error_desc:
                            print("Sticker dimensions are invalid")
                            continue
                        elif "unsupported sticker type" in error_desc:
                            print("Sticker type not supported - trying fallback format")
                            if is_video:
                                # Convert video to static fallback
                                print("Converting video to static fallback...")
                                continue
                            else:
                                continue

                        # If first sticker fails, stop the process
                        if i == 0:
                            print("First sticker failed, stopping pack creation")
                            return None
                    else:
                        print(f"Successfully {'created' if i == 0 else 'added'} sticker!")

                    # Add small delay between requests
                    time.sleep(1)

                except Exception as e:
                    print(f"Error processing sticker {sticker_file}: {e}")
                    continue

            print(f"Successfully created pack: {set_name}")
            return set_name

        except Exception as e:
            print(f"Error creating single type pack: {e}")
            return None

    def post_announcement(self, channel_id, pack_title, set_name, preview_file):
        try:
            caption = f"*New Sticker Pack Released!*\n{pack_title}\nSubscribe for more 🙂"

            keyboard = {
                "inline_keyboard": [[
                    {"text": "View the pack", "url": f"https://t.me/addstickers/{set_name}"}
                ]]
            }

            # Check if preview is video or static
            is_video = preview_file.endswith('.webm')

            # Add watermark to the preview file
            watermarked_preview_file = self.add_watermark_to_preview(preview_file, is_video)

            with open(watermarked_preview_file, 'rb') as f:
                if is_video:
                    # Send as animation without file name to show as open animation
                    files = {'animation': ('animation.mp4', f, 'video/mp4')}
                    endpoint = "sendAnimation"
                else:
                    # Send as photo for static stickers to show as open image
                    files = {'photo': ('preview.jpg', f, 'image/jpeg')}
                    endpoint = "sendPhoto"

                data = {
                    'chat_id': channel_id,
                    'caption': caption,
                    'parse_mode': 'Markdown',
                    'reply_markup': str(keyboard).replace("'", '"')
                }

                response = requests.post(
                    f"{self.base_url}/{endpoint}",
                    data=data,
                    files=files,
                    timeout=60
                )

            print(f"Posting {'video' if is_video else 'static'} preview to channel: {channel_id}")
            print(f"Announcement Response: {response.json()}")
            
            # Clean up watermarked preview file after posting
            try:
                if watermarked_preview_file and watermarked_preview_file != preview_file:
                    os.remove(watermarked_preview_file)
                    print(f"Cleaned up watermarked preview: {watermarked_preview_file}")
            except Exception as cleanup_error:
                print(f"Failed to clean up watermarked preview: {cleanup_error}")

        except Exception as e:
            print(f"Error posting announcement: {e}")
            # Clean up watermarked file even if posting fails
            try:
                if 'watermarked_preview_file' in locals() and watermarked_preview_file and watermarked_preview_file != preview_file:
                    os.remove(watermarked_preview_file)
                    print(f"Cleaned up watermarked preview after error: {watermarked_preview_file}")
            except:
                pass

    def add_watermark_to_preview(self, preview_file, is_video=False):
        """Add watermark to preview file"""
        try:
            watermark_text = "@hardstickers"

            if is_video:
                # Add watermark to video using ffmpeg
                output_file = f"watermarked_{os.path.basename(preview_file)}"

                ffmpeg_cmd = [
                    'ffmpeg', '-y',
                    '-i', preview_file,
                    '-vf', f"drawtext=text='{watermark_text}':fontsize=24:fontcolor=black@0.5:x=w-tw-10:y=h-th-10",
                    '-c:a', 'copy',
                    output_file
                ]

                try:
                    result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=30)
                    if result.returncode == 0 and os.path.exists(output_file):
                        print(f"Added watermark to video preview: {output_file}")
                        return output_file
                except Exception as e:
                    print(f"Error adding video watermark: {e}")

                # Return original if watermarking fails
                return preview_file
            else:
                # Add watermark to static image using PIL
                output_file = f"watermarked_{os.path.basename(preview_file)}"

                try:
                    with Image.open(preview_file) as img:
                        # Convert to RGBA for transparency support
                        if img.mode != 'RGBA':
                            img = img.convert('RGBA')

                        # Create a transparent overlay
                        overlay = Image.new('RGBA', img.size, (255, 255, 255, 0))
                        draw = ImageDraw.Draw(overlay)

                        # Try to use a system font, fallback to default
                        try:
                            # Try common system fonts
                            font_paths = [
                                '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
                                '/System/Library/Fonts/Arial.ttf',
                                '/Windows/Fonts/arial.ttf'
                            ]
                            font = None
                            for font_path in font_paths:
                                if os.path.exists(font_path):
                                    font = ImageFont.truetype(font_path, 20)
                                    break
                            if font is None:
                                font = ImageFont.load_default()
                        except:
                            font = ImageFont.load_default()

                        # Get text size and position (bottom-right corner)
                        bbox = draw.textbbox((0, 0), watermark_text, font=font)
                        text_width = bbox[2] - bbox[0]
                        text_height = bbox[3] - bbox[1]

                        x = img.width - text_width - 10
                        y = img.height - text_height - 10

                        # Draw watermark with black color and 50% opacity (127 out of 255)
                        draw.text((x, y), watermark_text, font=font, fill=(0, 0, 0, 127))

                        # Composite the overlay onto the original image
                        watermarked = Image.alpha_composite(img, overlay)

                        # Convert back to RGB if needed and save
                        if watermarked.mode == 'RGBA':
                            # Create white background
                            background = Image.new('RGB', watermarked.size, (255, 255, 255))
                            background.paste(watermarked, mask=watermarked.split()[-1])
                            watermarked = background

                        watermarked.save(output_file, 'JPEG', quality=95)
                        print(f"Added watermark to static preview: {output_file}")
                        return output_file

                except Exception as e:
                    print(f"Error adding static watermark: {e}")

                # Return original if watermarking fails
                return preview_file

        except Exception as e:
            print(f"Error in watermark process: {e}")
            return preview_file