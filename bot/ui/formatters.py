from datetime import datetime, timezone

import jdatetime

BYTES_PER_GB = 1024**3
PERSIAN_DIGITS_MAP = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

CURRENCY_LABELS: dict[str, str] = {
    "IRT": "🇮🇷 تومان (IRT)",
    "EUR": "🇪🇺 Euro (€)",
    "USD": "🇺🇸 US Dollar ($)",
}
SUPPORTED_CURRENCIES: tuple[str, ...] = ("IRT", "EUR", "USD")


def bidi_isolate(text: str) -> str:
    return f"\u2068{text}\u2069"


def ltr_isolate(text: str) -> str:
    return f"\u2066{text}\u2069"


def rtl_isolate(text: str) -> str:
    return f"\u2067{text}\u2069"


def dir_mark(lang: str = "fa") -> str:
    return "\u200f" if lang == "fa" else "\u200e"


def normalize_currency(curr: str | None) -> str:
    val = (curr or "IRT").strip().upper()
    return val if val in SUPPORTED_CURRENCIES else "IRT"


def format_currency_amount(
    amount_toman: int,
    currency: str = "IRT",
    eur_rate: int = 70000,
    usd_rate: int = 65000,
    lang: str = "fa",
    short: bool = False,
) -> str:
    curr = normalize_currency(currency)
    if curr == "EUR" and eur_rate > 0:
        return ltr_isolate(f"€{amount_toman / eur_rate:,.2f}")
    if curr == "USD" and usd_rate > 0:
        return ltr_isolate(f"${amount_toman / usd_rate:,.2f}")
    if lang == "fa":
        unit = "ت" if short else "تومان"
        return rtl_isolate(f"{to_persian_digits(f'{amount_toman:,}')} {unit}")
    unit = "T" if short else "Toman"
    return ltr_isolate(f"{amount_toman:,} {unit}")


def parse_user_amount_to_toman(
    raw: str,
    currency: str = "IRT",
    eur_rate: int = 70000,
    usd_rate: int = 65000,
) -> int | None:
    clean = (
        raw.strip()
        .replace(" ", "")
        .replace("€", "")
        .replace("$", "")
        .translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    )
    curr = normalize_currency(currency)
    if "," in clean and "." in clean:
        clean = clean.replace(",", "")
    elif curr != "IRT":
        clean = clean.replace(",", ".")
    else:
        clean = clean.replace(",", "")

    if curr == "IRT":
        if not clean.isdigit():
            return None
        val = int(clean)
        return val if val >= 1000 else None
    try:
        val_f = float(clean)
    except ValueError:
        return None
    if val_f <= 0:
        return None
    rate = eur_rate if curr == "EUR" else usd_rate
    toman = int(round(val_f * max(1, rate)))
    return toman if toman >= 1000 else None


def to_persian_digits(val: str | int | float) -> str:

    return str(val).translate(PERSIAN_DIGITS_MAP)


def format_bytes(bytes_count: int, use_persian_digits: bool = True, lang: str = "fa") -> str:

    if bytes_count < 0:
        bytes_count = 0
    gb = bytes_count / BYTES_PER_GB
    formatted = f"{gb:.2f} GB"
    if use_persian_digits and lang == "fa":
        return to_persian_digits(formatted)
    return formatted


def bytes_to_gb_float(bytes_count: int) -> float:

    return round(bytes_count / BYTES_PER_GB, 2)


def gb_to_bytes(gb: float | int) -> int:

    return int(round(gb * BYTES_PER_GB))


