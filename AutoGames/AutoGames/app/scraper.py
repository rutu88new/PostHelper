import requests
from bs4 import BeautifulSoup
import re
import logging
import time
from urllib.parse import urljoin, urlparse
import os
import hashlib

def fetch(url: str, timeout: int = 25) -> str:
    """Fetch HTML content with retries"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    for attempt in range(3):
        try:
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return response.text
        except Exception as e:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)

def clean_text(text: str) -> str:
    """Clean and normalize text"""
    if not text:
        return ""
    return re.sub(r'\s+', ' ', text.strip())

def parse_listing(base_url: str, listing_url: str, html: str) -> list:
    """Parse listing page to extract game post URLs"""
    soup = BeautifulSoup(html, 'html.parser')
    items = []

    # Find all post links
    for a in soup.find_all('a', href=True):
        href = a.get('href', '')
        if not href:
            continue

        # Convert relative URLs to absolute
        if href.startswith('/'):
            post_url = urljoin(base_url, href)
        elif href.startswith('http'):
            post_url = href
        else:
            continue

        # Skip non-post URLs
        if any(skip in post_url for skip in ['category/', 'tag/', 'author/', 'page/', '#']):
            continue

        # Get title
        title_text = clean_text(a.get_text())
        if not title_text or len(title_text) < 5:
            continue

        # Skip if not a game post URL pattern
        if not re.search(r'/\d{4}/\d{2}/\d{2}/', post_url):
            continue

        # Try to find date
        date_text = ""
        parent = a.find_parent(["article", "div", "li", "section"])
        if parent:
            # Look for date elements
            date_el = parent.find(["time", ".date", ".published"])
            if date_el:
                date_text = clean_text(date_el.get("datetime") or date_el.get_text())
            else:
                # Search for date pattern in text
                date_match = parent.find(string=re.compile(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+\d{1,2},?\s+\d{4}|\d{1,2}[/-]\d{1,2}[/-]\d{4}', re.I))
                if date_match:
                    date_text = clean_text(str(date_match))

        items.append((post_url, title_text, date_text))

        # Limit to avoid too many results
        if len(items) >= 20:
            break

    # Deduplicate preserving order
    seen = set()
    unique = []
    for url, title, date in items:
        if url not in seen:
            unique.append((url, title, date))
            seen.add(url)

    logging.info(f"Extracted {len(unique)} unique game posts from listing")
    return unique

def extract_tags(soup: BeautifulSoup) -> list:
    """Extract game tags using simple and reliable method"""
    tags = []

    # Method 1: Look for common tag patterns in text
    tag_patterns = [
        r'\b(?:2DCG|3DCG|Anal|Animation|BDSM|Big\s*(?:Ass|Tits)|Blowjob|Creampie|Handjob|Incest|Lesbian|MILF|Oral|Pregnancy|Romance|Sandbox|Visual\s*Novel|RPG|Adventure|Simulation)\b',
        r'\b(?:Male\s*Protagonist|Female\s*Protagonist|Multiple\s*Protagonist)\b',
        r'\b(?:Cheating|NTR|Voyeurism|Exhibitionism|Group\s*Sex|Threesome|Foursome)\b',
        r'\b(?:School|College|Fantasy|Sci-fi|Modern|Historical|Post-apocalyptic)\b',
        r'\b(?:Corruption|Mind\s*Control|Transformation|Monster|Furry|Futa|Trans)\b'
    ]

    # Search entire page text for tag patterns
    page_text = soup.get_text()
    for pattern in tag_patterns:
        matches = re.finditer(pattern, page_text, re.IGNORECASE)
        for match in matches:
            tag = match.group().strip()
            if tag and tag not in tags and len(tag) > 2:
                tags.append(tag)

    # Method 2: Look for tags in common containers
    tag_containers = soup.find_all(['div', 'span', 'p'], class_=re.compile(r'tag|genre|category', re.I))
    for container in tag_containers:
        container_text = clean_text(container.get_text())
        # Split by common separators
        potential_tags = re.split(r'[,;|•·]|\s+', container_text)
        for tag in potential_tags:
            tag = tag.strip()
            if tag and len(tag) > 2 and len(tag) < 20 and tag not in tags:
                tags.append(tag)

    # Method 3: Look for hashtags
    hashtag_pattern = r'#(\w+)'
    hashtags = re.findall(hashtag_pattern, page_text)
    for hashtag in hashtags:
        if hashtag not in tags and len(hashtag) > 2:
            tags.append(hashtag)

    # Clean and deduplicate tags
    cleaned_tags = []
    for tag in tags[:15]:  # Limit to 15 tags
        tag = re.sub(r'[^\w\s-]', '', tag).strip()
        if tag and tag not in cleaned_tags:
            cleaned_tags.append(tag)

    logging.info(f"Extracted {len(cleaned_tags)} tags: {cleaned_tags}")
    return cleaned_tags

def resolve_imagetwist_url(imagetwist_url: str, timeout: int = 15) -> str:
    """Resolve ImageTwist URL to direct image URL and download locally"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }

        response = requests.get(imagetwist_url, headers=headers, timeout=timeout)
        if response.status_code != 200:
            return None

        soup = BeautifulSoup(response.text, 'html.parser')

        # Find the direct image URL
        img_element = soup.find('img', {'id': 'image'})
        if not img_element:
            img_element = soup.find('img', src=re.compile(r'img\d+\.imagetwist\.com'))

        if img_element:
            img_url = img_element.get('src')
            if img_url and 'imagetwist.com' in img_url:
                logging.info(f"Found image URL: {img_url}")

                # Download and save locally
                img_response = requests.get(img_url, headers=headers, timeout=timeout)
                if img_response.status_code == 200:
                    # Create images directory if it doesn't exist
                    images_dir = os.path.join(os.path.dirname(__file__), '..', 'data', 'images')
                    os.makedirs(images_dir, exist_ok=True)

                    # Generate unique filename
                    file_hash = hashlib.md5(img_url.encode()).hexdigest()[:12]
                    file_ext = img_url.split('.')[-1].split('?')[0]
                    if file_ext not in ['jpg', 'jpeg', 'png', 'gif', 'webp']:
                        file_ext = 'jpg'

                    filename = f"{file_hash}.{file_ext}"
                    local_path = os.path.join(images_dir, filename)

                    with open(local_path, 'wb') as f:
                        f.write(img_response.content)

                    logging.info(f"Saved valid ImageTwist image locally: {imagetwist_url} -> {local_path}")
                    return local_path

    except Exception as e:
        logging.error(f"Failed to resolve ImageTwist URL {imagetwist_url}: {e}")

    return None

