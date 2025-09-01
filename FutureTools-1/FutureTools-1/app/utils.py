import re
import html
from textwrap import dedent
import textwrap

MAX_CAPTION_LEN = 1024  # Telegram caption hard cap is 1024 for photos when using HTML reliably

def normalize_whitespace(text: str) -> str:
    text = re.sub(r'\s+', ' ', text or '').strip()
    return text

def clamp_description(desc: str, min_lines: int = 6, max_lines: int = 8) -> str:
    """Format into clean pointwise structure with 6-8 lines."""
    if not desc:
        return ""

    # Clean and normalize the description
    desc = normalize_whitespace(desc)

    # Remove common artifacts and duplications
    desc = re.sub(r'\.{3,}', '', desc)  # Remove ellipsis
    desc = re.sub(r'\s+', ' ', desc).strip()  # Normalize spaces
    desc = re.sub(r'^\d+\s*upvote\s*', '', desc, flags=re.IGNORECASE)  # Remove upvote text
    desc = re.sub(r'description:\s*', '', desc, flags=re.IGNORECASE)  # Remove description prefix

    # Split into sentences and clean them
    sentences = re.split(r'(?<=[.!?])\s+', desc)
    clean_sentences = []

    seen_content = set()  # Track content to prevent repetitions

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence or len(sentence) < 10:
            continue

        # Remove duplicate content (check first 20 chars for similarity)
        sentence_key = sentence[:20].lower()
        if sentence_key in seen_content:
            continue
        seen_content.add(sentence_key)

        # Ensure sentence ends properly
        if not sentence.endswith(('.', '!', '?')):
            sentence += '.'

        clean_sentences.append(sentence)

        # Limit to reasonable number of sentences
        if len(clean_sentences) >= 8:
            break

    # Create pointwise structure
    points = []
    current_point = ""
    target_chars = 80

    for sentence in clean_sentences:
        # If this would make the point too long, start a new point
        if current_point and len(current_point + " " + sentence) > target_chars:
            if current_point:
                points.append("• " + current_point.strip())
            current_point = sentence
        else:
            if current_point:
                current_point += " " + sentence
            else:
                current_point = sentence

        # Don't exceed max lines
        if len(points) >= max_lines - 1:
            break

    # Add the last point if there's content
    if current_point and len(points) < max_lines:
        points.append("• " + current_point.strip())

    # If we have too few points, try to split longer ones
    while len(points) < min_lines and any(len(point) > 120 for point in points):
        for i, point in enumerate(points):
            if len(point) > 120:
                # Split at a natural break (comma, semicolon, or middle)
                text = point[2:]  # Remove bullet
                split_pos = text.find(', ')
                if split_pos == -1:
                    split_pos = text.find('; ')
                if split_pos == -1:
                    split_pos = len(text) // 2

                if split_pos > 30:  # Only split if both parts are substantial
                    first_part = text[:split_pos].strip()
                    second_part = text[split_pos:].strip().lstrip(',; ')

                    points[i] = "• " + first_part
                    points.insert(i + 1, "• " + second_part)
                    break

        if len(points) >= min_lines:
            break

    return '\n'.join(points[:max_lines])

def infer_pricing(text_blob: str) -> str:
    t = (text_blob or '').lower()

    # Check for explicit pricing patterns first
    if 'free forever' in t or 'completely free' in t:
        return 'Free'
    if 'freemium' in t or ('free plan' in t and 'paid plan' in t):
        return 'Freemium'
    if 'free trial' in t or 'trial period' in t:
        return 'Paid (Free Trial)'

    # Look for specific price patterns
    m = re.search(r'\$\s?(\d+(?:\.\d{2})?)\s*/\s*(mo|month|mth|monthly)', t)
    if m:
        return f"Paid – ${m.group(1)}/month"

    m2 = re.search(r'\$\s?(\d+(?:\.\d{2})?)\s*/\s*(yr|year|yearly|annual)', t)
    if m2:
        return f"Paid – ${m2.group(1)}/year"

    # Look for any dollar amount
    m3 = re.search(r'\$\s?(\d+(?:\.\d{2})?)', t)
    if m3:
        return f"Paid – ${m3.group(1)}"

    # Check for paid indicators
    if any(indicator in t for indicator in ['paid', 'premium', 'pro plan', 'subscription', 'buy now', 'purchase']):
        return 'Paid'

    # Only return Free if explicitly mentioned and no paid indicators
    if re.search(r'\bfree(?!\s*trial)\b', t) and not any(paid_word in t for paid_word in ['paid', 'premium', 'pro', 'subscription']):
        return 'Free'

    return 'Unknown'

