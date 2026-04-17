from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
import os


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    db_path: Path
    tz: str

    google_service_account_json: Path | None
    google_sheet_id: str | None
    google_sheet_tab: str


def load_settings() -> Settings:
    load_dotenv(override=False)

    bot_token = os.environ.get("BOT_TOKEN")
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is required (set it in .env)")

    db_path = Path(os.environ.get("DB_PATH", "./data/noorpages.sqlite3"))
    tz = os.environ.get("TZ", "UTC")

    gsa = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    sheet_tab = os.environ.get("GOOGLE_SHEET_TAB", "logs")

    return Settings(
        bot_token=bot_token,
        db_path=db_path,
        tz=tz,
        google_service_account_json=Path(gsa) if gsa else None,
        google_sheet_id=sheet_id,
        google_sheet_tab=sheet_tab,
    )

