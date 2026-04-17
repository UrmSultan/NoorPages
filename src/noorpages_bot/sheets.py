from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


@dataclass(frozen=True, slots=True)
class SheetsSettings:
    service_account_json: Path
    spreadsheet_id: str
    tab_name: str


class SheetsClient:
    def __init__(self, settings: SheetsSettings) -> None:
        self._settings = settings

        creds = Credentials.from_service_account_file(
            settings.service_account_json.as_posix(),
            scopes=SCOPES,
        )
        self._svc = build("sheets", "v4", credentials=creds, cache_discovery=False)

    @staticmethod
    def _utc_now_iso() -> str:
        return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    def append_reading_event(
        self,
        *,
        created_at: str,
        day: str,
        tg_id: int,
        username: str | None,
        display_name: str | None,
        pages_delta: int,
        new_page: int,
        daily_min_pages: int,
    ) -> None:
        values = [
            [
                created_at,
                day,
                str(tg_id),
                username or "",
                display_name or "",
                str(pages_delta),
                str(new_page),
                str(daily_min_pages),
                self._utc_now_iso(),
            ]
        ]

        rng = f"{self._settings.tab_name}!A1"
        self._svc.spreadsheets().values().append(
            spreadsheetId=self._settings.spreadsheet_id,
            range=rng,
            valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS",
            body={"values": values},
        ).execute()