def html_bold(text: str) -> str:
    return f"<b>{html.escape(text)}</b>"

def get_tool_emoji(title, description):
    """Get relevant emoji based on tool type/category"""
    text = (title + " " + description).lower()

    # AI/ML tools
    if any(word in text for word in ['ai', 'artificial intelligence', 'machine learning', 'neural', 'gpt', 'llm']):
        return "🤖"
    # Writing/Content
    if any(word in text for word in ['writing', 'content', 'story', 'blog', 'article', 'copywriting']):
        return "✍️"
    # Design/Creative
    if any(word in text for word in ['design', 'creative', 'art', 'logo', 'graphic', 'visual']):
        return "🎨"
    # Business/Productivity
    if any(word in text for word in ['business', 'productivity', 'task', 'project', 'organize', 'workflow']):
        return "📊"
    # Marketing/Sales
    if any(word in text for word in ['marketing', 'sales', 'seo', 'social media', 'advertising']):
        return "📈"
    # Communication/Social
    if any(word in text for word in ['communication', 'chat', 'social', 'messaging', 'meeting']):
        return "💬"
    # Development/Code
    if any(word in text for word in ['development', 'coding', 'programming', 'developer', 'api', 'code']):
        return "⚡"
    # Analytics/Data
    if any(word in text for word in ['analytics', 'data', 'insights', 'metrics', 'tracking']):
        return "📊"
    # Image/Photo
    if any(word in text for word in ['image', 'photo', 'picture', 'visual', 'avatar']):
        return "🖼️"
    # Video/Audio
    if any(word in text for word in ['video', 'audio', 'music', 'sound', 'podcast']):
        return "🎬"
    # Education/Learning
    if any(word in text for word in ['education', 'learning', 'course', 'tutorial', 'training']):
        return "📚"
    # Finance/Money
    if any(word in text for word in ['finance', 'money', 'investment', 'trading', 'crypto']):
        return "💰"

    # Default
    return "🚀"

def build_caption(title, description, pricing, tags=None):
    """Build HTML-formatted caption with emojis and proper formatting."""
    import html

    title = html.escape(title or "")
    description = html.escape(description or "")
    pricing = html.escape(pricing or "Unknown")

    # Get relevant emoji
    emoji = get_tool_emoji(title, description)

    # Use the improved description formatting
    formatted_desc = clamp_description(description)

    cap = f"{emoji} <b>{title}</b>\n\n{formatted_desc}\n\n💰 <b>Pricing:</b> {pricing}"

    # Add tags if available
    if tags and isinstance(tags, list) and len(tags) > 0:
        # Clean and format tags
        clean_tags = []
        for tag in tags[:4]:  # Limit to 4 tags to save space
            tag = html.escape(str(tag).strip())
            if tag and len(tag) < 25:  # Reasonable tag length
                clean_tags.append(f"#{tag.replace(' ', '')}")

        if clean_tags:
            cap += f"\n\n🏷️ {' '.join(clean_tags)}"

    return cap

def pick_best(candidates):
    """Pick the 'best' candidate: prefer newer and with complete fields (logo, desc, external link)."""
    def score(c):
        s = 0
        if c.get('logo_url'): s += 3
        if c.get('description') and len(c['description']) > 120: s += 3
        if c.get('external_url'): s += 3
        if c.get('pricing') and c['pricing'] != 'Unknown': s += 2
        # freshness bonus (already sorted by latest first typically)
        s += max(0, 5 - candidates.index(c))  # earlier in list, higher
        return s
    if not candidates:
        return None
    candidates = sorted(candidates, key=score, reverse=True)
    return candidates[0]