def extract_images(soup: BeautifulSoup, max_images: int = 10) -> list:
    """Extract preview images from the page"""
    images = []

    # Look for ImageTwist links
    imagetwist_links = soup.find_all('a', href=re.compile(r'imagetwist\.com/[a-zA-Z0-9]+/', re.I))
    logging.info(f"Found {len(imagetwist_links)} ImageTwist links")

    for link in imagetwist_links:
        href = link.get('href')
        if href:
            local_path = resolve_imagetwist_url(href)
            if local_path:
                images.append(local_path)

        if len(images) >= max_images:
            break

    # Also look for direct image URLs as fallback
    if len(images) < max_images:
        direct_imgs = soup.find_all('img', src=re.compile(r'\.(jpg|jpeg|png|gif|webp)', re.I))
        for img in direct_imgs:
            src = img.get('src')
            if src and any(host in src for host in ['imgur.com', 'postimg.cc', 'imgbb.com', 'i.postimg.cc', 'ibb.co']):
                # Make sure it's not already in our list
                if src not in images:
                    images.append(src)
                    if len(images) >= max_images:
                        break
    
    # Try to find more ImageTwist patterns we might have missed
    if len(images) < max_images:
        # Look for imagetwist URLs in text content
        all_text = soup.get_text()
        imagetwist_pattern = r'https?://(?:www\.)?imagetwist\.com/[a-zA-Z0-9]+/?[^\\s<>"\']*'
        text_imagetwist_links = re.findall(imagetwist_pattern, all_text, re.I)
        
        for link in text_imagetwist_links[:max_images - len(images)]:
            local_path = resolve_imagetwist_url(link)
            if local_path and local_path not in images:
                images.append(local_path)
                if len(images) >= max_images:
                    break

    logging.info(f"Extracted {len(images)} preview images")
    return images

