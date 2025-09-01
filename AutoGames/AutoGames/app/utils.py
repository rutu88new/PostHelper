import re
import time
import logging
from html import escape as html_escape
import html

def sleep_safely(seconds: float):
    try:
        time.sleep(seconds)
    except Exception:
        pass

def clean_text(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r'\s+', ' ', s).strip()
    return s

def html_bold(s: str) -> str:
    return f"<b>{html_escape(s)}</b>"

def html_ital(s: str) -> str:
    return f"<i>{html_escape(s)}</i>"

def sanitize_for_html(text: str) -> str:
    """Escape text for safe HTML usage in Telegram"""
    if not text:
        return ""

    # Remove problematic characters that might break HTML
    text = text.replace('\n', ' ')  # Replace newlines with spaces
    text = text.replace('\r', ' ')  # Replace carriage returns
    text = re.sub(r'\s+', ' ', text)  # Normalize whitespace

    # Escape HTML entities (but don't double escape)
    text = html.escape(text, quote=False)

    return text.strip()

def match_host_priority(url: str, priorities: list[str]) -> int:
    u = url.lower()
    for idx, key in enumerate(priorities):
        if key in u:
            return idx
    return len(priorities) + 100

def censor_explicit_content(text: str) -> str:
    """Censor explicit words to keep content safe for channels"""
    if not text:
        return text

    # List of words to censor with their censored versions
    explicit_words = {
        'sex': 's*x',
        'porn': 'p*rn',
        'dick': 'd*ck',
        'pussy': 'p*ssy',
        'cock': 'c*ck',
        'cum': 'c*m',
        'fuck': 'f*ck',
        'shit': 's*it',
        'ass': 'a*s',
        'tits': 't*ts',
        'boobs': 'b*obs',
        'nude': 'n*de',
        'naked': 'n*ked',
        'nsfw': 'n*fw',
        'xxx': 'x*x',
        'erotic': 'er*tic',
        'sexual': 's*xual',
        'orgasm': 'org*sm',
        'penetration': 'pen*tration',
        'masturbation': 'mast*rbation',
        'dildo': 'd*ldo',
        'vibrator': 'vibr*tor'
    }

    result = text

    # Replace explicit words (case insensitive)
    for word, censored in explicit_words.items():
        # Use word boundaries to avoid partial matches
        pattern = r'\b' + re.escape(word) + r'\b'
        result = re.sub(pattern, censored, result, flags=re.IGNORECASE)

    return result