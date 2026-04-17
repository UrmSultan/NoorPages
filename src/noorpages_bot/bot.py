from __future__ import annotations

import logging

from aiogram import Bot, Dispatcher

from noorpages_bot.config import Settings, load_settings
from noorpages_bot.db import Database
from noorpages_bot.handlers import Deps, router
from noorpages_bot.sheets import SheetsClient, SheetsSettings


async def run_bot(settings: Settings | None = None) -> None:
    logging.basicConfig(level=logging.INFO)

    s = settings or load_settings()

    db = Database(s.db_path, tz=s.tzinfo)
    await db.init()

    sheets: SheetsClient | None = None
    if s.google_service_account_json and s.google_sheet_id:
        try:
            sheets = SheetsClient(
                SheetsSettings(
                    service_account_json=s.google_service_account_json,
                    spreadsheet_id=s.google_sheet_id,
                    tab_name=s.google_sheet_tab,
                    tz=s.tzinfo,
                )
            )
            logging.info("Google Sheets export enabled")
        except Exception:
            logging.exception("Google Sheets init failed; continuing without export")
            sheets = None

    dp = Dispatcher()
    dp.include_router(router)

    bot = Bot(token=s.bot_token)
    await dp.start_polling(bot, deps=Deps(db=db, sheets=sheets))

