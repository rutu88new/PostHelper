import os
import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
from .utils import normalize_whitespace, infer_pricing
from . import config

BASE = config.SOURCE_BASE_URL

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ToolPosterBot/1.0; +https://example.com/bot)"
}

def get_sitemap_urls():
    import logging
    logger = logging.getLogger("ft_poster")
    
    # Try common sitemap locations
    candidates = [
        urljoin(BASE, "/sitemap.xml"),
        urljoin(BASE, "/sitemap_index.xml"),
        urljoin(BASE, "/sitemap-tools.xml"),
        urljoin(BASE, "/sitemap/sitemap.xml"),
        urljoin(BASE, "/sitemaps/sitemap.xml"),
    ]
    urls = []
    for sm in candidates:
        try:
            logger.info(f"Trying sitemap: {sm}")
            r = requests.get(sm, headers=HEADERS, timeout=20)
            logger.info(f"Sitemap {sm} returned status {r.status_code}")
            if r.status_code == 200:
                content_snippet = r.text[:200].replace('\n', ' ')
                logger.info(f"Content preview: {content_snippet}")
                if ("<urlset" in r.text or "<sitemapindex" in r.text):
                    urls.append(sm)
                    logger.info(f"✅ Valid sitemap found: {sm}")
        except Exception as e:
            logger.warning(f"Failed to fetch {sm}: {e}")
            continue
    
    # Fallback: try robots.txt
    if not urls:
        try:
            robots_url = urljoin(BASE, "/robots.txt")
            logger.info(f"No sitemaps found, trying robots.txt: {robots_url}")
            r = requests.get(robots_url, headers=HEADERS, timeout=10)
            if r.status_code == 200:
                for line in r.text.split('\n'):
                    if 'sitemap:' in line.lower():
                        sitemap_url = line.split(':', 1)[1].strip()
                        logger.info(f"Found sitemap in robots.txt: {sitemap_url}")
                        urls.append(sitemap_url)
        except Exception as e:
            logger.warning(f"Failed to check robots.txt: {e}")
    
    return urls

def parse_sitemap(url):
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "xml")
    # If it's an index, extract child sitemaps
    locs = [loc.text for loc in soup.find_all("loc")]
    return locs

def discover_tool_pages():
    """Return a list of likely tool page URLs (newest first if possible)."""
    urls = []
    sm_roots = get_sitemap_urls()
    for sm in sm_roots:
        try:
            locs = parse_sitemap(sm)
        except Exception:
            continue
        for loc in locs:
            if loc.endswith(".xml"):
                # dive into child sitemap
                try:
                    for subloc in parse_sitemap(loc):
                        if looks_like_tool(subloc):
                            urls.append(subloc)
                except Exception:
                    continue
            else:
                if looks_like_tool(loc):
                    urls.append(loc)
    # Deduplicate while preserving order
    seen, ordered = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            ordered.append(u)
    # Heuristic: newest sitemaps often appear last; reverse to have newest first
    ordered.reverse()
    return ordered

def looks_like_tool(url):
    # Heuristic: tool pages often not on root, exclude category/tag pages
    parsed = urlparse(url)
    if parsed.netloc not in urlparse(BASE).netloc:
        return False
    # Allow deeper paths, exclude obvious non-tool
    if any(seg in parsed.path.lower() for seg in ["tag", "category", "page", "blog", "about", "submit"]):
        return False
    # Often tools are under /tool/ or /tools/; otherwise accept deeper leaf pages
    depth = len([p for p in parsed.path.split('/') if p])
    return depth >= 1

def extract_external_link(soup, page_url):
    # Prefer buttons/links labeled Visit / Website
    for a in soup.find_all('a', href=True):
        txt = (a.get_text() or "").strip().lower()
        href = a['href'].strip()
        if txt in ("visit", "visit website", "website", "go to website"):
            if not href.startswith('/') and "futuretools.io" not in href:
                return href
        # Fallback: first external link not pointing to futuretools
        if href.startswith("http") and "futuretools.io" not in href:
            return href
    return None

