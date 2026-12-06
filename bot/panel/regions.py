import asyncio
import logging
import socket
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

REGION_CATALOG: dict[str, tuple[str, dict[str, str]]] = {
    "DE": ("🇩🇪", {"fa": "آلمان", "en": "Germany", "de": "Deutschland"}),
    "FI": ("🇫🇮", {"fa": "فنلاند", "en": "Finland", "de": "Finnland"}),
    "NL": ("🇳🇱", {"fa": "هلند", "en": "Netherlands", "de": "Niederlande"}),
    "FR": ("🇫🇷", {"fa": "فرانسه", "en": "France", "de": "Frankreich"}),
    "GB": ("🇬🇧", {"fa": "انگلیس", "en": "UK", "de": "Großbritannien"}),
    "US": ("🇺🇸", {"fa": "آمریکا", "en": "USA", "de": "USA"}),
    "TR": ("🇹🇷", {"fa": "ترکیه", "en": "Turkey", "de": "Türkei"}),
    "AE": ("🇦🇪", {"fa": "امارات", "en": "UAE", "de": "VAE"}),
    "SE": ("🇸🇪", {"fa": "سوئد", "en": "Sweden", "de": "Schweden"}),
    "CH": ("🇨🇭", {"fa": "سوئیس", "en": "Switzerland", "de": "Schweiz"}),
    "AT": ("🇦🇹", {"fa": "اتریش", "en": "Austria", "de": "Österreich"}),
    "CA": ("🇨🇦", {"fa": "کانادا", "en": "Canada", "de": "Kanada"}),
    "SG": ("🇸🇬", {"fa": "سنگاپور", "en": "Singapore", "de": "Singapur"}),
    "JP": ("🇯🇵", {"fa": "ژاپن", "en": "Japan", "de": "Japan"}),
    "PL": ("🇵🇱", {"fa": "لهستان", "en": "Poland", "de": "Polen"}),
    "IT": ("🇮🇹", {"fa": "ایتالیا", "en": "Italy", "de": "Italien"}),
    "ES": ("🇪🇸", {"fa": "اسپانیا", "en": "Spain", "de": "Spanien"}),
    "IR": ("🇮🇷", {"fa": "ایران", "en": "Iran", "de": "Iran"}),
    "RU": ("🇷🇺", {"fa": "روسیه", "en": "Russia", "de": "Russland"}),
    "UA": ("🇺🇦", {"fa": "اوکراین", "en": "Ukraine", "de": "Ukraine"}),
}


def country_code_to_flag(code: str) -> str:
    clean = (code or "").strip().upper()
    if len(clean) != 2 or not clean.isalpha():
        return ""
    return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in clean)


def format_region_label(
    region_code: str = "",
    region_flag: str = "",
    region_name: str = "",
    lang: str = "fa",
) -> str:
    code = (region_code or "").strip().upper()
    if code in REGION_CATALOG:
        flag, names = REGION_CATALOG[code]
        use_flag = region_flag or flag
        loc_name = names.get(lang) or names["en"]
        return f"{use_flag} {loc_name}".strip()
    flag = region_flag or country_code_to_flag(code)
    name = (region_name or code).strip()
    if flag and name:
        return f"{flag} {name}"
    return flag or name


async def detect_region_for_url(base_url: str) -> tuple[str, str, str]:
    try:
        parsed = urlparse(base_url if "://" in base_url else f"https://{base_url}")
        host = parsed.hostname
        if not host:
            return "", "", ""
        loop = asyncio.get_running_loop()
        ip = await loop.run_in_executor(None, socket.gethostbyname, host)
        async with httpx.AsyncClient(timeout=3.5) as client:
            resp = await client.get(
                f"http://ip-api.com/json/{ip}?fields=status,countryCode,country"
            )
            if resp.status_code == 200:
                data = resp.json()
                if data.get("status") == "success":
                    cc = str(data.get("countryCode") or "").upper()
                    cname = str(data.get("country") or "")
                    flag = (
                        REGION_CATALOG[cc][0] if cc in REGION_CATALOG else country_code_to_flag(cc)
                    )
                    return cc, flag, cname
    except Exception as e:
        logger.debug("Region auto-detect skipped for %s: %s", base_url, e)
    return "", "", ""
