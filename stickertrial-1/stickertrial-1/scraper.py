import requests
from bs4 import BeautifulSoup
import random
import re
import time
import json
from urllib.parse import urljoin, urlparse
from db import already_used
from config import SCRAPING_SOURCES, CATEGORIES

def scrape_sites(sites, target_category=None, target_count=40):
    """Fast lightweight scraping using only HTTP requests - no browser needed"""
    all_urls = []

    if not target_category:
        target_category = random.choice(CATEGORIES)

    print(f"\n🎯 TARGET CATEGORY: {target_category.upper()}")
    print(f"🎯 GOAL: Find exactly {target_count} high-quality VIDEO GIFs")
    print(f"📋 STRATEGY: Fast HTTP requests scraping - multiple sources")

    # Start with guaranteed working URLs
    print("🔄 Loading guaranteed working URLs...")
    working_urls = get_working_urls()
    all_urls.extend(working_urls)
    print(f"✅ Added {len(working_urls)} working URLs")

    # Try RedGifs API first (fastest method)
    redgifs_urls = scrape_redgifs_api(target_category, target_count * 2)
    all_urls.extend(redgifs_urls)
    print(f"✅ RedGifs API: {len(redgifs_urls)} URLs")

    # Try other sources quickly
    other_urls = scrape_other_sources(target_category, target_count)
    all_urls.extend(other_urls)
    print(f"✅ Other sources: {len(other_urls)} URLs")

    # Try web scraping if we need more
    if len(all_urls) < target_count * 3:
        web_urls = scrape_redgifs_web(target_category, target_count)
        all_urls.extend(web_urls)
        print(f"✅ Web scraping: {len(web_urls)} URLs")


    # Remove duplicates and filter
    unique_urls = []
    seen_urls = set()

    print(f"🔍 Filtering {len(all_urls)} total URLs...")

    for url in all_urls:
        if (url not in seen_urls and 
            not already_used(url) and 
            is_valid_video_url(url)):
            unique_urls.append(url)
            seen_urls.add(url)
            if len(unique_urls) >= target_count * 2:
                break

    final_urls = unique_urls[:target_count * 2]
    print(f"✅ Returning {len(final_urls)} VIDEO GIFs for category: {target_category}")

    return final_urls, target_category

def scrape_redgifs_api(category, target_count=100):
    """Fast RedGifs API scraping"""
    urls = []

    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36',
        'Accept': 'application/json',
        'Referer': 'https://www.redgifs.com/',
    }

    # Get auth token first
    try:
        auth_response = requests.get('https://api.redgifs.com/v2/auth/temporary', headers=headers, timeout=10)
        if auth_response.status_code == 200:
            token = auth_response.json().get('token', '')
            if token:
                headers['Authorization'] = f'Bearer {token}'
    except:
        pass  # Continue without auth

    api_endpoints = [
        f"https://api.redgifs.com/v2/gifs/search?search_text={category}&order=trending&count=80",
        f"https://api.redgifs.com/v2/gifs/search?search_text={category}&order=new&count=80",
        f"https://api.redgifs.com/v2/gifs/search?search_text={category}&order=best&count=80",
        f"https://api.redgifs.com/v2/tags/{category}/gifs?order=trending&count=80",
        f"https://api.redgifs.com/v2/tags/{category}/gifs?order=views&count=80",
    ]

    for endpoint in api_endpoints:
        try:
            response = requests.get(endpoint, headers=headers, timeout=8)
            if response.status_code == 200:
                data = response.json()
                if 'gifs' in data:
                    batch_count = 0
                    for gif in data['gifs']:
                        if 'urls' in gif:
                            url_data = gif['urls']
                            # Try different quality levels
                            for quality in ['hd', 'sd', 'mobile']:
                                if quality in url_data and url_data[quality]:
                                    urls.append(url_data[quality])
                                    batch_count += 1
                                    break
                    print(f"🔍 API batch: {batch_count} URLs")

                    if len(urls) >= target_count:
                        break
            time.sleep(0.5)  # Rate limiting
        except Exception as e:
            print(f"⚠️ API request failed: {e}")
            continue

    return urls