def fetch_tool_data(url):
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    html = r.text
    soup = BeautifulSoup(html, "html.parser")

    # Title - clean it from "Future Tools" prefix
    title = None
    ogt = soup.find("meta", property="og:title")
    if ogt and ogt.get("content"):
        title = ogt["content"]
    if not title and soup.title:
        title = soup.title.get_text()
    
    # Clean title - remove "Future Tools -" prefix
    if title:
        title = re.sub(r'^Future Tools\s*-?\s*', '', title.strip())
        title = re.sub(r'^\|\s*Future Tools\s*$', '', title.strip())

    # Enhanced Description - try multiple sources for longer content
    desc = None
    
    # Try OpenGraph description first
    ogd = soup.find("meta", property="og:description")
    if ogd and ogd.get("content"):
        desc = ogd["content"]
    
    # Try meta description
    if not desc or len(desc) < 200:
        md = soup.find("meta", attrs={"name":"description"})
        if md and md.get("content"):
            desc = md["content"]
    
    # Try to find longer description from page content
    if not desc or len(desc) < 200:
        # Look for description sections, about sections, etc.
        desc_selectors = [
            'div[class*="description"]',
            'div[class*="about"]',
            'section[class*="description"]',
            'div[class*="content"]',
            '.tool-description',
            '.description',
            '.about',
            'article p',
            'main p'
        ]
        
        for selector in desc_selectors:
            elements = soup.select(selector)
            if elements:
                combined_text = ""
                for elem in elements[:3]:  # Take first 3 matching elements
                    text = elem.get_text(strip=True)
                    if text and len(text) > 50:  # Only substantial text
                        combined_text += text + " "
                
                if len(combined_text) > len(desc or ""):
                    desc = combined_text.strip()
                    break
    
    # Fallback to paragraphs if still short
    if not desc or len(desc) < 150:
        paragraphs = soup.find_all("p")
        combined_desc = ""
        for p in paragraphs[:8]:  # First 8 paragraphs for more content
            text = p.get_text(strip=True)
            if text and len(text) > 20:
                combined_desc += text + " "
                if len(combined_desc) > 500:  # Get more content
                    break
        if len(combined_desc) > len(desc or ""):
            desc = combined_desc.strip()

    # Try to get even more detailed description from specific sections
    if not desc or len(desc) < 200:
        detail_selectors = [
            '.tool-detail',
            '.product-description',
            '.features',
            'div[class*="detail"]',
            'section[class*="about"]',
            'div[class*="overview"]'
        ]
        
        for selector in detail_selectors:
            elements = soup.select(selector)
            for elem in elements:
                text = elem.get_text(strip=True)
                if text and len(text) > len(desc or ""):
                    desc = text
                    break
            if desc and len(desc) > 200:
                break

    # Enhanced Logo - try multiple sources for higher quality
    logo = None
    
    # Try OpenGraph image first
    ogi = soup.find("meta", property="og:image")
    if ogi and ogi.get("content"):
        logo = ogi["content"]
    
    # Try to find higher resolution logos
    if not logo or "placeholder" in logo.lower():
        logo_selectors = [
            'img[class*="logo"]',
            'img[alt*="logo"]',
            'img[src*="logo"]',
            '.logo img',
            '.brand img',
            'header img',
            'img[class*="icon"]'
        ]
        
        for selector in logo_selectors:
            img = soup.select_one(selector)
            if img and img.get('src'):
                src = img['src']
                if src.startswith('/'):
                    src = urljoin(url, src)
                # Prefer larger images
                if any(size in src for size in ['512', '256', 'large', 'high']):
                    logo = src
                    break
                elif not logo:  # Use as fallback
                    logo = src

    # External link
    external = extract_external_link(soup, url)

    # Enhanced pricing extraction - look for specific pricing elements first
    pricing = None
    
    # Look for pricing in structured elements first
    pricing_selectors = [
        '[class*="pricing"]',
        '[class*="price"]',
        '.tool-pricing',
        '.price-info',
        '[data-pricing]',
        '.badge[class*="price"]',
        '.tag[class*="price"]'
    ]
    
    for selector in pricing_selectors:
        pricing_elem = soup.select_one(selector)
        if pricing_elem:
            pricing_text = pricing_elem.get_text(strip=True)
            if pricing_text and any(word in pricing_text.lower() for word in ['free', 'paid', 'freemium', '$']):
                pricing = pricing_text
                break
    
    # Fallback to text analysis if no structured pricing found
    if not pricing:
        text_blob = soup.get_text(separator=" ", strip=True)
        pricing = infer_pricing(text_blob)
    
    # Extract tags
    tags = []
    
    # Look for tags in various possible locations
    tag_selectors = [
        '.tag',
        '.tags a',
        '.category',
        '.categories a',
        '[class*="tag"]',
        '[class*="category"]',
        '.tool-tags a',
        '.tool-categories a',
        'a[href*="/tag/"]',
        'a[href*="/category/"]'
    ]
    
    for selector in tag_selectors:
        tag_elements = soup.select(selector)
        for tag_elem in tag_elements:
            tag_text = tag_elem.get_text(strip=True)
            if tag_text and len(tag_text) < 30 and tag_text not in tags:
                tags.append(tag_text)
        
        # Limit to first 5 tags to keep it manageable
        if len(tags) >= 5:
            break

    # Normalize and clean
    title = normalize_whitespace(title or "")
    desc = normalize_whitespace(desc or "")
    
    # Clean description of common artifacts and formatting issues
    if desc:
        # Remove numbers and upvote text that appears in scraped content
        desc = re.sub(r'^\d+\s*upvote\s*', '', desc, flags=re.IGNORECASE)
        desc = re.sub(r'\d+upvote', '', desc, flags=re.IGNORECASE)
        
        # Remove "Description:" prefix if present
        desc = re.sub(r'^description:\s*', '', desc, flags=re.IGNORECASE)
        
        # Clean up multiple periods and ellipsis
        desc = re.sub(r'\.{4,}', '...', desc)
        desc = re.sub(r'\.{3}\.+', '...', desc)
        
        # Remove any trailing cut-off words or incomplete sentences
        if desc.endswith('...'):
            desc = desc[:-3].strip()
            # Find the last complete sentence
            last_period = desc.rfind('.')
            if last_period > len(desc) * 0.7:  # If we have a sentence ending in the last 30%
                desc = desc[:last_period + 1]
        
        # Ensure proper sentence endings
        if desc and not desc.endswith(('.', '!', '?')):
            desc += '.'
    
    # Ensure description is substantial but not too long
    if desc and len(desc) > 800:
        desc = desc[:800]
        # Cut at last complete sentence
        last_period = desc.rfind('.')
        if last_period > 400:  # Keep if we have substantial content
            desc = desc[:last_period + 1]

    return {
        "source_url": url,
        "title": title,
        "description": desc,
        "logo_url": logo,
        "external_url": external,
        "pricing": pricing,
        "tags": tags[:5]  # Limit to 5 most relevant tags
    }

