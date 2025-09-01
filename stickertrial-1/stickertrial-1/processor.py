
import requests
import io
import subprocess
import tempfile
import os
from PIL import Image
import imagehash
from pathlib import Path

def process_gif(url, out_path):
    """Process video/GIF URL and convert to video sticker format with advanced handling"""
    try:
        print(f"⏳ Downloading: {url[:60]}...")
        
        # Download the video/gif file
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Referer': 'https://www.redgifs.com/',
        }
        
        response = requests.get(url, headers=headers, timeout=30, stream=True)
        response.raise_for_status()
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as temp_file:
            downloaded = 0
            for chunk in response.iter_content(chunk_size=8192):
                temp_file.write(chunk)
                downloaded += len(chunk)
                # Stop if file gets extremely big (200MB)
                if downloaded > 200 * 1024 * 1024:
                    raise Exception("Download exceeded 200MB limit")
            temp_input = temp_file.name

        try:
            print(f"🔄 Converting to video sticker...")
            
            # Get video duration first
            duration_cmd = [
                'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                '-of', 'default=noprint_wrappers=1:nokey=1', temp_input
            ]
            
            try:
                duration_result = subprocess.run(duration_cmd, capture_output=True, text=True, timeout=10)
                duration = float(duration_result.stdout.strip()) if duration_result.returncode == 0 else 3.0
            except:
                duration = 3.0
            
            # Determine processing strategy
            file_size_mb = downloaded / (1024 * 1024)
            is_long_video = duration > 3.0
            
            # Strategy 1: Try ultra-aggressive compression first
            success = try_ultra_compression(temp_input, out_path, file_size_mb, is_long_video)
            
            # Strategy 2: If still failing, split into chunks and use best chunk
            if not success:
                print("🔄 Ultra compression failed, trying video splitting...")
                success = try_video_splitting(temp_input, out_path, duration)
            
            # No fallback - must be video only
            if not success:
                raise Exception("Video processing failed completely")
            
            # Generate hash for deduplication (use first frame)
            phash = generate_video_hash(out_path)
                
        finally:
            # Clean up temp file immediately
            try:
                os.unlink(temp_input)
            except:
                pass
                
        print(f"✅ Converted to video sticker: {out_path}")
        return phash
        
    except Exception as e:
        print(f"❌ Error processing video: {e}")
        raise e

