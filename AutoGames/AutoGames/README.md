# AdultGamesWorld -> Telegram Channel Bot

**What it does**
- Scrapes new game posts from `adultgamesworld.com` category pages (Windows / Mac / Android).
- Extracts: title, date, description, tags, preview image, and download links per platform.
- Posts to your Telegram channel with inline buttons (primary link per platform + mirrors).

## Quick start

1. **Clone / unzip** this folder on your server.
2. Create a bot via BotFather and add it as **admin** in your channel.
3. Edit `config.yaml`:
   - `telegram.bot_token`
   - `telegram.channel_id` (e.g. `@your_channel` or `-100123...`)
   - Adjust categories / pages if you want.
4. Install requirements (Python 3.10+ recommended):

```bash
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> Optional: If you switch `enable_playwright_fallback` to true, also run:
>
> ```bash
> pip install playwright
> playwright install
> ```

5. Run once (scrape + post new items):

```bash
python main.py
```

6. **Cron** (recommended) — run every 2 hours:

```bash
# crontab -e
0 */2 * * * /path/to/python /path/to/project/main.py >> /path/to/project/data/cron.log 2>&1
```

## Notes on robustness

- HTTP requests are retried with exponential backoff.
- Parsing aims to be tolerant to structure changes (uses heuristics and regex around headings).
- SQLite persists what was scraped and what was posted to avoid duplicates.
- Logging goes to `data/bot.log` (and stdout).
- Mirrors are prioritized by host list in `config.yaml`. Primary buttons use the top-priority host; mirrors are shown as extra buttons.
- If a listing page or post fails to parse, the error is logged and the run continues (no crash).

## Legal / ethical

- Check the site's Terms of Use before scraping / reposting links.
- Respect rate limits (`request_delay_seconds`).
- Mark your Telegram channel as 18+. You are responsible for content compliance.

Good luck!