def extract_download_links(soup: BeautifulSoup, preferred_hosts: list) -> dict:
    """Extract download links for Windows, Mac, and Android platforms"""
    links = {"primary": {}}
    
    # Find all links on the page
    all_links = soup.find_all('a', href=True)
    
    # Valid download hosts
    valid_hosts = [
        'mega.nz', 'pixeldrain.com', 'gofile.io', 'mixdrop.co', 'mediafire.com',
        'drive.google.com', 'dropbox.com', 'ranoz.gg', 'workupload.com',
        'katfile.com', 'rapidgator.net', 'uploaded.net', 'turbobit.net'
    ]
    
    # Platform detection patterns - more specific keywords
    platform_patterns = {
        'windows': ['windows', 'win64', 'win32', 'pc version', 'windows version'],
        'mac': ['mac', 'osx', 'macos', 'apple', 'dmg', 'mac version', 'macintosh'],
        'android': ['android', 'apk', 'mobile', 'android version']
    }
    
    platform_links = {'windows': None, 'mac': None, 'android': None}
    used_urls = set()  # Track used URLs to avoid duplicates
    
    # First pass - look for exact platform matches
    for link in all_links:
        href = link.get('href', '').strip()
        if not href or len(href) < 10 or href in used_urls:
            continue
            
        # Skip invalid links
        if any(skip in href.lower() for skip in ['javascript:', 'mailto:', '#', 'adultgamesworld.com']):
            continue
            
        # Only process links from valid hosts
        is_valid_host = any(host in href.lower() for host in valid_hosts)
        if not is_valid_host:
            continue
            
        # Get link text and surrounding context
        link_text = clean_text(link.get_text()).lower()
        
        # Get parent element text for more context (look at multiple levels)
        parent_context = ""
        current = link.find_parent(['div', 'p', 'li', 'td', 'span', 'h1', 'h2', 'h3', 'h4', 'strong'])
        if current:
            parent_context = clean_text(current.get_text()).lower()
            # Also check grandparent
            grandparent = current.find_parent(['div', 'section', 'article'])
            if grandparent:
                grandparent_text = clean_text(grandparent.get_text()).lower()
                parent_context = f"{parent_context} {grandparent_text}"
        
        # Combine text sources for platform detection
        full_context = f"{link_text} {parent_context}"
        
        # Look for platform-specific matches with priority order
        platform_scores = {}
        for platform, keywords in platform_patterns.items():
            if platform_links[platform] is not None:  # Skip if already found
                continue
                
            score = 0
            for keyword in keywords:
                if keyword in full_context:
                    # Give higher score for more specific matches
                    if keyword in link_text:
                        score += 3
                    elif keyword in parent_context:
                        score += 1
            
            if score > 0:
                platform_scores[platform] = score
        
        # Assign to platform with highest score
        if platform_scores:
            best_platform = max(platform_scores.keys(), key=lambda p: platform_scores[p])
            if platform_links[best_platform] is None:
                platform_links[best_platform] = href
                used_urls.add(href)
                logging.info(f"Found {best_platform} download (score {platform_scores[best_platform]}): {href[:60]}...")
    
    # Second pass - if we're missing platforms, be less strict
    if not all(platform_links.values()):
        for link in all_links:
            href = link.get('href', '').strip()
            if not href or len(href) < 10 or href in used_urls:
                continue
                
            # Skip invalid links
            if any(skip in href.lower() for skip in ['javascript:', 'mailto:', '#', 'adultgamesworld.com']):
                continue
                
            # Only process links from valid hosts
            is_valid_host = any(host in href.lower() for host in valid_hosts)
            if not is_valid_host:
                continue
            
            # Get broader context
            link_text = clean_text(link.get_text()).lower()
            parent = link.find_parent(['div', 'p', 'li', 'td', 'span'])
            parent_text = clean_text(parent.get_text()).lower() if parent else ""
            full_context = f"{link_text} {parent_text}"
            
            # Try to match remaining platforms with single keywords
            for platform, keywords in platform_patterns.items():
                if platform_links[platform] is None:  # Only if we don't have one yet
                    for keyword in keywords[:2]:  # Use only first 2 keywords for broader match
                        if keyword in full_context:
                            platform_links[platform] = href
                            used_urls.add(href)
                            logging.info(f"Found {platform} download (fallback): {href[:60]}...")
                            break
                    if platform_links[platform] is not None:
                        break
    
    # Only add platforms that have actual unique links
    for platform, url in platform_links.items():
        if url and url not in [v for k, v in platform_links.items() if k != platform]:
            links["primary"][platform] = url
    
    return links

