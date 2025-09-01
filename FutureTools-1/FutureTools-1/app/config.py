import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Bot Configuration
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
ADMIN_SECRET = os.environ.get("ADMIN_SECRET", "")
# POST_TIME_IST removed - running on-demand only
SOURCE_BASE_URL = os.environ.get("SOURCE_BASE_URL", "https://www.futuretools.io")

# Validate required variables
if not TELEGRAM_BOT_TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN is required")
if not TELEGRAM_CHAT_ID:
    raise ValueError("TELEGRAM_CHAT_ID is required")
if not ADMIN_SECRET:
    raise ValueError("ADMIN_SECRET is required for security")