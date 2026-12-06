import math

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from bot.db.models import BotUser, UserStatus
from bot.ui import texts_fa
from bot.ui.formatters import (
    CURRENCY_LABELS,
    SUPPORTED_CURRENCIES,
    bidi_isolate,
    dir_mark,
    format_currency_amount,
    format_date_localized,
    format_vol_short,
    ltr_isolate,
    rtl_isolate,
    rtl_join,
    to_persian_digits,
)
from bot.ui.i18n import LANG_LABELS, SUPPORTED_LANGS, section_label, tr


def language_selector_keyboard(current_lang: str = "fa", lang: str = "fa") -> InlineKeyboardMarkup:
    rows = []
    for code in SUPPORTED_LANGS:
        mark = "✅ " if code == current_lang else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{mark}{LANG_LABELS[code]}",
                    callback_data=f"set_lang:{code}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def currency_selector_keyboard(
    current_currency: str = "IRT", lang: str = "fa"
) -> InlineKeyboardMarkup:
    rows = []
    for code in SUPPORTED_CURRENCIES:
        mark = "✅ " if code == current_currency else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{dir_mark(lang)}{mark}{CURRENCY_LABELS[code]}",
                    callback_data=f"set_curr:{code}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:wallet"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def main_menu_keyboard(is_super_admin: bool, lang: str = "fa") -> InlineKeyboardMarkup:

    buttons = [
        [InlineKeyboardButton(text=tr(lang, "BTN_CREATE_USER"), callback_data="nav:create_user")],
        [
            InlineKeyboardButton(text=tr(lang, "BTN_USERS_LIST"), callback_data="nav:users:1"),
            InlineKeyboardButton(text=tr(lang, "BTN_BILLING"), callback_data="nav:billing"),
        ],
    ]
    if is_super_admin:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADMIN_PANEL"), callback_data="nav:admin_panel"
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def back_home_keyboard(back_callback: str = "nav:menu", lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data=back_callback),
                InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
            ]
        ]
    )


def cancel_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="nav:cancel")]
        ]
    )


def choose_section_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_SECTION_TUNNEL"), callback_data="create_sec:tunnel"
                ),
                InlineKeyboardButton(
                    text=tr(lang, "BTN_SECTION_NORMAL"), callback_data="create_sec:normal"
                ),
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="nav:cancel")],
        ]
    )


def quick_volume_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="5 GB" if lang != "fa" else "۵ GB", callback_data="vol:5"
                ),
                InlineKeyboardButton(
                    text="10 GB" if lang != "fa" else "۱۰ GB", callback_data="vol:10"
                ),
                InlineKeyboardButton(
                    text="20 GB" if lang != "fa" else "۲۰ GB", callback_data="vol:20"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="50 GB" if lang != "fa" else "۵۰ GB", callback_data="vol:50"
                ),
                InlineKeyboardButton(
                    text="100 GB" if lang != "fa" else "۱۰۰ GB", callback_data="vol:100"
                ),
            ],
            [
                InlineKeyboardButton(text=tr(lang, "BTN_CUSTOM_VALUE"), callback_data="vol:custom"),
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="nav:cancel")],
        ]
    )


def quick_duration_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(lang, "DAYS_UNIT", days=30), callback_data="dur:30"),
                InlineKeyboardButton(text=tr(lang, "DAYS_UNIT", days=60), callback_data="dur:60"),
                InlineKeyboardButton(text=tr(lang, "DAYS_UNIT", days=90), callback_data="dur:90"),
            ],
            [
                InlineKeyboardButton(text=tr(lang, "DAYS_UNIT", days=180), callback_data="dur:180"),
                InlineKeyboardButton(text=tr(lang, "DAYS_UNIT", days=365), callback_data="dur:365"),
            ],
            [
                InlineKeyboardButton(text=tr(lang, "BTN_CUSTOM_VALUE"), callback_data="dur:custom"),
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="nav:cancel")],
        ]
    )


def confirm_keyboard(
    confirm_data: str, cancel_data: str = "nav:cancel", lang: str = "fa"
) -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=tr(lang, "BTN_CONFIRM"), callback_data=confirm_data),
                InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data=cancel_data),
            ]
        ]
    )