def discover_tool_pages():
    """Discover tool pages from sitemap or fallback methods"""
    import logging
    logger = logging.getLogger("ft_poster")
    
    sitemap_urls = get_sitemap_urls()
    logger.info(f"Found {len(sitemap_urls)} sitemap URLs: {sitemap_urls}")
    
    all_pages = []
    
    # Try sitemap first
    for sm_url in sitemap_urls:
        try:
            pages = parse_sitemap(sm_url)
            logger.info(f"Sitemap {sm_url} has {len(pages)} pages")
            
            # If it's a sitemap index, get child sitemaps
            if any("sitemap" in p.lower() for p in pages):
                for child_sm in pages:
                    if "sitemap" in child_sm.lower():
                        try:
                            child_pages = parse_sitemap(child_sm)
                            logger.info(f"Child sitemap {child_sm} has {len(child_pages)} pages")
                            all_pages.extend(child_pages)
                        except Exception as e:
                            logger.warning(f"Failed to parse child sitemap {child_sm}: {e}")
                            continue
            else:
                all_pages.extend(pages)
        except Exception as e:
            logger.warning(f"Failed to parse sitemap {sm_url}: {e}")
            continue
    
    # Fallback: scrape main page if no sitemap worked
    if not all_pages:
        logger.info("No sitemap pages found, trying fallback scraping...")
        all_pages = fallback_discover_tools()
    
    logger.info(f"Total pages found: {len(all_pages)}")
    
    # Filter to likely tool pages
    tool_pages = [p for p in all_pages if looks_like_tool(p)]
    logger.info(f"Filtered to {len(tool_pages)} tool pages")
    
    # Sort by URL (newer tools often have higher IDs or dates)
    return sorted(tool_pages, reverse=True)

