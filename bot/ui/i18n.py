from typing import Any

from aiogram.types import BotCommand

from bot.db.models import UserStatus
from bot.ui import texts_fa
from bot.ui.i18n_data import TRANSLATIONS_DE, TRANSLATIONS_EN, TRANSLATIONS_FA_EXTRA

SUPPORTED_LANGS = ("fa", "en", "de")

LANG_LABELS = {
    "fa": "🇮🇷 فارسی",
    "en": "🇺🇸 English",
    "de": "🇩🇪 Deutsch",
}

_CATALOG: dict[str, dict[str, str]] = {
    "fa": TRANSLATIONS_FA_EXTRA,
    "en": TRANSLATIONS_EN,
    "de": TRANSLATIONS_DE,
}


def normalize_lang(code: str | None) -> str:
    if not isinstance(code, str) or not code.strip():
        return "fa"
    base = code.strip().lower().split("-")[0].split("_")[0]
    if base in SUPPORTED_LANGS:
        return base
    return "fa"


def tr(lang: str | None, key: str, **kwargs: Any) -> str:
    norm = normalize_lang(lang)
    template = _CATALOG.get(norm, {}).get(key)
    if template is None:
        template = TRANSLATIONS_FA_EXTRA.get(key)
    if template is None:
        template = getattr(texts_fa, key, key)
    if kwargs:
        return template.format(**kwargs)
    return template


def status_label(status: str, lang: str = "fa") -> str:
    mapping = {
        UserStatus.ACTIVE.value: "STATUS_ACTIVE",
        UserStatus.DEPLETED.value: "STATUS_DEPLETED",
        UserStatus.EXPIRED.value: "STATUS_EXPIRED",
        UserStatus.DISABLED.value: "STATUS_DISABLED",
        UserStatus.UNHEALTHY.value: "STATUS_UNHEALTHY",
    }
    key = mapping.get(status)
    return tr(lang, key) if key else status


def section_label(section: str, lang: str = "fa") -> str:
    if section == "tunnel":
        return tr(lang, "SECTION_TUNNEL")
    return tr(lang, "SECTION_NORMAL")


def localized_commands(lang: str, is_admin: bool = False) -> list[BotCommand]:
    cmds = [
        BotCommand(command="start", description=tr(lang, "CMD_DESC_START")),
        BotCommand(command="menu", description=tr(lang, "CMD_DESC_MENU")),
        BotCommand(command="lang", description=tr(lang, "CMD_DESC_LANG")),
        BotCommand(command="currency", description=tr(lang, "CMD_DESC_CURRENCY")),
    ]
    if is_admin:
        cmds.append(BotCommand(command="admin", description=tr(lang, "CMD_DESC_ADMIN")))
    return cmds
