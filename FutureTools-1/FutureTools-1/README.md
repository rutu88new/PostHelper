# FutureTools Daily Poster Bot

A Python web service for Render that **scrapes a single new tool each day from FutureTools.io**, formats a clean professional post, and **publishes to your Telegram channel with the tool logo** and **inline buttons** ("More Info" and "Visit Tool").

- **No repetitions**: uses SQLite to keep history.
- **Daily schedule** in Asia/Kolkata timezone (configurable).
- **Manual trigger** endpoint to test a post on demand.
- **Sends the tool logo** with caption.
- **Description**: 4–5 lines, professional tone.
- **Inline buttons** for more info + tool link.

> ⚠️ Make sure your bot is an **admin** in the channel (post messages permission).

---

## Quick Start (Render Free)

1. **Fork / download** this repo and deploy on Render as a **Web Service** (Python).
2. Set these **Environment Variables** in Render:
   - `TELEGRAM_BOT_TOKEN` – your bot token from @BotFather
   - `TELEGRAM_CHAT_ID` – your channel username (e.g., `@mychannel`) *or* numeric chat ID
   - `ADMIN_SECRET` – any long random string to authorize the `/run-now` endpoint
   - `POST_TIME_IST` – daily post time in HH:MM (24h) India time, e.g. `10:00`
   - `SOURCE_BASE_URL` – default `https://www.futuretools.io`
3. Add an **UptimeRobot** monitor to ping `https://<your-render-url>/healthz` every 5 minutes.
4. (Optional) Use `https://<your-render-url>/run-now?secret=<ADMIN_SECRET>` to force a post immediately.

---

## Local Run

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN=123:ABC
export TELEGRAM_CHAT_ID=@yourchannel
export ADMIN_SECRET=supersecret
export POST_TIME_IST=10:00
uvicorn app.app:app --host 0.0.0.0 --port 8000
```

Then open: `http://localhost:8000/run-now?secret=supersecret`

---

## How it Works

- **Scraper** reads the **FutureTools sitemap** to find the latest tool pages, then visits a tool page and extracts:
  - title (OpenGraph or `<h1>`)
  - description (meta description / OpenGraph)
  - logo (OpenGraph image)
  - external tool link (“Visit Website” on the page, or any external link not on futuretools.io)
  - inferred pricing (detects Free / Freemium / Paid / $ amounts)
- **Selector** picks the *best* valid, **not-yet-posted** tool (recent + complete metadata).
- **Poster** sends `sendPhoto` with **HTML** caption and **inline buttons**.
- **DB** (`sqlite`) stores posted URLs and metadata to prevent repeats.

---

## Files

- `app/app.py` – FastAPI service + scheduler
- `app/scraper.py` – FutureTools scraper (sitemap + page parsing)
- `app/posting.py` – Telegram posting (sendPhoto + inline buttons)
- `app/db.py` – SQLite helper to track posted tools
- `app/utils.py` – helpers (text cleaning, pricing inference, picking best tool)
- `requirements.txt` – dependencies
- `render.yaml` – Render blueprint (optional)
- `.env.example` – example env vars

---

## Notes

- This scraper aims to be **polite, single fetch per day**. If FutureTools changes structure, logic falls back to robust OpenGraph/meta extraction.
- The caption uses **HTML parse mode** to avoid MarkdownV2 escaping issues.
- Description is trimmed/normalized to **4–5 lines** for a clean, professional look.
