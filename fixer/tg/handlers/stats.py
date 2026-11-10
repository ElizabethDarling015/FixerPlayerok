"""Раздел «Статистика»: продажи по дням за неделю, итоги за 7/30 дней и сводка за сегодня
(та же, что приходит вечером) — из истории Playerok, одним запросом."""
from __future__ import annotations

import datetime
import html

from aiogram import F, Router
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from loguru import logger

from ...sales_stats import fmt_rub, sum_totals
from .common import nav_row, safe_edit

router = Router(name="stats")

SEPARATOR = "━━━━━━━━━━━━━━━━━━━"


def _digest_module(fixer):
    return next((m for m in fixer.modules if m.name == "digest"), None)


def build_stats_text(l10n, days: dict, today: datetime.date) -> str:
    """Текст статистики по итогам `{день: DayTotals}` за последние 30 дней."""
    week_since = today - datetime.timedelta(days=6)
    month_since = today - datetime.timedelta(days=29)
    lines = [l10n("st_title")]
    week_days = sorted((d for d in days if d >= week_since), reverse=True)
    if any(days[d].count or days[d].refunds for d in week_days):
        for day in week_days:
            t = days[day]
            if not (t.count or t.refunds):
                continue
            line = l10n("st_line", day=day.strftime("%d.%m"), count=t.count,
                        gross=fmt_rub(t.gross), net=fmt_rub(t.net))
            if t.refunds:
                line += l10n("st_line_refunds", count=t.refunds, amount=fmt_rub(t.refunds_gross))
            lines.append(line)
    else:
        lines.append(l10n("st_empty"))

    week = sum_totals(days, week_since)
    month = sum_totals(days, month_since)
    lines.append("")
    for key, total in (("st_total_week", week), ("st_total_month", month)):
        line = l10n(key, count=total.count, gross=fmt_rub(total.gross), net=fmt_rub(total.net))
        if total.refunds:
            line += l10n("st_line_refunds", count=total.refunds, amount=fmt_rub(total.refunds_gross))
        lines.append(line)
    return "\n".join(lines)


@router.callback_query(F.data == "st")
@router.callback_query(F.data == "digest:now")  # кнопка «Сводка сейчас» из старых сообщений
async def cb_stats(query: CallbackQuery, fixer) -> None:
    l10n = fixer.l10n
    module = _digest_module(fixer)
    if module is None:
        await query.answer(l10n("digest_unavailable"), show_alert=True)
        return
    if fixer.account is None:
        await query.answer(l10n("st_offline"), show_alert=True)
        return
    await query.answer()
    builder = InlineKeyboardBuilder()
    builder.row(*nav_row(l10n))
    try:
        days, today = await module.get_days(30)
        text = build_stats_text(l10n, days, today)
        try:
            digest = await module.build_digest(days, today)
            text += "\n" + SEPARATOR + "\n" + digest
        except Exception:
            logger.exception("[stats] Не удалось построить сводку дня")
    except Exception as exc:
        logger.exception("[stats] Не удалось загрузить историю продаж")
        text = l10n("st_title") + "\n\n" + l10n("st_failed", error=html.escape(str(exc)[:200]))
    await safe_edit(query.message, text, builder.as_markup())
