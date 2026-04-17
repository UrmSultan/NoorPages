from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta, timezone, tzinfo
from pathlib import Path

from dotenv import load_dotenv
import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    db_path: Path
    tz: str
    tzinfo: tzinfo

    google_service_account_json: Path | None
    google_sheet_id: str | None
    google_sheet_tab: str


def _parse_tz(value: str) -> tzinfo:
    v = (value or "").strip()
    if not v:
        return timezone.utc

    if v.upper() == "UTC":
        return timezone.utc

    # Accept simple fixed-offset forms like "+6", "-03", "+06"
    if (v.startswith("+") or v.startswith("-")) and v[1:].isdigit():
        hours = int(v)
        if hours < -23 or hours > 23:
            raise RuntimeError("TZ fixed offset must be between -23 and +23 hours")
        return timezone(timedelta(hours=hours))

    # Fall back to IANA tz database name, e.g. "Asia/Almaty"
    try:
        return ZoneInfo(v)
    except ZoneInfoNotFoundError as e:
        raise RuntimeError(
            "TZ must be 'UTC', a fixed offset like '+6', or an IANA name like 'Asia/Almaty'"
        ) from e


def load_settings() -> Settings:
    load_dotenv(override=False)

    bot_token = os.environ.get("BOT_TOKEN")
    if not bot_token:
        raise RuntimeError("BOT_TOKEN is required (set it in .env)")

    db_path = Path(os.environ.get("DB_PATH", "./data/noorpages.sqlite3"))
    tz = os.environ.get("TZ", "UTC")
    tzinfo = _parse_tz(tz)

    gsa = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    sheet_tab = os.environ.get("GOOGLE_SHEET_TAB", "logs")

    return Settings(
        bot_token=bot_token,
        db_path=db_path,
        tz=tz,
        tzinfo=tzinfo,
        google_service_account_json=Path(gsa) if gsa else None,
        google_sheet_id=sheet_id,
        google_sheet_tab=sheet_tab,
    )