def format_remaining_time(expiry_at: datetime, lang: str = "fa") -> str:

    now = datetime.now(timezone.utc)
    if expiry_at.tzinfo is None:
        expiry_at = expiry_at.replace(tzinfo=timezone.utc)

    if now >= expiry_at:
        if lang == "en":
            return "Expired"
        if lang == "de":
            return "Abgelaufen"
        return "منقضی شده"

    diff = expiry_at - now
    days = diff.days
    hours = diff.seconds // 3600

    if lang == "en":
        if days > 0 and hours > 0:
            return f"{days}d {hours}h"
        if days > 0:
            return f"{days}d"
        if hours > 0:
            return f"{hours}h"
        minutes = max(1, (diff.seconds % 3600) // 60)
        return f"{minutes}m"

    if lang == "de":
        if days > 0 and hours > 0:
            return f"{days}T {hours}Std"
        if days > 0:
            return f"{days}T"
        if hours > 0:
            return f"{hours}Std"
        minutes = max(1, (diff.seconds % 3600) // 60)
        return f"{minutes}Min"

    if days > 0 and hours > 0:
        res = f"{days} روز و {hours} ساعت"
    elif days > 0:
        res = f"{days} روز"
    elif hours > 0:
        res = f"{hours} ساعت"
    else:
        minutes = max(1, (diff.seconds % 3600) // 60)
        res = f"{minutes} دقیقه"

    return to_persian_digits(res)


def format_jalali_date(dt: datetime | None, include_time: bool = True) -> str:

    if dt is None:
        return "—"

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    j_dt = jdatetime.datetime.fromgregorian(datetime=dt)
    if include_time:
        pattern = "%Y/%m/%d - %H:%M"
    else:
        pattern = "%Y/%m/%d"

    formatted = j_dt.strftime(pattern)
    return to_persian_digits(formatted)


def format_date_localized(dt: datetime | None, lang: str = "fa", include_time: bool = True) -> str:
    if lang == "fa":
        return format_jalali_date(dt, include_time=include_time)
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if include_time:
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    return dt.strftime("%Y-%m-%d")


def format_progress_bar(
    used_bytes: int, total_bytes: int, length: int = 10, lang: str = "fa"
) -> str:

    if total_bytes <= 0:
        percent = 0.0
    else:
        percent = min(100.0, max(0.0, (used_bytes / total_bytes) * 100.0))

    filled = min(length, int(round((percent / 100.0) * length)))
    empty = length - filled

    bar = ("▓" * filled) + ("░" * empty)
    pct_val = f"{int(round(percent))}%"
    pct_text = to_persian_digits(pct_val) if lang == "fa" else pct_val
    return f"{bar} {pct_text}"


def format_toman_localized(amount: int, lang: str = "fa") -> str:
    if lang in ("en", "de"):
        return f"{amount:,} Toman"
    return f"{to_persian_digits(f'{amount:,}')} تومان"


def format_vol_short(gb: float, lang: str = "fa") -> str:
    if gb <= 0:
        if lang == "en":
            return "Unlimited"
        if lang == "de":
            return "Unbegrenzt"
        return "نامحدود"
    if lang == "fa":
        return f"{to_persian_digits(f'{gb:g}')} گیگ"
    return f"{gb:g} GB"


def rtl_join(parts: list[str], lang: str = "fa", sep: str = " • ") -> str:
    clean = [p for p in parts if p]
    if lang == "fa":
        return "\u200f" + f"\u200f{sep}\u200f".join(clean)
    return sep.join(clean)


def split_long_message(text: str, max_length: int = 4000) -> list[str]:

    if len(text) <= max_length:
        return [text]

    chunks: list[str] = []
    lines = text.split("\n")
    current_chunk: list[str] = []
    current_len = 0

    for line in lines:
        line_len = len(line) + 1
        if current_len + line_len > max_length:
            if current_chunk:
                chunks.append("\n".join(current_chunk))
                current_chunk = []
                current_len = 0

            while len(line) > max_length:
                chunks.append(line[:max_length])
                line = line[max_length:]
            if line:
                current_chunk.append(line)
                current_len = len(line) + 1
        else:
            current_chunk.append(line)
            current_len += line_len

    if current_chunk:
        chunks.append("\n".join(current_chunk))

    return chunks
