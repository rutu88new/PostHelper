import os

BOT_TOKEN = None  # set via env or override here
OWNER_USER_ID = None  # numeric ID of bot owner
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "@yourchannel")

# Channel ID for sticker pack announcements
ANNOUNCEMENT_CHANNEL_ID = "-1002876880533"  # Change this to your preferred channel

# Extensive categories from RedGifs
CATEGORIES = [
    "blonde", "brunette", "redhead", "milf", "teen", "amateur", "big-tits", "big-ass",
    "anal", "blowjob", "hardcore", "lesbian", "threesome", "latina", "asian", "ebony",
    "bbw", "mature", "young", "petite", "curvy", "busty", "skinny", "thick", "pawg",
    "interracial", "creampie", "cumshot", "facial", "deepthroat", "gagging", "rough",
    "bdsm", "submissive", "dominant", "fetish", "lingerie", "stockings", "pantyhose",
    "outdoor", "public", "beach", "shower", "bathroom", "bedroom", "office", "car",
    "homemade", "pov", "missionary", "doggy", "cowgirl", "reverse-cowgirl", "69",
    "fingering", "masturbation", "toys", "dildo", "vibrator", "squirting", "orgasm",
    "college", "schoolgirl", "cheerleader", "nurse", "maid", "secretary", "teacher",
    "yoga", "gym", "workout", "dancing", "twerking", "strip", "nude", "topless"
]

# Configurable scraping sources - prioritize high quality, no watermark content
SCRAPING_SOURCES = {
    "redgifs": {
        "enabled": True,
        "priority": 1,  # Higher priority = scraped first
        "quality_preference": ["hd", "sd", "gif"],  # Order of quality preference
        "avoid_watermark": True,
        "api_endpoints": [
            "https://api.redgifs.com/v2/gifs/search?search_text={category}&order=trending&count=200",
            "https://api.redgifs.com/v2/gifs/search?search_text={category}&order=new&count=200",
            "https://api.redgifs.com/v2/gifs/search?search_text={category}&order=best&count=200",
            "https://api.redgifs.com/v2/gifs/search?search_text={category}&order=views&count=200",
            "https://api.redgifs.com/v2/tags/{category}/gifs?order=trending&count=200",
            "https://api.redgifs.com/v2/tags/{category}/gifs?order=new&count=200",
            "https://api.redgifs.com/v2/tags/{category}/gifs?order=best&count=200",
            "https://api.redgifs.com/v2/tags/{category}/gifs?order=views&count=200"
        ],
        "web_urls": [
            "https://www.redgifs.com/browse/{category}",
            "https://www.redgifs.com/tags/{category}"
        ]
    },
    "hardgif": {
        "enabled": True,
        "priority": 2,
        "quality_preference": ["hd", "720p", "480p"],
        "avoid_watermark": True,
        "web_urls": [
            "https://hardgif.com/tag/{category}/",
            "https://hardgif.com/search/{category}/",
            "https://hardgif.com/category/{category}/"
        ]
    },
    "porngifmag": {
        "enabled": True,
        "priority": 3,
        "quality_preference": ["hd", "high", "medium"],
        "avoid_watermark": True,
        "web_urls": [
            "https://porngifmag.com/tag/{category}/",
            "https://porngifmag.com/search/{category}/",
            "https://porngifmag.com/category/{category}/"
        ]
    },
    "porngif_xxx": {
        "enabled": True,
        "priority": 4,
        "quality_preference": ["hd", "720p", "480p"],
        "avoid_watermark": True,
        "web_urls": [
            "https://porngif.xxx/tag/{category}/",
            "https://porngif.xxx/search/{category}/",
            "https://porngif.xxx/category/{category}/"
        ]
    },
    "sexgifer": {
        "enabled": True,
        "priority": 5,
        "quality_preference": ["hd", "high", "medium"],
        "avoid_watermark": True,
        "web_urls": [
            "https://sexgifer.com/tag/{category}/",
            "https://sexgifer.com/search/{category}/",
            "https://sexgifer.com/category/{category}/"
        ]
    },
    "pornhub": {
        "enabled": True,
        "priority": 6,
        "quality_preference": ["1080p", "720p", "480p"],
        "avoid_watermark": False,  # Pornhub videos usually have watermarks
        "web_urls": [
            "https://www.pornhub.com/gifs/search?search={category}",
            "https://www.pornhub.com/video/search?search={category}&filter_category=gif"
        ]
    },
    "gfycat": {
        "enabled": False,  # Disabled by default since RedGifs is preferred
        "priority": 7,
        "quality_preference": ["hd", "mobile", "gif"],
        "avoid_watermark": True,
        "web_urls": [
            "https://gfycat.com/gifs/search/{category}"
        ]
    }
}

# Site configuration for backward compatibility
SITES = [
    {"name": "redgifs", "url_template": "https://www.redgifs.com/gifs/{category}?page={page}", "pages": 5},
]