def users_list_keyboard(
    users: list[BotUser],
    page: int,
    total_count: int,
    page_size: int = 8,
    is_search: bool = False,
    lang: str = "fa",
) -> InlineKeyboardMarkup:

    buttons: list[list[InlineKeyboardButton]] = []
    total_pages = max(1, math.ceil(total_count / page_size))

    for u in users:
        emoji = texts_fa.STATUS_ACTIVE_EMOJI
        if u.status == UserStatus.DISABLED.value:
            emoji = texts_fa.STATUS_DISABLED_EMOJI
        elif u.status in (UserStatus.DEPLETED.value, UserStatus.EXPIRED.value):
            emoji = texts_fa.STATUS_DEPLETED_EMOJI

        label = f"{emoji} {u.name}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"user_view:{u.id}")])

    nav_row: list[InlineKeyboardButton] = []
    if page > 1:
        nav_row.append(
            InlineKeyboardButton(text=tr(lang, "BTN_PREV"), callback_data=f"nav:users:{page - 1}")
        )

    p_str = to_persian_digits(page) if lang == "fa" else str(page)
    t_str = to_persian_digits(total_pages) if lang == "fa" else str(total_pages)
    nav_row.append(
        InlineKeyboardButton(
            text=tr(lang, "PAGE_COUNTER", page=p_str, total=t_str),
            callback_data="noop",
        )
    )

    if page < total_pages:
        nav_row.append(
            InlineKeyboardButton(text=tr(lang, "BTN_NEXT"), callback_data=f"nav:users:{page + 1}")
        )

    buttons.append(nav_row)

    if is_search:
        buttons.append(
            [InlineKeyboardButton(text=tr(lang, "BTN_CLEAR_SEARCH"), callback_data="nav:users:1")]
        )
    else:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_SEARCH_USER"), callback_data="user_search:start"
                )
            ]
        )

    buttons.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="nav:menu"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def user_card_keyboard(user: BotUser, back_page: int = 1, lang: str = "fa") -> InlineKeyboardMarkup:

    toggle_btn_text = (
        tr(lang, "BTN_USER_ENABLE")
        if user.status == UserStatus.DISABLED.value
        else tr(lang, "BTN_USER_DISABLE")
    )
    toggle_action = "enable" if user.status == UserStatus.DISABLED.value else "disable"

    buttons = [
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_USER_RESET_VOL"), callback_data=f"uact:reset_vol:{user.id}"
            ),
            InlineKeyboardButton(
                text=tr(lang, "BTN_USER_RESET_TIME"), callback_data=f"uact:reset_time:{user.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_USER_CHANGE_VOL"), callback_data=f"uact:change_vol:{user.id}"
            ),
            InlineKeyboardButton(
                text=tr(lang, "BTN_USER_CHANGE_TIME"), callback_data=f"uact:change_time:{user.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_ADD_VOL"), callback_data=f"uact:add_vol:{user.id}"
            ),
            InlineKeyboardButton(
                text=tr(lang, "BTN_ADD_TIME"), callback_data=f"uact:add_time:{user.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text=toggle_btn_text, callback_data=f"uact:{toggle_action}:{user.id}"
            ),
            InlineKeyboardButton(
                text=tr(lang, "BTN_USER_DELETE"), callback_data=f"uact:delete:{user.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_USER_RESEND"), callback_data=f"uact:resend:{user.id}"
            )
        ],
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data=f"nav:users:{back_page}"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def billing_menu_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_BILLING_TUNNEL"), callback_data="bill_sec:tunnel"
                ),
                InlineKeyboardButton(
                    text=tr(lang, "BTN_BILLING_NORMAL"), callback_data="bill_sec:normal"
                ),
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")],
        ]
    )


def billing_section_keyboard(section: str, lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_GET_EXCEL"), callback_data=f"bill_excel:{section}"
                )
            ],
            [
                InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="nav:billing"),
                InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
            ],
        ]
    )


