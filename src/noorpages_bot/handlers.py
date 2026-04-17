from __future__ import annotations

from dataclasses import dataclass

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from noorpages_bot.db import Database, ReadingEvent, User
from noorpages_bot.sheets import SheetsClient


@dataclass(frozen=True, slots=True)
class Deps:
    db: Database
    sheets: SheetsClient | None


router = Router()


def _parse_int_arg(text: str) -> int | None:
    parts = (text or "").split(maxsplit=1)
    if len(parts) < 2:
        return None
    try:
        return int(parts[1].strip())
    except ValueError:
        return None


def _parse_text_arg(text: str) -> str | None:
    parts = (text or "").split(maxsplit=1)
    if len(parts) < 2:
        return None
    s = parts[1].strip()
    return s or None


async def _ensure_user(message: Message, deps: Deps) -> User:
    assert message.from_user is not None
    u = await deps.db.upsert_user(
        tg_id=message.from_user.id,
        tg_username=message.from_user.username,
        display_name=message.from_user.full_name,
    )
    return u


async def _log_to_sheets(
    deps: Deps,
    *,
    user: User,
    event: ReadingEvent,
) -> None:
    if deps.sheets is None:
        return
    deps.sheets.append_reading_event(
        created_at=event.created_at,
        day=event.day,
        tg_id=user.tg_id,
        username=user.tg_username,
        display_name=user.display_name,
        pages_delta=event.pages_delta,
        new_page=event.new_page,
        daily_min_pages=user.daily_min_pages,
    )


@router.message(Command("start"))
async def cmd_start(message: Message, deps: Deps) -> None:
    user = await _ensure_user(message, deps)
    await message.answer(
        "\n".join(
            [
                "Привет! Я помогу отслеживать прочитанные страницы.",
                f"Текущая страница: {user.current_page}",
                f"Твой минимум в день: {user.daily_min_pages} стр.",
                "",
                "Команды:",
                "/min 10 — установить минимум страниц в день",
                "/page 120 — поставить текущую страницу",
                "/plus 10 — добавить страницы",
                "/today — прогресс за сегодня",
                "/me — краткая сводка",
            ]
        )
    )


@router.message(Command("min"))
async def cmd_min(message: Message, deps: Deps) -> None:
    user = await _ensure_user(message, deps)
    pages = _parse_int_arg(message.text or "")
    if pages is None or pages <= 0:
        await message.answer("Формат: /min 10 (число должно быть > 0)")
        return
    await deps.db.set_daily_min(user.id, pages)
    await message.answer(f"Ок. Твой минимум: {pages} стр/день.")


@router.message(Command("plus"))
async def cmd_plus(message: Message, deps: Deps) -> None:
    user = await _ensure_user(message, deps)
    delta = _parse_int_arg(message.text or "")
    if delta is None or delta == 0:
        await message.answer("Формат: /plus 10 (число не должно быть 0)")
        return
    event = await deps.db.add_pages(user.id, delta)
    await _log_to_sheets(deps, user=user, event=event)
    await message.answer(f"+{delta} → стр. {event.new_page}")


@router.message(Command("page"))
async def cmd_page(message: Message, deps: Deps) -> None:
    user = await _ensure_user(message, deps)
    new_page = _parse_int_arg(message.text or "")
    if new_page is None or new_page < 0:
        await message.answer("Формат: /page 120 (число должно быть >= 0)")
        return
    try:
        event = await deps.db.set_page(user.id, new_page)
    except ValueError as e:
        await message.answer(str(e))
        return
    await _log_to_sheets(deps, user=user, event=event)
    sign = "+" if event.pages_delta > 0 else ""
    await message.answer(f"{sign}{event.pages_delta} → стр. {event.new_page}")


@router.message(Command("today"))
async def cmd_today(message: Message, deps: Deps) -> None:
    user = await _ensure_user(message, deps)
    total = await deps.db.get_today_total(user.id)
    left = max(0, user.daily_min_pages - total)
    status = "✅ минимум выполнен" if left == 0 else f"осталось {left} стр. до минимума"
    await message.answer(
        "\n".join(
            [
                f"Сегодня: {total} стр. (минимум {user.daily_min_pages}) — {status}",
                f"Текущая страница: {user.current_page}",
            ]
        )
    )


@router.message(Command("me"))
async def cmd_me(message: Message, deps: Deps) -> None:
    user = await _ensure_user(message, deps)
    total = await deps.db.get_today_total(user.id)
    await message.answer(
        "\n".join(
            [
                f"Профиль: {user.display_name or '—'} (@{user.tg_username or '—'})",
                f"Минимум: {user.daily_min_pages} стр/день",
                f"Сегодня: {total} стр.",
                f"Текущая страница: {user.current_page}",
            ]
        )
    )

