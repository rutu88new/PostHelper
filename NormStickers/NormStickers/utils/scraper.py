import requests
import re
import json
import time
from urllib.parse import urlparse, parse_qs

def scrape_giphy_channel(url: str, target_count: int = 40):
    """
    Extract GIFs from Giphy using the official API
    """
    # Your Giphy API key
    api_key = "RX6n8o1v4hVmVlsb0ZPYwchPa32ZCqqT"

    try:
        # Extract channel/user from URL
        # Example: https://giphy.com/circlecan/chaochaoco or https://giphy.com/@username
        url_parts = url.strip('/').split('/')

        if 'giphy.com' not in url:
            raise Exception("Please provide a valid Giphy URL")

        # Extract username/channel from URL
        username = None
        
        # Remove empty parts from URL split
        clean_parts = [part for part in url_parts if part]
        
        # Find the giphy.com index
        giphy_index = -1
        for i, part in enumerate(clean_parts):
            if 'giphy.com' in part:
                giphy_index = i
                break
        
        if giphy_index >= 0 and len(clean_parts) > giphy_index + 1:
            # Get the part after giphy.com
            potential_username = clean_parts[giphy_index + 1]
            
            # Handle @username format
            if potential_username.startswith('@'):
                username = potential_username[1:]  # Remove @ symbol
            else:
                username = potential_username

        if not username:
            raise Exception("Could not extract username from URL. Please use format: https://giphy.com/username or https://giphy.com/@username")

        print(f"Fetching GIFs for user: {username}")

        # Try multiple search strategies
        data = None
        
        # Strategy 1: Search by username with pagination to get more results
        api_url = "https://api.giphy.com/v1/gifs/search"
        all_gifs = []
        
        # Make multiple API calls to get enough content - increased to get more items
        for offset in [0, 50, 100, 150, 200, 250]:  # Get up to 300 total GIFs
            params = {
                'api_key': api_key,
                'q': username,
                'limit': 50,
                'offset': offset,
                'rating': 'g',
                'lang': 'en',
                'sort': 'relevant'
            }

            print(f"Strategy 1 - Searching for: {username} (offset: {offset})")
            response = requests.get(api_url, params=params, timeout=30)

            if response.status_code == 200:
                batch_data = response.json()
                if batch_data.get('data'):
                    all_gifs.extend(batch_data['data'])
                    print(f"Found {len(batch_data['data'])} GIFs in this batch (total: {len(all_gifs)})")
                    # Stop if we have enough or no more results
                    if len(batch_data['data']) < 50 or len(all_gifs) >= 300:
                        break
                else:
                    break
            else:
                break
        
        # Create data structure like single API call
        data = {'data': all_gifs} if all_gifs else None
        
        if data and data.get('data'):
            print(f"Total found with search strategy: {len(data['data'])} GIFs")
        
        # Strategy 2: Try channel endpoint if search didn't work well
        if not data or not data.get('data') or len(data.get('data', [])) < 40:
            try:
                print(f"Strategy 2 - Trying channel endpoint for: {username}")
                channel_gifs = []
                
                for offset in [0, 50, 100, 150, 200, 250]:
                    api_url = f"https://api.giphy.com/v1/channels/{username}/gifs"
                    params = {
                        'api_key': api_key,
                        'limit': 50,
                        'offset': offset
                    }
                    
                    response = requests.get(api_url, params=params, timeout=30)
                    if response.status_code == 200:
                        batch_data = response.json()
                        if batch_data.get('data'):
                            channel_gifs.extend(batch_data['data'])
                            if len(batch_data['data']) < 50 or len(channel_gifs) >= 300:
                                break
                        else:
                            break
                
                if channel_gifs and len(channel_gifs) > len(data.get('data', []) if data else []):
                    data = {'data': channel_gifs}
                    print(f"Channel endpoint found {len(data['data'])} GIFs")
            except Exception as e:
                print(f"Channel endpoint failed: {e}")

        # Strategy 3: Try user endpoint as fallback
        if not data or not data.get('data') or len(data.get('data', [])) < 40:
            try:
                print(f"Strategy 3 - Trying user GIFs endpoint for: {username}")
                user_gifs = []
                
                for offset in [0, 50, 100, 150, 200, 250]:
                    api_url = f"https://api.giphy.com/v1/users/{username}/gifs"
                    params = {
                        'api_key': api_key,
                        'limit': 50,
                        'offset': offset
                    }
                    
                    response = requests.get(api_url, params=params, timeout=30)
                    if response.status_code == 200:
                        batch_data = response.json()
                        if batch_data.get('data'):
                            user_gifs.extend(batch_data['data'])
                            if len(batch_data['data']) < 50 or len(user_gifs) >= 300:
                                break
                        else:
                            break
                
                if user_gifs:
                    data = {'data': user_gifs}
                    print(f"User endpoint found {len(data['data'])} GIFs")
            except Exception as e:
                print(f"User endpoint failed: {e}")

        if not data.get('data'):
            raise Exception(f"No GIFs found for user '{username}'. Please check the username and try again.")

        gifs = []
        print(f"Found {len(data['data'])} GIFs")

        for gif_data in data['data']:
            gif_id = gif_data['id']

            # Get the best quality URLs for both static and animated versions
            images = gif_data.get('images', {})
            
            # For animated stickers (video), get original GIF or MP4
            animated_url = None
            static_url = None
            
            # Prioritize GIF over MP4 for better transparency support
            if 'original' in images and 'url' in images['original']:
                # Original GIF URL - best for transparency
                animated_url = images['original']['url']
            elif 'fixed_height' in images and 'url' in images['fixed_height']:
                animated_url = images['fixed_height']['url']
            elif 'original' in images and 'mp4' in images['original']:
                animated_url = images['original']['mp4']
            elif 'fixed_height' in images and 'mp4' in images['fixed_height']:
                animated_url = images['fixed_height']['mp4']
            
            # Get static version (WebP/PNG for fallback)
            if 'original' in images and 'webp' in images['original']:
                static_url = images['original']['webp']
            elif 'fixed_height' in images and 'webp' in images['fixed_height']:
                static_url = images['fixed_height']['webp']
            elif 'original' in images and 'url' in images['original']:
                static_url = images['original']['url']

            # Prefer animated version, fallback to static
            primary_url = animated_url if animated_url else static_url
            
            if primary_url:
                # Determine if this is animated based on URL
                is_animated = any(ext in primary_url.lower() for ext in ['.mp4', '.gif']) and 'static' not in primary_url.lower()
                
                gifs.append({
                    "id": gif_id,
                    "url": primary_url,
                    "title": gif_data.get('title', ''),
                    "is_animated": is_animated,
                    "static_url": static_url,  # Keep static as backup
                    "animated_url": animated_url
                })
                print(f"Added {'animated' if is_animated else 'static'} GIF: {gif_id} - {primary_url}")

        if not gifs:
            raise Exception("No valid GIF URLs found")

        # Remove duplicates based on ID
        seen_ids = set()
        unique_gifs = []
        
        for gif in gifs:
            if gif['id'] not in seen_ids:
                seen_ids.add(gif['id'])
                unique_gifs.append(gif)
        
        # Sort by quality preference: animated first, then by file size/quality indicators
        def sort_quality(gif):
            # Prioritize animated stickers
            animated_priority = 0 if gif.get('is_animated', False) else 1
            # Shorter titles usually indicate better/more focused content
            title_score = len(gif.get('title', ''))
            # Prefer URLs with higher quality indicators
            url_quality = 0
            if 'original' in gif['url']:
                url_quality = -2  # Highest priority
            elif 'fixed_height' in gif['url']:
                url_quality = -1
            
            return (animated_priority, url_quality, title_score)
        
        unique_gifs.sort(key=sort_quality)
        
        # Return more items so main.py can filter and still get 40 unique ones
        print(f"Found {len(unique_gifs)} total unique GIFs")
        final_gifs = unique_gifs  # Return all found GIFs for filtering in main.py
        
        # Create a pack title
        pack_title = f"{username.title()} Pack"

        print(f"Successfully extracted {len(final_gifs)} unique GIFs for '{pack_title}' (filtered from {len(gifs)} total)")
        return final_gifs, pack_title

    except requests.RequestException as e:
        raise Exception(f"Network error while fetching from Giphy API: {e}")
    except Exception as e:
        raise Exception(f"Error using Giphy API: {e}")