def admin_panel_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=tr(lang, "BTN_INBOUND_MAP"), callback_data="adm:inbounds")],
            [InlineKeyboardButton(text=tr(lang, "BTN_ADMINS_MGMT"), callback_data="adm:admins:1")],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_RESET_BILLING"), callback_data="adm:reset_billing"
                )
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_SERVER_STATUS"), callback_data="adm:status")],
            [InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")],
        ]
    )


def inbound_map_keyboard(
    inbounds: list,
    mapping: dict[int, str],
    lang: str = "fa",
) -> InlineKeyboardMarkup:

    buttons = []
    for ib in inbounds:
        sec = mapping.get(ib.id)
        if sec == "tunnel":
            icon = "🚇"
        elif sec == "normal":
            icon = "🌐"
        else:
            icon = "⬜"

        ib_title = ib.remark or tr(lang, "DEFAULT_INBOUND_LABEL")
        label = f"{icon} #{ib.id} | {ib_title} ({ib.protocol}:{ib.port})"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"adm:map_toggle:{ib.id}")])

    buttons.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="nav:admin"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def admins_list_keyboard(
    admins: list,
    super_admin_id: int,
    page: int = 1,
    total_pages: int = 1,
    lang: str = "fa",
) -> InlineKeyboardMarkup:

    buttons = []
    for a in admins:
        name = a.display_name or str(a.telegram_id)
        is_super = a.telegram_id == super_admin_id
        role_label = "👑" if is_super else "👤"
        status_icon = "🟢" if a.is_active else "⚫"

        if is_super:
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"{role_label} {name} {status_icon}",
                        callback_data="noop",
                    )
                ]
            )
        else:
            toggle_text = (
                tr(lang, "BTN_TOGGLE_DEACTIVATE")
                if a.is_active
                else tr(lang, "BTN_TOGGLE_ACTIVATE")
            )
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"{role_label} {name}",
                        callback_data="noop",
                    ),
                    InlineKeyboardButton(
                        text=toggle_text,
                        callback_data=f"adm:adm_toggle:{a.telegram_id}:{page}",
                    ),
                    InlineKeyboardButton(
                        text=tr(lang, "BTN_DELETE"),
                        callback_data=f"adm:adm_del:{a.telegram_id}:{page}",
                    ),
                ]
            )

    if total_pages > 1:
        nav_row = []
        if page > 1:
            nav_row.append(
                InlineKeyboardButton(
                    text=tr(lang, "BTN_PREV"), callback_data=f"adm:admins:{page - 1}"
                )
            )
        p_str = to_persian_digits(page) if lang == "fa" else str(page)
        t_str = to_persian_digits(total_pages) if lang == "fa" else str(total_pages)
        nav_row.append(
            InlineKeyboardButton(
                text=f"{p_str} / {t_str}",
                callback_data="noop",
            )
        )
        if page < total_pages:
            nav_row.append(
                InlineKeyboardButton(
                    text=tr(lang, "BTN_NEXT"), callback_data=f"adm:admins:{page + 1}"
                )
            )
        buttons.append(nav_row)

    buttons.append(
        [InlineKeyboardButton(text=tr(lang, "BTN_ADD_ADMIN"), callback_data="adm:add_admin")]
    )
    buttons.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="nav:admin"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def reset_billing_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_RESET_BILLING_TUNNEL"), callback_data="adm:close_sec:tunnel"
                )
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_RESET_BILLING_NORMAL"), callback_data="adm:close_sec:normal"
                )
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_RESET_BILLING_BOTH"), callback_data="adm:close_sec:both"
                )
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ARCHIVED_BILLINGS"), callback_data="adm:archived:1"
                )
            ],
            [
                InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="nav:admin"),
                InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
            ],
        ]
    )


def confirm_close_period_keyboard(section: str, lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_CONFIRM_CLOSE_PERIOD"),
                    callback_data=f"adm:close_confirm:{section}",
                )
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="adm:reset_billing")],
        ]
    )