def fallback_discover_tools():
    """Fallback method to discover tool pages by scraping the main page"""
    import logging
    logger = logging.getLogger("ft_poster")
    
    try:
        # Try different pages that might list tools
        search_pages = [
            urljoin(BASE, "/"),
            urljoin(BASE, "/tools"),
            urljoin(BASE, "/latest"),
            urljoin(BASE, "/newest"),
            urljoin(BASE, "/browse"),
        ]
        
        tool_urls = []
        
        for page_url in search_pages:
            try:
                logger.info(f"Scraping page: {page_url}")
                r = requests.get(page_url, headers=HEADERS, timeout=15)
                if r.status_code == 200:
                    soup = BeautifulSoup(r.text, "html.parser")
                    # Find links that look like tools
                    for a in soup.find_all('a', href=True):
                        href = a['href']
                        if href.startswith('/'):
                            full_url = urljoin(BASE, href)
                        elif href.startswith('http') and BASE in href:
                            full_url = href
                        else:
                            continue
                        
                        if looks_like_tool(full_url):
                            tool_urls.append(full_url)
                    
                    logger.info(f"Found {len(tool_urls)} potential tool URLs from {page_url}")
                    
                    # If we found some, don't need to try other pages
                    if tool_urls:
                        break
                        
            except Exception as e:
                logger.warning(f"Failed to scrape {page_url}: {e}")
                continue
        
        # Remove duplicates while preserving order
        seen = set()
        unique_urls = []
        for url in tool_urls:
            if url not in seen:
                seen.add(url)
                unique_urls.append(url)
        
        logger.info(f"Fallback scraping found {len(unique_urls)} unique tool URLs")
        return unique_urls
        
    except Exception as e:
        logger.error(f"Fallback scraping failed: {e}")
        return []

def get_recent_candidates(limit=10):
    pages = discover_tool_pages()
    candidates = []
    # If limit is higher (fallback search), look at more pages
    search_window = min(100, len(pages)) if limit > 10 else 50
    
    for u in pages[:search_window]:
        try:
            data = fetch_tool_data(u)
            # Enhanced quality checks - require title, logo, and substantial description
            title = data.get("title", "")
            description = data.get("description", "")
            logo_url = data.get("logo_url", "")
            
            # Quality filters
            if (title and len(title) > 3 and 
                logo_url and 
                description and len(description) > 200 and  # Require more substantial description
                not title.lower().startswith('untitled') and
                'placeholder' not in logo_url.lower() and
                len(title.split()) > 1):  # Prefer multi-word titles
                
                candidates.append(data)
                if len(candidates) >= limit:
                    break
        except Exception as e:
            continue
    return candidates