def try_ultra_compression(temp_input, out_path, file_size_mb, is_long_video):
    """Try ultra-aggressive compression settings"""
    try:
        # High quality settings with smart compression
        if file_size_mb > 30 or is_long_video:
            # High quality compression for large/long files - maintain aspect ratio within 512px limit
            cmd = [
                'ffmpeg', '-i', temp_input,
                '-t', '2.8',  # Slightly longer for better content
                '-vf', 'scale=if(gte(iw\\,ih)\\,512\\,-2):if(lt(iw\\,ih)\\,512\\,-2),fps=24',
                '-c:v', 'libvpx-vp9',
                '-b:v', '600k',  # Higher bitrate for better quality
                '-crf', '32',   # Better quality setting
                '-quality', 'good',  # Better quality mode
                '-speed', '4',
                '-g', '120',    # Larger keyframe interval for efficiency
                '-an',          # No audio
                '-f', 'webm',
                '-threads', '6',
                '-auto-alt-ref', '1',
                '-lag-in-frames', '25',
                '-y', str(out_path)
            ]
        else:
            # Premium quality compression - maintain aspect ratio within 512px limit
            cmd = [
                'ffmpeg', '-i', temp_input,
                '-t', '3',
                '-vf', 'scale=if(gte(iw\\,ih)\\,512\\,-2):if(lt(iw\\,ih)\\,512\\,-2),fps=30',
                '-c:v', 'libvpx-vp9',
                '-b:v', '800k',  # Higher bitrate for premium quality
                '-crf', '28',    # High quality setting
                '-quality', 'good',
                '-speed', '2',   # Slower encoding for better quality
                '-an',
                '-f', 'webm',
                '-threads', '6',
                '-auto-alt-ref', '1',
                '-lag-in-frames', '25',
                '-y', str(out_path)
            ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        
        if result.returncode == 0:
            # Check if file size is acceptable (under 512KB for Telegram video stickers)
            if os.path.getsize(out_path) < 512 * 1024:
                return True
            else:
                print(f"⚠️ File still too large after compression: {os.path.getsize(out_path)/1024:.1f}KB")
                return False
        else:
            print(f"FFmpeg ultra compression failed: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"Ultra compression error: {e}")
        return False

def try_video_splitting(temp_input, out_path, duration):
    """Split video into chunks and use the best 2-second segment"""
    try:
        # Create multiple 2-second segments and pick the middle one
        num_segments = max(2, int(duration / 2))
        best_segment = None
        smallest_size = float('inf')
        
        for i in range(min(3, num_segments)):  # Try max 3 segments
            start_time = (duration / num_segments) * i
            segment_path = str(out_path).replace('.webm', f'_seg{i}.webm')
            
            cmd = [
                'ffmpeg', '-i', temp_input,
                '-ss', str(start_time),
                '-t', '2.5',  # Slightly longer for better content
                '-vf', 'scale=if(gte(iw\\,ih)\\,500\\,-2):if(lt(iw\\,ih)\\,500\\,-2),fps=20',
                '-c:v', 'libvpx-vp9',
                '-b:v', '400k',  # Higher bitrate for better quality
                '-crf', '35',    # Better compression balance
                '-quality', 'good',
                '-speed', '4',
                '-an',
                '-f', 'webm',
                '-threads', '4',
                '-auto-alt-ref', '1',
                '-y', segment_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0 and os.path.exists(segment_path):
                segment_size = os.path.getsize(segment_path)
                if segment_size < smallest_size and segment_size < 400 * 1024:  # Under 400KB
                    smallest_size = segment_size
                    if best_segment and best_segment != segment_path:
                        try:
                            os.unlink(best_segment)  # Clean up previous best
                        except:
                            pass
                    best_segment = segment_path
                else:
                    # Clean up this segment
                    try:
                        os.unlink(segment_path)
                    except:
                        pass
        
        if best_segment:
            # Move best segment to final output
            os.rename(best_segment, out_path)
            return True
        
        return False
        
    except Exception as e:
        print(f"Video splitting error: {e}")
        return False

def generate_video_hash(video_path):
    """Generate hash from video first frame for deduplication"""
    try:
        frame_cmd = [
            'ffmpeg', '-i', str(video_path),
            '-vframes', '1',
            '-f', 'image2pipe',
            '-vcodec', 'png',
            '-'
        ]
        frame_result = subprocess.run(frame_cmd, capture_output=True, timeout=15)
        if frame_result.returncode == 0:
            frame_image = Image.open(io.BytesIO(frame_result.stdout))
            return imagehash.phash(frame_image)
        else:
            return imagehash.hex_to_hash('0000000000000000')
    except:
        return imagehash.hex_to_hash('0000000000000000')

def process_as_static_image(input_source, out_path):
    """Fallback: process as static WebP image"""
    print("📸 Converting to static sticker...")
    
    # Change extension to .webp for static stickers
    static_path = str(out_path).replace('.webm', '.webp')
    
    if isinstance(input_source, str) and input_source.startswith('http'):
        response = requests.get(input_source, timeout=15)
        image_data = io.BytesIO(response.content)
    else:
        with open(input_source, 'rb') as f:
            image_data = io.BytesIO(f.read())
    
    im = Image.open(image_data)
    
    # If it's an animated image, take middle frame
    if getattr(im, "n_frames", 1) > 1:
        im.seek(im.n_frames // 2)
    
    im = im.convert("RGBA")
    w, h = im.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    im = im.crop((left, top, left + side, top + side))
    im = im.resize((512, 512))
    im.save(static_path, "WEBP", quality=85)
    
    # Update the output path
    out_path.unlink() if out_path.exists() else None
    os.rename(static_path, out_path)
    
    return imagehash.phash(im)