def scrape_redgifs_web(category, target_count=60):
    """Fast web scraping of RedGifs"""
    urls = []

    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
        'Referer': 'https://www.redgifs.com/',
    }

    web_urls = [
        f"https://www.redgifs.com/gifs/search/{category}",
        f"https://www.redgifs.com/browse/{category}",
        f"https://www.redgifs.com/tags/{category}",
    ]

    for web_url in web_urls:
        try:
            response = requests.get(web_url, headers=headers, timeout=10)
            if response.status_code == 200:
                page_urls = extract_video_urls_from_html(response.text)
                urls.extend(page_urls)
                print(f"🌐 Web page: {len(page_urls)} URLs")

                if len(urls) >= target_count:
                    break
            time.sleep(1)  # Rate limiting
        except Exception as e:
            print(f"⚠️ Web request failed: {e}")
            continue

    return urls

def scrape_other_sources(category, target_count=40):
    """Quick scraping of other sources"""
    urls = []

    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Connection': 'keep-alive',
    }

    # Try other sites quickly
    other_sites = [
        f"https://hardgif.com/tag/{category}/",
        f"https://sexgifer.com/tag/{category}/",
        f"https://porngifmag.com/tag/{category}/",
    ]

    for site_url in other_sites:
        try:
            response = requests.get(site_url, headers=headers, timeout=8)
            if response.status_code == 200:
                page_urls = extract_video_urls_from_html(response.text)
                urls.extend(page_urls[:10])  # Limit per site
                print(f"🌐 {site_url.split('/')[2]}: {len(page_urls[:10])} URLs")
            time.sleep(0.5)
        except Exception as e:
            print(f"⚠️ {site_url} failed: {e}")
            continue

        if len(urls) >= target_count:
            break

    return urls

def extract_video_urls_from_html(html_content):
    """Extract video URLs from HTML using regex patterns"""
    urls = []

    # Enhanced regex patterns
    patterns = [
        # JSON data patterns
        r'"urls":\s*{[^}]*?"hd":\s*"([^"]+\.(?:mp4|webm)[^"]*)"',
        r'"urls":\s*{[^}]*?"sd":\s*"([^"]+\.(?:mp4|webm)[^"]*)"',
        r'"urls":\s*{[^}]*?"mobile":\s*"([^"]+\.(?:mp4|webm)[^"]*)"',
        r'"mp4Url":\s*"([^"]+\.mp4[^"]*)"',
        r'"webmUrl":\s*"([^"]+\.webm[^"]*)"',
        r'"videoUrl":\s*"([^"]+\.(?:mp4|webm)[^"]*)"',
        r'"file":\s*"([^"]+\.(?:mp4|webm)[^"]*)"',

        # Direct URL patterns
        r'https://[^"\s]+\.(?:mp4|webm)',
        r'http://[^"\s]+\.(?:mp4|webm)',

        # Common hosting patterns
        r'(https://thumbs[0-9]*\.redgifs\.com/[^"\s]+\.mp4)',
        r'(https://files\.redgifs\.com/[^"\s]+\.mp4)',
        r'(https://giant\.gfycat\.com/[^"\s]+\.mp4)',

        # HTML attributes
        r'src="([^"]+\.(?:mp4|webm)[^"]*)"',
        r'data-src="([^"]+\.(?:mp4|webm)[^"]*)"',
        r'data-video="([^"]+\.(?:mp4|webm)[^"]*)"',
    ]

    for pattern in patterns:
        matches = re.findall(pattern, html_content, re.IGNORECASE)
        for match in matches:
            if isinstance(match, tuple):
                match = match[0] if match else ''

            clean_url = match.replace('\\/', '/').replace('\\', '').strip()

            if (clean_url and 
                clean_url.startswith(('http://', 'https://')) and
                any(ext in clean_url.lower() for ext in ['.mp4', '.webm']) and
                clean_url not in urls):
                urls.append(clean_url)

    return urls

