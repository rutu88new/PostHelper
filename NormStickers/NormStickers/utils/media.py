import requests
from PIL import Image
from io import BytesIO
import os
import subprocess

def process_media(url, gid, is_animated=False):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        print(f"Downloading {'animated' if is_animated else 'static'}: {url}")
        r = requests.get(url, stream=True, headers=headers, timeout=30)
        if r.status_code != 200:
            raise Exception(f"Failed to download media. Status code: {r.status_code}")

        # Check if we got actual content
        content_type = r.headers.get('content-type', '').lower()
        print(f"Content type: {content_type}")

        # Check file size - skip very small files (likely placeholders)
        min_size = 5000 if is_animated else 1000  # Animated files should be larger
        if len(r.content) < min_size:
            raise Exception(f"File too small ({len(r.content)} bytes), likely not a real media file")

        # Determine file extension based on content and URL
        if '.mp4' in url.lower() or 'video/mp4' in content_type:
            original_ext = '.mp4'
        elif '.webp' in url.lower() or 'webp' in content_type:
            original_ext = '.webp'
        else:
            original_ext = '.gif'

        # Save the original file for debugging
        temp_file = f"{gid}_temp{original_ext}"
        with open(temp_file, 'wb') as f:
            f.write(r.content)

        print(f"Saved original file: {temp_file} ({len(r.content)} bytes)")

        # Process based on type
        if is_animated and ('.mp4' in url.lower() or '.gif' in url.lower()):
            return process_video_sticker(r.content, gid, original_ext)
        else:
            return process_static_sticker(r.content, gid)

    except requests.RequestException as e:
        raise Exception(f"Network error downloading media: {e}")
    except Exception as e:
        raise Exception(f"Error processing media {gid}: {e}")

def process_static_sticker(content, gid):
    """Convert content to static PNG sticker for Telegram"""
    try:
        # Handle both static and animated images
        img_data = BytesIO(content)

        try:
            img = Image.open(img_data)

            # For animated images, take the first frame
            if hasattr(img, 'is_animated') and img.is_animated:
                img.seek(0)  # Go to first frame
                img = img.copy()  # Copy the frame
                print(f"Extracted first frame from animated image")

        except Exception as e:
            raise Exception(f"Failed to open image: {e}")

        # Convert to RGBA for PNG output
        if img.mode != 'RGBA':
            if img.mode == 'P':
                # Convert palette mode to RGBA to preserve transparency
                img = img.convert('RGBA')
            else:
                img = img.convert('RGBA')

        # Resize to fit Telegram sticker requirements (max 512x512, min 100px on one side)
        width, height = img.size

        # Calculate scale to fit within 512x512 while maintaining aspect ratio
        scale = min(512/width, 512/height)

        # Ensure minimum size (at least 100px on one side)
        if max(width * scale, height * scale) < 100:
            scale = max(100/width, 100/height)

        new_width = int(width * scale)
        new_height = int(height * scale)

        # Resize the image
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

        print(f"Resized from {width}x{height} to {new_width}x{new_height}")

        # Save as PNG
        out_path = f"{gid}.png"
        img.save(out_path, "PNG", optimize=True)

        # Verify file was created and has reasonable size
        if not os.path.exists(out_path):
            raise Exception(f"Failed to create output file: {out_path}")

        file_size = os.path.getsize(out_path)
        if file_size == 0:
            raise Exception(f"Output file is empty: {out_path}")

        print(f"Successfully processed static sticker {gid}: {file_size} bytes")
        return out_path

    except Exception as e:
        raise Exception(f"Error processing static sticker {gid}: {e}")
