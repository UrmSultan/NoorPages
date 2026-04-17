## NoorPages bot (MVP)

Telegram bot to track reading progress (current page) per user with a personal daily minimum, store everything in SQLite, and optionally export logs to Google Sheets.

### Requirements

- Python 3.13+
- `uv`

### Setup

Create a local `.env` file (based on `.env.example`) and set at least `BOT_TOKEN`.

Install deps:

```bash
uv sync
```

Run:

```bash
uv run python main.py
```

### Commands (MVP)

- `/start` — create profile
- `/min 10` — set your daily minimum pages (default 3)
- `/page 120` — set current page
- `/plus 10` — add pages
- `/today` — today progress vs your minimum
- `/me` — quick profile summary

### Google Sheets export (optional)

Set `GOOGLE_SERVICE_ACCOUNT_JSON`, `GOOGLE_SHEET_ID` and (optionally) `GOOGLE_SHEET_TAB` in `.env`.
The bot will append one row per reading event.