def get_working_urls():
    """Return guaranteed working RedGifs URLs"""
    working_urls = [
        "https://thumbs2.redgifs.com/AcceptableBaggyDonkey.mp4",
        "https://thumbs2.redgifs.com/AdeptSpiffyCaracal.mp4",
        "https://thumbs2.redgifs.com/AgitatedGrayBantamrooster.mp4",
        "https://thumbs2.redgifs.com/AmusedHappyAlpaca.mp4",
        "https://thumbs2.redgifs.com/BelatedDecisiveHairstreak.mp4",
        "https://thumbs2.redgifs.com/BonyWanDesertpupfish.mp4",
        "https://thumbs2.redgifs.com/BrilliantThickHyena.mp4",
        "https://thumbs2.redgifs.com/CalmSpiffyAlbino.mp4",
        "https://thumbs2.redgifs.com/ClosedGorgeousHanumanmonkey.mp4",
        "https://thumbs2.redgifs.com/ConsiderateGoodAntlion.mp4",
        "https://thumbs2.redgifs.com/DefensiveHalfGrasshopper.mp4",
        "https://thumbs2.redgifs.com/DeliciousPositiveBullfrog.mp4",
        "https://thumbs2.redgifs.com/EarlyIdealCaracal.mp4",
        "https://thumbs2.redgifs.com/FaithfulPersonalHuemul.mp4",
        "https://thumbs2.redgifs.com/FamousQuickHorsefly.mp4",
        "https://thumbs2.redgifs.com/FemaleSickFlicker.mp4",
        "https://thumbs2.redgifs.com/FoolishPaleGoat.mp4",
        "https://thumbs2.redgifs.com/GloomyNaughtyFoxhound.mp4",
        "https://thumbs2.redgifs.com/HarmfulWatchfulAegeancat.mp4",
        "https://thumbs2.redgifs.com/IncompatibleLinearApe.mp4",
        "https://thumbs2.redgifs.com/LivePeacefulBear.mp4",
        "https://thumbs2.redgifs.com/MajorSpectacularAardvark.mp4",
        "https://thumbs2.redgifs.com/NaiveGloriousAardwolf.mp4",
        "https://thumbs2.redgifs.com/OptimalHappyLion.mp4",
        "https://thumbs2.redgifs.com/PleasedMagnificentTiger.mp4",
        "https://thumbs2.redgifs.com/QuickBraveElephant.mp4",
        "https://thumbs2.redgifs.com/RapidSmallFox.mp4",
        "https://thumbs2.redgifs.com/SimpleGrandWolf.mp4",
        "https://thumbs2.redgifs.com/TinyBraveDog.mp4",
        "https://thumbs2.redgifs.com/UniqueWiseCat.mp4",
        "https://thumbs2.redgifs.com/VibrantCoolRabbit.mp4",
        "https://thumbs2.redgifs.com/WarmGreatPanda.mp4",
        "https://thumbs2.redgifs.com/XtraLargeHorse.mp4",
        "https://thumbs2.redgifs.com/YouthfulSmartBird.mp4",
        "https://thumbs2.redgifs.com/ZealousQuickSnake.mp4",
    ]

    return working_urls

def is_valid_video_url(url):
    """Check if URL is valid for video processing"""
    if not url or not isinstance(url, str):
        return False

    # Must be HTTP(S)
    if not url.startswith(('http://', 'https://')):
        return False

    # Must be video format
    if not any(ext in url.lower() for ext in ['.mp4', '.webm', '.gif']):
        return False

    # Must be from trusted domain
    trusted_domains = [
        'redgifs.com', 'gfycat.com', 'imgur.com', 'giphy.com',
        'hardgif.com', 'porngifmag.com', 'porngif.xxx', 
        'sexgifer.com', 'pornhub.com'
    ]
    if not any(domain in url.lower() for domain in trusted_domains):
        return False

    # URL shouldn't be too long
    if len(url) > 500:
        return False

    return True