def process_video_sticker(content, gid, original_ext):
    """Convert content to video sticker for Telegram (WebM format)"""
    try:
        # Save original file
        input_file = f"{gid}_input{original_ext}"
        with open(input_file, 'wb') as f:
            f.write(content)
        
        # If it's a GIF, we need special handling for transparency
        if original_ext == '.gif':
            print(f"Processing GIF with transparency preservation...")

        # Output WebM file for Telegram video stickers
        output_file = f"{gid}.webm"

        # Get video duration and file size
        duration_cmd = [
            'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
            '-of', 'default=noprint_wrappers=1:nokey=1', input_file
        ]

        try:
            duration_result = subprocess.run(duration_cmd, capture_output=True, text=True, timeout=30)
            duration = float(duration_result.stdout.strip()) if duration_result.stdout.strip() else 3.0
        except:
            duration = 3.0  # Default duration

        # Check if file needs compression (3MB limit for video stickers)
        input_size = len(content)
        max_size = 3 * 1024 * 1024  # 3MB
        needs_compression = input_size > max_size or duration > 3.0

        # For GIFs, use a different approach that better preserves transparency
        if original_ext == '.gif':
            print("Using GIF-optimized conversion for transparency...")
            
            # GIF to WebM with transparency preservation
            ffmpeg_cmd = [
                'ffmpeg', '-y',
                '-i', input_file,
                '-c:v', 'libvpx-vp9',
                '-crf', '25',  # Higher quality for transparency
                '-b:v', '300k',
                '-vf', 'scale=512:512:force_original_aspect_ratio=decrease,pad=512:512:(ow-iw)/2:(oh-ih)/2:color=0x00000000',
                '-t', '3',
                '-an',
                '-pix_fmt', 'yuva420p',  # Essential for transparency
                '-f', 'webm',
                output_file
            ]
            
            try:
                result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=60)
                if result.returncode == 0 and os.path.exists(output_file):
                    file_size = os.path.getsize(output_file)
                    if file_size <= max_size and file_size > 1000:
                        print(f"GIF conversion successful: {file_size} bytes with transparency")
                        os.remove(input_file)
                        return output_file
                print(f"GIF conversion failed: {result.stderr}")
            except Exception as e:
                print(f"GIF conversion error: {e}")
        
        # Convert to WebM with VP9 codec for Telegram video stickers
        if needs_compression:
            print(f"Video needs compression/optimization...")

            # Try different compression levels with Telegram-compliant settings
            compression_levels = [
                {'crf': 30, 'bitrate': '200k', 'size': '512'},
                {'crf': 35, 'bitrate': '150k', 'size': '512'},
                {'crf': 40, 'bitrate': '100k', 'size': '320'},
                {'crf': 45, 'bitrate': '80k', 'size': '320'}
            ]

            for level in compression_levels:
                try:
                    print(f"Trying compression: CRF={level['crf']}, bitrate={level['bitrate']}, size={level['size']}")

                    # Telegram video sticker requirements:
                    # - WebM format with VP9 codec
                    # - Max 3MB, max 3 seconds
                    # - Square aspect ratio (we pad to make it square)
                    # - No audio
                    ffmpeg_cmd = [
                        'ffmpeg', '-y',
                        '-i', input_file,
                        '-c:v', 'libvpx-vp9',
                        '-crf', str(level['crf']),
                        '-b:v', level['bitrate'],
                        '-maxrate', level['bitrate'],
                        '-bufsize', str(int(level['bitrate'].replace('k', '')) * 2) + 'k',
                        '-vf', f'scale={level["size"]}:{level["size"]}:force_original_aspect_ratio=decrease,pad={level["size"]}:{level["size"]}:(ow-iw)/2:(oh-ih)/2:color=0x00000000',
                        '-t', '3',  # Max 3 seconds for Telegram
                        '-an',  # Remove audio (required for stickers)
                        '-pix_fmt', 'yuva420p',  # Use alpha-supporting pixel format for transparency
                        '-auto-alt-ref', '0',  # Disable alt-ref frames for better compatibility
                        '-lag-in-frames', '0'  # Reduce encoding delay
                        '-threads', '2',
                        '-deadline', 'good',
                        '-cpu-used', '2',
                        '-row-mt', '1',
                        '-f', 'webm',  # Force WebM format
                        output_file
                    ]

                    result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=60)

                    if result.returncode == 0 and os.path.exists(output_file):
                        file_size = os.path.getsize(output_file)
                        print(f"Compression result: {file_size} bytes")

                        # Verify it meets Telegram requirements
                        if file_size <= max_size and file_size > 1000:  # At least 1KB
                            # Verify duration and codec
                            verify_cmd = [
                                'ffprobe', '-v', 'error', '-show_entries',
                                'format=duration:stream=codec_name,width,height',
                                '-of', 'csv=p=0', output_file
                            ]

                            try:
                                verify_result = subprocess.run(verify_cmd, capture_output=True, text=True, timeout=10)
                                if verify_result.returncode == 0:
                                    lines = verify_result.stdout.strip().split('\n')
                                    duration_line = [l for l in lines if 'duration' in l or l.replace('.', '').isdigit()]
                                    if duration_line:
                                        duration = float(duration_line[0].split(',')[0])
                                        if duration <= 3.1:  # Allow small margin
                                            print(f"Valid video sticker created: {file_size} bytes, {duration:.2f}s")
                                            os.remove(input_file)
                                            return output_file
                            except:
                                # If verification fails but file exists and is right size, accept it
                                print(f"Verification failed but file looks good: {file_size} bytes")
                                os.remove(input_file)
                                return output_file

                        if file_size > max_size:
                            print(f"Still too large: {file_size} bytes")
                            try:
                                os.remove(output_file)
                            except:
                                pass
                    else:
                        print(f"FFmpeg failed: {result.stderr}")

                except Exception as e:
                    print(f"Compression error: {e}")
                    continue
        else:
            print("Trying optimized processing for small file...")
            # For smaller files, use optimized settings to ensure Telegram compliance
            ffmpeg_cmd = [
                'ffmpeg', '-y',
                '-i', input_file,
                '-c:v', 'libvpx-vp9',
                '-crf', '30',
                '-b:v', '250k',
                '-maxrate', '250k',
                '-bufsize', '500k',
                '-vf', 'scale=512:512:force_original_aspect_ratio=decrease,pad=512:512:(ow-iw)/2:(oh-ih)/2:color=0x00000000',
                '-t', '3',  # Max 3 seconds
                '-an',  # Remove audio
                '-pix_fmt', 'yuva420p',  # Use alpha-supporting pixel format for transparency
                '-auto-alt-ref', '0',  # Disable alt-ref frames for better compatibility
                '-lag-in-frames', '0'  # Reduce encoding delay
                '-deadline', 'good',
                '-cpu-used', '1',
                '-threads', '2',
                '-f', 'webm',  # Force WebM format
                output_file
            ]

            try:
                result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=30)
                if result.returncode == 0 and os.path.exists(output_file):
                    file_size = os.path.getsize(output_file)
                    print(f"Optimized processing successful: {file_size} bytes")

                    if file_size <= max_size:
                        os.remove(input_file)
                        return output_file
                else:
                    print(f"Optimized processing failed: {result.stderr}")
            except Exception as e:
                print(f"Optimized processing error: {e}")

        # If we get here, all attempts failed
        print("All video processing attempts failed, converting to static sticker")
        try:
            if os.path.exists(output_file):
                os.remove(output_file)
            os.remove(input_file)
        except:
            pass
        return process_static_sticker(content, gid)

    except Exception as e:
        print(f"Error creating video sticker {gid}: {e}")
        # Fall back to static sticker
        return process_static_sticker(content, gid)