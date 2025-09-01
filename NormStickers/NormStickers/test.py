
import requests
import subprocess
import os

def test_single_video():
    # Use a simple test URL
    test_url = "https://media0.giphy.com/media/HFoosiV2yaDitEDjnI/giphy.mp4?cid=c92411724d49105681a64ef822640f722b1acf1abe9b31f1&ep=v1_channels_slug_gifs&rid=giphy.mp4&ct=s"
    
    try:
        # Download the video
        print("Downloading test video...")
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        
        r = requests.get(test_url, headers=headers, timeout=30)
        if r.status_code != 200:
            print(f"Download failed: {r.status_code}")
            return
        
        # Save original
        input_file = "test_original.mp4"
        with open(input_file, 'wb') as f:
            f.write(r.content)
        
        print(f"Saved: {input_file} ({len(r.content)} bytes)")
        
        # Test different approaches to preserve transparency
        approaches = [
            {
                "name": "Original - No Processing",
                "file": "test_no_processing.mp4",
                "cmd": None  # Just copy the original
            },
            {
                "name": "Direct WebM Conversion - Preserve Transparency",
                "file": "test_direct_webm.webm",
                "vf": "scale=512:512:force_original_aspect_ratio=decrease,pad=512:512:(ow-iw)/2:(oh-ih)/2:color=black@0"
            },
            {
                "name": "WebM with Alpha Channel Preservation",
                "file": "test_alpha_preserve.webm", 
                "vf": "scale=512:512:force_original_aspect_ratio=decrease"
            },
            {
                "name": "Minimal Processing - Keep Original Quality",
                "file": "test_minimal.webm",
                "vf": "copy"  # Minimal processing
            }
        ]
        
        successful_files = []
        
        for approach in approaches:
            print(f"\n🧪 Testing: {approach['name']}")
            
            if approach['cmd'] is None:
                # Just copy the original file
                import shutil
                shutil.copy2(input_file, approach['file'])
                print(f"✅ Copied original to {approach['file']}")
                successful_files.append(approach['file'])
                continue
            
            # Build FFmpeg command
            ffmpeg_cmd = [
                'ffmpeg', '-y',
                '-i', input_file,
                '-c:v', 'libvpx-vp9',
                '-crf', '25',  # Higher quality
                '-b:v', '500k',  # Higher bitrate
            ]
            
            # Add video filter if specified
            if approach.get('vf') and approach['vf'] != 'copy':
                ffmpeg_cmd.extend(['-vf', approach['vf']])
            
            # Add common settings for WebM
            ffmpeg_cmd.extend([
                '-t', '3',
                '-an',
                '-pix_fmt', 'yuva420p',  # Support alpha channel
                '-auto-alt-ref', '0',
                '-lag-in-frames', '0',
                '-deadline', 'good',
                '-cpu-used', '1',
                '-f', 'webm',
                approach['file']
            ])
            
            print(f"Command: {' '.join(ffmpeg_cmd)}")
            result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=60)
            
            if result.returncode == 0 and os.path.exists(approach['file']):
                size = os.path.getsize(approach['file'])
                print(f"✅ Success! Created {approach['file']} ({size} bytes)")
                successful_files.append(approach['file'])
            else:
                print(f"❌ Failed: {result.stderr}")
        
        # Summary
        print(f"\n📁 Files created:")
        print(f"  - Original: {input_file}")
        for file in successful_files:
            size = os.path.getsize(file)
            print(f"  - {file} ({size} bytes)")
        
        print(f"\n🔍 Test these files:")
        print("1. Download all files to your computer")
        print("2. The original .mp4 should have transparent background like your manual download")
        print("3. Test which .webm version preserves transparency best")
        print("4. Compare with Telegram sticker requirements")
        print("\n💡 Key insight: We should preserve the original transparency, not create it")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_single_video()
