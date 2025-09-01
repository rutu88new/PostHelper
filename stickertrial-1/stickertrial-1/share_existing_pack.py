
import os
from telegram_bot import announce_new_pack, post_preview
from config import CHANNEL_USERNAME

# The pack that was just created
pack_shortname = "dancing_9568_by_testbotbyritvikbot"
category = "dancing"

print("🔄 Sharing existing sticker pack...")

# Share pack in channel if configured
if CHANNEL_USERNAME:
    success = post_preview(pack_shortname, CHANNEL_USERNAME)
    if success:
        print(f"✅ Shared pack in {CHANNEL_USERNAME}")
    else:
        print(f"❌ Failed to share in {CHANNEL_USERNAME}")

# Announce in configured announcement channel
success = announce_new_pack(pack_shortname, category)
if success:
    print("✅ Pack announced successfully")
else:
    print("❌ Failed to announce pack")

print(f"📦 Sticker pack: https://t.me/addstickers/{pack_shortname}")