def archived_periods_keyboard(periods: list, lang: str = "fa") -> InlineKeyboardMarkup:

    buttons = []
    for p in periods:
        sec_str = section_label(p.section, lang)
        date_str = format_date_localized(p.closed_at, lang=lang, include_time=False)
        label = f"📁 {sec_str} - {date_str}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"adm:dl_arch:{p.id}")])

    buttons.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="adm:reset_billing"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def server_status_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=tr(lang, "BTN_REFRESH"), callback_data="adm:status")],
            [
                InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="nav:admin"),
                InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
            ],
        ]
    )


def customer_menu_keyboard(
    is_super_admin: bool = False,
    lang: str = "fa",
    webapp_url: str | None = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if webapp_url and webapp_url.startswith("https://"):
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_OPEN_WEBAPP"),
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        )
    rows.extend(
        [
            [
                InlineKeyboardButton(text=tr(lang, "BTN_CUST_BUY"), callback_data="cust:buy"),
                InlineKeyboardButton(text=tr(lang, "BTN_CUST_TEST"), callback_data="cust:test"),
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_CUST_MY_PACKAGES"), callback_data="cust:mypackages"
                ),
                InlineKeyboardButton(text=tr(lang, "BTN_CUST_WALLET"), callback_data="cust:wallet"),
                InlineKeyboardButton(text=tr(lang, "BTN_CUST_APPS"), callback_data="cust:apps"),
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_CUST_REFERRAL"), callback_data="cust:referral"
                ),
                InlineKeyboardButton(
                    text=tr(lang, "BTN_CUST_SUPPORT"), callback_data="cust:support"
                ),
                InlineKeyboardButton(text=tr(lang, "BTN_LANGUAGE"), callback_data="cust:lang"),
            ],
        ]
    )
    if is_super_admin:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADMIN_PANEL"), callback_data="nav:admin_panel"
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def wallet_menu_keyboard(
    lang: str = "fa", currency: str = "IRT", gifts_enabled: bool = True
) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=tr(lang, "BTN_WALLET_TOPUP"), callback_data="wallet:topup")],
    ]
    if gifts_enabled:
        rows.append(
            [InlineKeyboardButton(text=tr(lang, "BTN_GIFT_HUB"), callback_data="gift:menu")]
        )
    rows.append([InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def wallet_amounts_keyboard(
    lang: str = "fa",
    currency: str = "IRT",
    eur_rate: int = 70000,
    usd_rate: int = 65000,
) -> InlineKeyboardMarkup:
    curr = (currency or "IRT").upper()
    if curr == "EUR":
        presets = [(f"€{v}", int(round(v * max(1, eur_rate)))) for v in (2, 5, 10, 20)]
    elif curr == "USD":
        presets = [(f"${v}", int(round(v * max(1, usd_rate)))) for v in (2, 5, 10, 20)]
    else:
        t_unit = "تومان" if lang == "fa" else "Toman"
        nums = (
            ("۱۰۰,۰۰۰", "۲۰۰,۰۰۰", "۵۰۰,۰۰۰", "۱,۰۰۰,۰۰۰")
            if lang == "fa"
            else ("100,000", "200,000", "500,000", "1,000,000")
        )
        presets = [
            (f"{nums[0]} {t_unit}", 100000),
            (f"{nums[1]} {t_unit}", 200000),
            (f"{nums[2]} {t_unit}", 500000),
            (f"{nums[3]} {t_unit}", 1000000),
        ]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{dir_mark(lang)}{presets[0][0]}",
                    callback_data=f"topup_amt:{presets[0][1]}",
                ),
                InlineKeyboardButton(
                    text=f"{dir_mark(lang)}{presets[1][0]}",
                    callback_data=f"topup_amt:{presets[1][1]}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text=f"{dir_mark(lang)}{presets[2][0]}",
                    callback_data=f"topup_amt:{presets[2][1]}",
                ),
                InlineKeyboardButton(
                    text=f"{dir_mark(lang)}{presets[3][0]}",
                    callback_data=f"topup_amt:{presets[3][1]}",
                ),
            ],
            [InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="nav:cancel")],
        ]
    )