def parse_post(base_url: str, post_url: str, html: str, preferred_hosts: list, max_preview_images: int = 10) -> dict:
    """Parse individual post page"""
    soup = BeautifulSoup(html, 'html.parser')

    # Extract clean title from URL first
    url_parts = post_url.rstrip('/').split('/')
    url_slug = url_parts[-1] if url_parts else ""
    
    title = ""
    
    # Method 1: Try to get title from page title tag and clean it thoroughly
    title_tag = soup.find('title')
    if title_tag:
        title_text = clean_text(title_tag.get_text())
        
        # Remove everything after site name patterns
        title_text = re.sub(r'\s*[-|–•»]\s*.*(?:Adult Games World|AGW|Free Porn Games).*$', '', title_text, flags=re.I)
        title_text = re.sub(r'.*(?:Adult Games World|AGW|Free Porn Games).*?[-|–•»]\s*', '', title_text, flags=re.I)
        title_text = re.sub(r'^.*?:\s*', '', title_text)  # Remove prefix like "Adultgamesworld:"
        
        # Clean version info and extra text
        title_text = re.sub(r'\s*[-|–]\s*(?:New\s+)?Version\s+[\d.]+.*$', '', title_text, flags=re.I)
        title_text = re.sub(r'\s*\[.*?\]\s*$', '', title_text)  # Remove [Author] at end
        title_text = re.sub(r'\s*v[\d.]+.*$', '', title_text, flags=re.I)  # Remove version
        
        title_text = title_text.strip()
        if title_text and len(title_text) > 3:
            title = title_text
    
    # Method 2: Look for h1 with game title
    if not title:
        h1_tags = soup.find_all('h1')
        for h1 in h1_tags:
            h1_text = clean_text(h1.get_text())
            if (h1_text and len(h1_text) > 3 and len(h1_text) < 100 and
                'adult games world' not in h1_text.lower() and
                'rate this' not in h1_text.lower()):
                # Clean the h1 text same way
                h1_text = re.sub(r'\s*[-|–]\s*(?:New\s+)?Version\s+[\d.]+.*$', '', h1_text, flags=re.I)
                h1_text = re.sub(r'\s*\[.*?\]\s*$', '', h1_text)
                h1_text = re.sub(r'\s*v[\d.]+.*$', '', h1_text, flags=re.I)
                if h1_text.strip():
                    title = h1_text.strip()
                    break
    
    # Method 3: Extract from URL slug as fallback
    if not title:
        if url_slug:
            # Clean URL slug
            clean_slug = url_slug.replace('-', ' ')
            clean_slug = re.sub(r'\s*(?:new\s+)?version\s+[\d.]+.*$', '', clean_slug, flags=re.I)
            clean_slug = re.sub(r'\s*v[\d.]+.*$', '', clean_slug, flags=re.I)
            clean_slug = re.sub(r'\s+', ' ', clean_slug).strip().title()
            if clean_slug and len(clean_slug) > 3:
                title = clean_slug
    
    # Final fallback
    if not title:
        title = "Unknown Game"

    # Extract version separately
    version = ""
    
    # Extract version from title or URL
    page_text = soup.get_text()
    version_patterns = [
        r'Version\s*:?\s*(v?[\d.]+[a-zA-Z]*)',
        r'v([\d.]+[a-zA-Z]*)',
        r'Version\s+([\d.]+[a-zA-Z]*)',
        r'New\s+Version\s+(v?[\d.]+[a-zA-Z]*)'
    ]
    
    for pattern in version_patterns:
        match = re.search(pattern, page_text, re.I)
        if match:
            version = match.group(1)
            if not version.startswith('v'):
                version = f"v{version}"
            break

    # Extract description with multiple methods and clean it
    description = ""
    
    # Method 1: Look for common content containers
    desc_selectors = [
        'div.entry-content',
        'div.post-content', 
        'div.content',
        'article p',
        'div.description',
        '.post-excerpt',
        '.summary'
    ]
    
    for selector in desc_selectors:
        container = soup.select_one(selector)
        if container:
            # Get all paragraph text
            paragraphs = container.find_all('p')
            if paragraphs:
                desc_parts = []
                for p in paragraphs[:3]:  # Take first 3 paragraphs
                    p_text = clean_text(p.get_text())
                    if p_text and len(p_text) > 20:
                        desc_parts.append(p_text)
                
                if desc_parts:
                    description = ' '.join(desc_parts)
                    description = description[:800] + "..." if len(description) > 800 else description
                    break
            else:
                # Fallback to container text
                text = clean_text(container.get_text())
                if text and len(text) > 50:
                    description = text[:500] + "..." if len(text) > 500 else text
                    break
    
    # Method 2: Look for meta description
    if not description:
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc:
            desc_text = clean_text(meta_desc.get('content', ''))
            if desc_text and len(desc_text) > 30:
                description = desc_text
    
    # Method 3: Find all paragraphs and use the longest meaningful ones
    if not description:
        all_paragraphs = soup.find_all('p')
        meaningful_paras = []
        for p in all_paragraphs:
            p_text = clean_text(p.get_text())
            if p_text and len(p_text) > 30 and 'download' not in p_text.lower():
                meaningful_paras.append(p_text)
        
        if meaningful_paras:
            description = ' '.join(meaningful_paras[:2])
            description = description[:600] + "..." if len(description) > 600 else description
    
    # Clean description from date and version info
    if description:
        # Remove common date patterns
        description = re.sub(r'Date\s*:?\s*\w+\s+\d{1,2},?\s+\d{4}', '', description, flags=re.I)
        description = re.sub(r'Released?\s*:?\s*\w+\s+\d{1,2},?\s+\d{4}', '', description, flags=re.I)
        description = re.sub(r'Update\s*:?\s*\w+\s+\d{1,2},?\s+\d{4}', '', description, flags=re.I)
        description = re.sub(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+\d{1,2},?\s+\d{4}', '', description, flags=re.I)
        description = re.sub(r'\d{1,2}[/-]\d{1,2}[/-]\d{4}', '', description)
        
        # Remove version patterns
        description = re.sub(r'Version\s*:?\s*v?[\d.]+[a-zA-Z]*', '', description, flags=re.I)
        description = re.sub(r'v[\d.]+[a-zA-Z]*', '', description)
        description = re.sub(r'New\s+Version\s+v?[\d.]+[a-zA-Z]*', '', description, flags=re.I)
        
        # Remove Info: prefix if present
        description = re.sub(r'^Info\s*:?\s*', '', description, flags=re.I)
        
        # Clean up extra spaces and normalize
        description = re.sub(r'\s+', ' ', description).strip()
        
        # Remove leading/trailing punctuation
        description = description.strip('.,;:- ')
        
        # Capitalize first letter if needed
        if description and description[0].islower():
            description = description[0].upper() + description[1:]

    # Extract tags using new simple method
    tags = extract_tags(soup)

    # Extract images
    preview_images = extract_images(soup, max_preview_images)

    # Extract download links
    download_links = extract_download_links(soup, preferred_hosts)

    # Extract date
    date = ""
    date_elem = soup.find('time')
    if date_elem:
        date = clean_text(date_elem.get('datetime') or date_elem.get_text())

    payload = {
        "title": title,
        "description": description,
        "tags": tags,
        "preview_images": preview_images,
        "links": download_links,
        "date": date,
        "version": version
    }

    logging.info(f"=== EXTRACTION RESULTS for {post_url} ===")
    logging.info(f"Title: '{title}'")
    logging.info(f"Description: '{description[:100]}...' ({len(description)} chars)")
    logging.info(f"Tags: {tags}")
    logging.info(f"Preview images: {len(preview_images)} found")
    logging.info(f"Download links: Windows={bool(download_links['primary'].get('windows'))}, Mac={bool(download_links['primary'].get('mac'))}, Android={bool(download_links['primary'].get('android'))}")
    logging.info("=== END EXTRACTION RESULTS ===")

    return payload