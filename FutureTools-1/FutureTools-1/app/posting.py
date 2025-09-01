import json
import requests
from . import config

def send_tool_post(title, description, pricing, logo_url, more_info_url, external_url, tags=None):
    # Format caption for better readability (8-9 lines)
    from .utils import build_caption
    caption = build_caption(title, description, pricing, tags)

    keyboard = {
        "inline_keyboard": [[
            {"text": "More Info", "url": more_info_url},
            {"text": "Visit Tool", "url": external_url or more_info_url}
        ]]
    }

    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendPhoto"
    data = {
        "chat_id": config.TELEGRAM_CHAT_ID,
        "photo": logo_url,
        "caption": caption,
        "parse_mode": "HTML",
        "reply_markup": json.dumps(keyboard)
    }
    resp = requests.post(url, data=data, timeout=30)
    if not resp.ok:
        raise RuntimeError(f"Telegram sendPhoto failed: {resp.status_code} {resp.text}")
    return resp.json()
