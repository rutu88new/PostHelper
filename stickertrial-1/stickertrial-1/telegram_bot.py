import os, requests
from config import ANNOUNCEMENT_CHANNEL_ID

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "@yourchannel")
OWNER_USER_ID = os.getenv("OWNER_USER_ID")

def create_pack(name, title, first_file):
    """Create new video sticker pack using new Bot API format"""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/createNewStickerSet"

    # Check if file is video sticker (webm) or static (webp)
    is_video = str(first_file).endswith('.webm')

    with open(first_file, "rb") as f:
        if is_video:
            # New Bot API format for video stickers
            files = {"sticker": f}
            data = {
                "user_id": OWNER_USER_ID,
                "name": name,
                "title": title,
                "sticker_format": "video",
                "stickers": f'[{{"sticker": "attach://sticker", "emoji_list": ["💦"]}}]'
            }
        else:
            # New Bot API format for static stickers  
            files = {"sticker": f}
            data = {
                "user_id": OWNER_USER_ID,
                "name": name,
                "title": title,
                "sticker_format": "static",
                "stickers": f'[{{"sticker": "attach://sticker", "emoji_list": ["💦"]}}]'
            }

        r = requests.post(url, data=data, files=files)
        print("createNewStickerSet:", r.text)
        return r.json().get("ok", False)

def add_to_pack(name, filepath):
    """Add video sticker to existing pack using new Bot API format"""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/addStickerToSet"

    # Check if file is video sticker
    is_video = str(filepath).endswith('.webm')

    with open(filepath, "rb") as f:
        if is_video:
            # New Bot API format for video stickers
            files = {"sticker": f}
            data = {
                "user_id": OWNER_USER_ID,
                "name": name,
                "sticker": f'{{"sticker": "attach://sticker", "emoji_list": ["💦"]}}',
                "sticker_format": "video"
            }
        else:
            # New Bot API format for static stickers
            files = {"sticker": f}
            data = {
                "user_id": OWNER_USER_ID,
                "name": name,
                "sticker": f'{{"sticker": "attach://sticker", "emoji_list": ["💦"]}}',
                "sticker_format": "static"
            }

        r = requests.post(url, data=data, files=files)
        print("addStickerToSet:", r.text)
        return r.json().get("ok", False)

def post_preview(pack_shortname, channel_username):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    pack_url = f"https://t.me/addstickers/{pack_shortname}"
    data = {
        "chat_id": channel_username,
        "text": f"🔥 Fresh stickers pack created!\n\n{pack_url}",
        "parse_mode": "Markdown"
    }
    r = requests.post(url, data=data)
    print("post_preview:", r.text)
    return r.json().get("ok", False)

def announce_new_pack(pack_shortname, category):
    """Announce new sticker pack creation in configured channel"""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    # Use the obfuscate_category function for better formatting
    formatted_category = obfuscate_category(category)
    
    # Create proper sticker pack URL
    pack_url = f"https://t.me/addstickers/{pack_shortname}"

    # Create inline keyboard with sticker pack button
    keyboard = {
        "inline_keyboard": [[
            {"text": "🔥 Get Stickers", "url": pack_url}
        ]]
    }

    data = {
        "chat_id": ANNOUNCEMENT_CHANNEL_ID,
        "text": f"**New Pack Created**\n\n***{formatted_category}***",
        "parse_mode": "Markdown",
        "reply_markup": str(keyboard).replace("'", '"')
    }

    try:
        r = requests.post(url, data=data)
        result = r.json()
        if result.get("ok"):
            print("✅ Pack announcement sent successfully")
            return True
        else:
            print(f"❌ Failed to send announcement: {result}")
            return False
    except Exception as e:
        print(f"❌ Error sending announcement: {e}")
        return False

def obfuscate_category(category):
    """Convert category to obfuscated format to avoid detection"""
    obfuscation_map = {
        'hardcore': 'HARDC0RE',
        'anal': 'AN4L',
        'milf': 'M1LF',
        'teen': 'T33N',
        'blonde': 'BL0NDE',
        'brunette': 'BRUN3TTE',
        'redhead': 'R3DH34D',
        'amateur': 'AM4T3UR',
        'big-tits': 'B1G T1TS',
        'big-ass': 'B1G 4SS',
        'blowjob': 'BL0WJ0B',
        'lesbian': 'L3SB14N',
        'threesome': 'THR33S0M3',
        'latina': 'L4T1N4',
        'asian': '4S14N',
        'ebony': '3B0NY',
        'mature': 'M4TUR3',
        'petite': 'P3T1T3',
        'busty': 'BUSTY',
        'interracial': '1NT3RR4C14L',
        'creampie': 'CR34MP13',
        'cumshot': 'CUMSH0T',
        'facial': 'F4C14L',
        'deepthroat': 'D33PTH0AT',
        'rough': 'R0UGH',
        'bdsm': 'BDSM',
        'fetish': 'F3T1SH',
        'lingerie': 'L1NG3R13',
        'outdoor': '0UTD00R',
        'public': 'PUBL1C',
        'homemade': 'H0M3M4D3',
        'pov': 'P0V',
        'masturbation': 'M4STUR84T10N',
        'squirting': 'SQU1RT1NG',
        'orgasm': '0RG4SM',
        'college': 'C0LL3G3',
        'schoolgirl': 'SCH00LG1RL',
        'cheerleader': 'CH33RL34D3R',
        'nurse': 'NURS3',
        'secretary': 'S3CR3T4RY',
        'yoga': 'Y0G4',
        'gym': 'GYM',
        'dancing': 'D4NC1NG',
        'strip': 'STR1P',
        'nude': 'NUD3',
        'topless': 'T0PL3SS'
    }

    # Convert to lowercase for lookup
    category_lower = category.lower().replace('_', '-')

    # Return obfuscated version or create one
    if category_lower in obfuscation_map:
        return obfuscation_map[category_lower]
    else:
        # Create simple obfuscation by replacing vowels with numbers
        obfuscated = category.upper()
        obfuscated = obfuscated.replace('A', '4').replace('E', '3').replace('I', '1').replace('O', '0').replace('U', 'U')
        return obfuscated