def buy_categories_keyboard(
    categories: list,
    has_unassigned: bool = False,
    lang: str = "fa",
) -> InlineKeyboardMarkup:
    buttons = []
    for cat in categories:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{dir_mark(lang)}📦 {bidi_isolate(cat.name)}",
                    callback_data=f"buy_cat:{cat.id}",
                )
            ]
        )
    if has_unassigned:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "CATEGORY_UNASSIGNED"),
                    callback_data="buy_cat:0",
                )
            ]
        )
    buttons.append([InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def buy_config_types_keyboard(
    config_types: list,
    lang: str = "fa",
    show_region: bool = False,
    back_cb: str | None = None,
) -> InlineKeyboardMarkup:
    from bot.panel.regions import format_region_label

    buttons = []
    for ct in config_types:
        reg_suffix = ""
        if show_region and getattr(ct, "panel", None) is not None:
            reg_lbl = format_region_label(
                ct.panel.region_code, ct.panel.region_flag, ct.panel.region_name, lang=lang
            )
            if reg_lbl:
                reg_suffix = f" ({bidi_isolate(reg_lbl)})"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{dir_mark(lang)}🔹 {bidi_isolate(ct.name)}{reg_suffix}",
                    callback_data=f"buy_ct:{ct.id}",
                )
            ]
        )
    if back_cb:
        buttons.append(
            [
                InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data=back_cb),
                InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
            ]
        )
    else:
        buttons.append([InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def buy_packages_keyboard(
    config_type,
    packages: list,
    lang: str = "fa",
    currency: str = "IRT",
    eur_rate: int = 70000,
    usd_rate: int = 65000,
    back_cb: str = "cust:buy",
) -> InlineKeyboardMarkup:
    buttons = []
    for pkg in packages:
        is_fu_unlim = bool(getattr(pkg, "is_fair_use_unlimited", False))
        vol_txt = format_vol_short(0 if is_fu_unlim else pkg.volume_gb, lang=lang)
        if pkg.limit_ip > 0:
            lim_txt = (
                f"{to_persian_digits(pkg.limit_ip)} کاربره"
                if lang == "fa"
                else f"{pkg.limit_ip} IP"
            )
        else:
            lim_txt = ""
        price_txt = format_currency_amount(
            pkg.price_toman,
            currency=currency,
            eur_rate=eur_rate,
            usd_rate=usd_rate,
            lang=lang,
            short=True,
        )
        if pkg.duration_days <= 0:
            days_txt = tr(lang, "NO_TIME_LIMIT")
        elif lang == "fa":
            days_txt = f"{to_persian_digits(pkg.duration_days)} روز"
        else:
            days_txt = tr(lang, "DAYS_UNIT", days=pkg.duration_days)

        if lang == "fa":
            meta = rtl_isolate(rtl_join([vol_txt, lim_txt, days_txt], lang="fa", sep=" • "))
            label = f"\u200f📦 {bidi_isolate(pkg.name)} ({meta}) — {price_txt}"
        else:
            meta_parts = [p for p in (vol_txt, lim_txt, days_txt) if p]
            meta = ltr_isolate(" • ".join(meta_parts))
            label = f"\u200e📦 {bidi_isolate(pkg.name)} ({meta}) — {price_txt}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"buy_pkg:{pkg.id}")])

    if config_type.allow_custom_gb and config_type.price_per_gb > 0:
        gb_price = format_currency_amount(
            config_type.price_per_gb,
            currency=currency,
            eur_rate=eur_rate,
            usd_rate=usd_rate,
            lang=lang,
            short=True,
        )
        if lang == "fa":
            custom_lbl = f"\u200f✏️ خرید حجم دلخواه (گیگی {gb_price})"
        elif lang == "de":
            custom_lbl = f"\u200e✏️ Wunsch-Traffic ({gb_price}/GB)"
        else:
            custom_lbl = f"\u200e✏️ Custom Traffic ({gb_price}/GB)"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=custom_lbl,
                    callback_data=f"buy_custom:{config_type.id}",
                )
            ]
        )

    buttons.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data=back_cb),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def checkout_confirm_keyboard(
    has_code: bool = False,
    can_afford: bool = True,
    lang: str = "fa",
    shortfall_display: str | None = None,
    has_discount_applied: bool = False,
    eligible_count: int = 0,
) -> InlineKeyboardMarkup:
    buttons = []
    if can_afford:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_CHECKOUT_CONFIRM"), callback_data="checkout:confirm"
                )
            ]
        )
    else:
        if shortfall_display:
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"{dir_mark(lang)}{tr(lang, 'BTN_DIRECT_PAY', amount=shortfall_display)}",
                        callback_data="checkout:direct_pay",
                    )
                ]
            )
        buttons.append(
            [InlineKeyboardButton(text=tr(lang, "BTN_WALLET_TOPUP"), callback_data="wallet:topup")]
        )
    disc_btn_txt = (
        tr(lang, "BTN_CHECKOUT_CHANGE_DISCOUNT", n=eligible_count)
        if eligible_count > 0
        else tr(lang, "BTN_CHECKOUT_DISCOUNT")
    )
    buttons.append([InlineKeyboardButton(text=disc_btn_txt, callback_data="checkout:discount")])
    if has_discount_applied or has_code:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_CHECKOUT_DISABLE_DISCOUNT"),
                    callback_data="checkout:disc_off",
                )
            ]
        )
    buttons.append([InlineKeyboardButton(text=tr(lang, "BTN_CANCEL"), callback_data="nav:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def my_packages_keyboard(subs: list, lang: str = "fa") -> InlineKeyboardMarkup:
    buttons = []
    for s in subs:
        if s.status == UserStatus.ACTIVE.value:
            icon = "🟢"
        elif s.status == UserStatus.DISABLED.value:
            icon = "⚫"
        else:
            icon = "🔴"
        ct_obj = getattr(s, "config_type", None)
        ct_name = ct_obj.name if ct_obj is not None else section_label(s.section, lang)
        is_test = bool(getattr(s, "is_test", False))
        if is_test:
            tag = "[Trial]" if lang == "en" else ("[Test]" if lang == "de" else "[تست]")
            label = f"{dir_mark(lang)}{icon} {ltr_isolate(s.name)} {tag} ({bidi_isolate(ct_name)})"
        else:
            vol_txt = (
                "∞"
                if s.total_bytes == 0
                else format_vol_short(round(s.total_bytes / (1024**3), 1), lang=lang)
            )
            vol_iso = rtl_isolate(vol_txt) if lang == "fa" else ltr_isolate(vol_txt)
            label = f"{dir_mark(lang)}{icon} {ltr_isolate(s.name)} [{bidi_isolate(ct_name)}] ({vol_iso})"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"mypkg:view:{s.id}",
                )
            ]
        )
    buttons.append([InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def my_package_details_keyboard(
    bot_user_id: int,
    lang: str = "fa",
    can_renew: bool = False,
    can_extra_traffic: bool = False,
    auto_renew_feature_enabled: bool = False,
    auto_renew_on: bool = False,
    can_reset_link: bool = False,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_MYPKG_SUB"), callback_data=f"mypkg:sub:{bot_user_id}"
            ),
            InlineKeyboardButton(
                text=tr(lang, "BTN_MYPKG_CFG"), callback_data=f"mypkg:cfg:{bot_user_id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_MYPKG_QR"), callback_data=f"mypkg:qr:{bot_user_id}"
            )
        ],
        [
            InlineKeyboardButton(
                text=tr(lang, "BTN_ONE_CLICK_APPS"), callback_data=f"mypkg:open_apps:{bot_user_id}"
            )
        ],
    ]
    if can_reset_link:
        rows[1].append(
            InlineKeyboardButton(
                text=tr(lang, "BTN_RESET_LINK"), callback_data=f"mypkg:reset_link:{bot_user_id}"
            )
        )
    if can_extra_traffic:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_BUY_EXTRA_TRAFFIC"),
                    callback_data=f"mypkg:xtraf:{bot_user_id}",
                )
            ]
        )
    if can_renew:
        rows.append(
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_MYPKG_RENEW"), callback_data=f"mypkg:renew:{bot_user_id}"
                )
            ]
        )
    if auto_renew_feature_enabled:
        if auto_renew_on:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=tr(lang, "BTN_AUTO_RENEW_ON"),
                        callback_data=f"mypkg:ar_off:{bot_user_id}",
                    )
                ]
            )
        else:
            rows.append(
                [
                    InlineKeyboardButton(
                        text=tr(lang, "BTN_AUTO_RENEW_OFF"),
                        callback_data=f"mypkg:ar_on:{bot_user_id}",
                    )
                ]
            )
    rows.append(
        [
            InlineKeyboardButton(text=tr(lang, "BTN_BACK"), callback_data="cust:mypackages"),
            InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def test_config_types_keyboard(config_types: list, lang: str = "fa") -> InlineKeyboardMarkup:
    buttons = []
    for ct in config_types:
        vol_txt = format_vol_short(ct.test_volume_gb, lang=lang)
        if lang == "fa":
            hours_txt = f"{to_persian_digits(ct.test_duration_hours)} ساعت"
            meta = rtl_isolate(rtl_join([vol_txt, hours_txt], lang="fa", sep=" • "))
            label = f"\u200f🧪 تست {bidi_isolate(ct.name)} ({meta})"
        else:
            hours_txt = tr(lang, "HOURS_UNIT", hours=ct.test_duration_hours)
            meta = ltr_isolate(f"{vol_txt} • {hours_txt}")
            prefix = "🧪 Trial" if lang == "en" else "🧪 Test"
            label = f"\u200e{prefix} {bidi_isolate(ct.name)} ({meta})"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"claim_test:{ct.id}")])
    buttons.append([InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def force_join_keyboard(missing_chats: list[dict], lang: str = "fa") -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    for ch in missing_chats:
        title = ch.get("title") or ch.get("username") or str(ch.get("chat_id", ""))
        url = ch.get("invite_link")
        if not url and ch.get("username"):
            url = f"https://t.me/{str(ch['username']).lstrip('@')}"
        if url:
            buttons.append([InlineKeyboardButton(text=f"📢 {title}", url=url)])
    buttons.append(
        [InlineKeyboardButton(text=tr(lang, "BTN_FORCE_JOIN_CHECK"), callback_data="fjoin:check")]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def store_admin_dashboard_keyboard(
    is_super_admin: bool = True, lang: str = "fa"
) -> InlineKeyboardMarkup:
    last_row = [
        InlineKeyboardButton(text=tr(lang, "BTN_SERVER_STATUS"), callback_data="adm:status")
    ]
    if is_super_admin:
        last_row.append(
            InlineKeyboardButton(text=tr(lang, "BTN_ADMINS_MGMT"), callback_data="adm:admins:1")
        )
    last_row.append(InlineKeyboardButton(text=tr(lang, "BTN_HOME"), callback_data="nav:menu"))

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🖥 پنل‌های سنایی", callback_data="adm:panels"),
                InlineKeyboardButton(text="📦 پکیج‌ها (دسته‌بندی)", callback_data="adm:categories"),
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADM_CONFIG_TYPES"), callback_data="adm:config_types"
                ),
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADM_USERS"), callback_data="adm:users_filter"
                ),
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADM_CREATE_USER"), callback_data="nav:create_user"
                ),
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADM_BROADCAST"), callback_data="adm:broadcast"
                ),
            ],
            [
                InlineKeyboardButton(text=tr(lang, "BTN_ADM_FINANCE"), callback_data="adm:finance"),
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADM_SALES_EXCEL"), callback_data="adm:monthly_sales_excel"
                ),
            ],
            [
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADM_DISCOUNTS"), callback_data="adm:discounts"
                ),
                InlineKeyboardButton(
                    text=tr(lang, "BTN_ADM_SETTINGS"), callback_data="adm:store_settings"
                ),
            ],
            [
                InlineKeyboardButton(text=tr(lang, "BTN_ADM_BILLING"), callback_data="nav:billing"),
                InlineKeyboardButton(
                    text=tr(lang, "BTN_RESET_BILLING"), callback_data="adm:reset_billing"
                ),
            ],
            last_row,
        ]
    )
