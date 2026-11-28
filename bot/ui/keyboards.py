import math

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.db.models import BotUser, UserStatus
from bot.ui import texts_fa
from bot.ui.formatters import format_jalali_date, to_persian_digits


def main_menu_keyboard(is_super_admin: bool) -> InlineKeyboardMarkup:

    buttons = [
        [InlineKeyboardButton(text=texts_fa.BTN_CREATE_USER, callback_data="nav:create_user")],
        [
            InlineKeyboardButton(text=texts_fa.BTN_USERS_LIST, callback_data="nav:users:1"),
            InlineKeyboardButton(text=texts_fa.BTN_BILLING, callback_data="nav:billing"),
        ],
    ]
    if is_super_admin:
        buttons.append(
            [InlineKeyboardButton(text=texts_fa.BTN_ADMIN_PANEL, callback_data="nav:admin_panel")]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def back_home_keyboard(back_callback: str = "nav:menu") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=back_callback),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ]
        ]
    )


def cancel_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="nav:cancel")]
        ]
    )


def choose_section_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_SECTION_TUNNEL, callback_data="create_sec:tunnel"
                ),
                InlineKeyboardButton(
                    text=texts_fa.BTN_SECTION_NORMAL, callback_data="create_sec:normal"
                ),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="nav:cancel")],
        ]
    )


def quick_volume_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="۵ GB", callback_data="vol:5"),
                InlineKeyboardButton(text="۱۰ GB", callback_data="vol:10"),
                InlineKeyboardButton(text="۲۰ GB", callback_data="vol:20"),
            ],
            [
                InlineKeyboardButton(text="۵۰ GB", callback_data="vol:50"),
                InlineKeyboardButton(text="۱۰۰ GB", callback_data="vol:100"),
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_CUSTOM_VALUE, callback_data="vol:custom"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="nav:cancel")],
        ]
    )


def quick_duration_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="۳۰ روز", callback_data="dur:30"),
                InlineKeyboardButton(text="۶۰ روز", callback_data="dur:60"),
                InlineKeyboardButton(text="۹۰ روز", callback_data="dur:90"),
            ],
            [
                InlineKeyboardButton(text="۱۸۰ روز", callback_data="dur:180"),
                InlineKeyboardButton(text="۳۶۵ روز", callback_data="dur:365"),
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_CUSTOM_VALUE, callback_data="dur:custom"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="nav:cancel")],
        ]
    )


def confirm_keyboard(confirm_data: str, cancel_data: str = "nav:cancel") -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=texts_fa.BTN_CONFIRM, callback_data=confirm_data),
                InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data=cancel_data),
            ]
        ]
    )


def users_list_keyboard(
    users: list[BotUser],
    page: int,
    total_count: int,
    page_size: int = 8,
    is_search: bool = False,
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
        nav_row.append(InlineKeyboardButton(text="◀️ قبلی", callback_data=f"nav:users:{page - 1}"))

    nav_row.append(
        InlineKeyboardButton(
            text=f"صفحه {to_persian_digits(page)} از {to_persian_digits(total_pages)}",
            callback_data="noop",
        )
    )

    if page < total_pages:
        nav_row.append(InlineKeyboardButton(text="بعدی ▶️", callback_data=f"nav:users:{page + 1}"))

    buttons.append(nav_row)

    if is_search:
        buttons.append(
            [InlineKeyboardButton(text="🔄 پاک کردن جستجو", callback_data="nav:users:1")]
        )
    else:
        buttons.append(
            [InlineKeyboardButton(text=texts_fa.BTN_SEARCH_USER, callback_data="user_search:start")]
        )

    buttons.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:menu"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def user_card_keyboard(user: BotUser, back_page: int = 1) -> InlineKeyboardMarkup:

    toggle_btn_text = (
        texts_fa.BTN_USER_ENABLE
        if user.status == UserStatus.DISABLED.value
        else texts_fa.BTN_USER_DISABLE
    )
    toggle_action = "enable" if user.status == UserStatus.DISABLED.value else "disable"

    buttons = [
        [
            InlineKeyboardButton(
                text=texts_fa.BTN_USER_RESET_VOL, callback_data=f"uact:reset_vol:{user.id}"
            ),
            InlineKeyboardButton(
                text=texts_fa.BTN_USER_RESET_TIME, callback_data=f"uact:reset_time:{user.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text=texts_fa.BTN_USER_CHANGE_VOL, callback_data=f"uact:change_vol:{user.id}"
            ),
            InlineKeyboardButton(
                text=texts_fa.BTN_USER_CHANGE_TIME, callback_data=f"uact:change_time:{user.id}"
            ),
        ],
        [
            InlineKeyboardButton(text="➕ افزودن حجم", callback_data=f"uact:add_vol:{user.id}"),
            InlineKeyboardButton(text="➕ افزودن تایم", callback_data=f"uact:add_time:{user.id}"),
        ],
        [
            InlineKeyboardButton(
                text=toggle_btn_text, callback_data=f"uact:{toggle_action}:{user.id}"
            ),
            InlineKeyboardButton(
                text=texts_fa.BTN_USER_DELETE, callback_data=f"uact:delete:{user.id}"
            ),
        ],
        [
            InlineKeyboardButton(
                text=texts_fa.BTN_USER_RESEND, callback_data=f"uact:resend:{user.id}"
            )
        ],
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data=f"nav:users:{back_page}"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def billing_menu_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_BILLING_TUNNEL, callback_data="bill_sec:tunnel"
                ),
                InlineKeyboardButton(
                    text=texts_fa.BTN_BILLING_NORMAL, callback_data="bill_sec:normal"
                ),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu")],
        ]
    )


def billing_section_keyboard(section: str) -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_GET_EXCEL, callback_data=f"bill_excel:{section}"
                )
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:billing"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )


def admin_panel_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts_fa.BTN_INBOUND_MAP, callback_data="adm:inbounds")],
            [InlineKeyboardButton(text=texts_fa.BTN_ADMINS_MGMT, callback_data="adm:admins:1")],
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_RESET_BILLING, callback_data="adm:reset_billing"
                )
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_SERVER_STATUS, callback_data="adm:status")],
            [InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu")],
        ]
    )


def inbound_map_keyboard(
    inbounds: list,
    mapping: dict[int, str],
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

        label = f"{icon} #{ib.id} | {ib.remark or 'اینباند'} ({ib.protocol}:{ib.port})"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"adm:map_toggle:{ib.id}")])

    buttons.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def admins_list_keyboard(
    admins: list,
    super_admin_id: int,
    page: int = 1,
    total_pages: int = 1,
) -> InlineKeyboardMarkup:

    buttons = []
    for a in admins:
        name = a.display_name or str(a.telegram_id)
        is_super = a.telegram_id == super_admin_id
        role_label = "👑 مدیر اصلی" if is_super else "👤 ادمین"
        status_icon = "🟢" if a.is_active else "⚫"

        if is_super:
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"{role_label}: {name} {status_icon}",
                        callback_data="noop",
                    )
                ]
            )
        else:
            toggle_text = "⚫ غیرفعال" if a.is_active else "🟢 فعال"
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"{role_label}: {name}",
                        callback_data="noop",
                    ),
                    InlineKeyboardButton(
                        text=toggle_text,
                        callback_data=f"adm:adm_toggle:{a.telegram_id}:{page}",
                    ),
                    InlineKeyboardButton(
                        text="🗑 حذف",
                        callback_data=f"adm:adm_del:{a.telegram_id}:{page}",
                    ),
                ]
            )

    if total_pages > 1:
        nav_row = []
        if page > 1:
            nav_row.append(
                InlineKeyboardButton(text="◀️ قبلی", callback_data=f"adm:admins:{page - 1}")
            )
        nav_row.append(
            InlineKeyboardButton(
                text=f"{to_persian_digits(page)} / {to_persian_digits(total_pages)}",
                callback_data="noop",
            )
        )
        if page < total_pages:
            nav_row.append(
                InlineKeyboardButton(text="بعدی ▶️", callback_data=f"adm:admins:{page + 1}")
            )
        buttons.append(nav_row)

    buttons.append(
        [InlineKeyboardButton(text=texts_fa.BTN_ADD_ADMIN, callback_data="adm:add_admin")]
    )
    buttons.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def reset_billing_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_RESET_BILLING_TUNNEL, callback_data="adm:close_sec:tunnel"
                )
            ],
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_RESET_BILLING_NORMAL, callback_data="adm:close_sec:normal"
                )
            ],
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_RESET_BILLING_BOTH, callback_data="adm:close_sec:both"
                )
            ],
            [
                InlineKeyboardButton(
                    text=texts_fa.BTN_ARCHIVED_BILLINGS, callback_data="adm:archived:1"
                )
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )


def confirm_close_period_keyboard(section: str) -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ بله، ببند و آرشیو کن", callback_data=f"adm:close_confirm:{section}"
                )
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="adm:reset_billing")],
        ]
    )


def archived_periods_keyboard(periods: list) -> InlineKeyboardMarkup:

    buttons = []
    for p in periods:
        sec_fa = "تانل" if p.section == "tunnel" else "عادی"
        date_str = format_jalali_date(p.closed_at, include_time=False)
        label = f"📁 {sec_fa} - {date_str}"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"adm:dl_arch:{p.id}")])

    buttons.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="adm:reset_billing"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def server_status_keyboard() -> InlineKeyboardMarkup:

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 به‌روزرسانی", callback_data="adm:status")],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="nav:admin"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )


def customer_menu_keyboard(is_super_admin: bool = False) -> InlineKeyboardMarkup:

    rows = [
        [
            InlineKeyboardButton(text=texts_fa.BTN_CUST_BUY, callback_data="cust:buy"),
            InlineKeyboardButton(text=texts_fa.BTN_CUST_TEST, callback_data="cust:test"),
        ],
        [
            InlineKeyboardButton(
                text=texts_fa.BTN_CUST_MY_PACKAGES, callback_data="cust:mypackages"
            ),
            InlineKeyboardButton(text=texts_fa.BTN_CUST_WALLET, callback_data="cust:wallet"),
        ],
        [
            InlineKeyboardButton(text=texts_fa.BTN_CUST_REFERRAL, callback_data="cust:referral"),
            InlineKeyboardButton(text=texts_fa.BTN_CUST_SUPPORT, callback_data="cust:support"),
        ],
    ]
    if is_super_admin:
        rows.append(
            [InlineKeyboardButton(text=texts_fa.BTN_ADMIN_PANEL, callback_data="nav:admin_panel")]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def wallet_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=texts_fa.BTN_WALLET_TOPUP, callback_data="wallet:topup")],
            [InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu")],
        ]
    )


def wallet_amounts_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="۱۰۰,۰۰۰ تومان", callback_data="topup_amt:100000"),
                InlineKeyboardButton(text="۲۰۰,۰۰۰ تومان", callback_data="topup_amt:200000"),
            ],
            [
                InlineKeyboardButton(text="۵۰۰,۰۰۰ تومان", callback_data="topup_amt:500000"),
                InlineKeyboardButton(text="۱,۰۰۰,۰۰۰ تومان", callback_data="topup_amt:1000000"),
            ],
            [InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="nav:cancel")],
        ]
    )


def buy_config_types_keyboard(config_types: list) -> InlineKeyboardMarkup:
    buttons = []
    for ct in config_types:
        buttons.append(
            [InlineKeyboardButton(text=f"🔹 {ct.name}", callback_data=f"buy_ct:{ct.id}")]
        )
    buttons.append([InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def buy_packages_keyboard(config_type, packages: list) -> InlineKeyboardMarkup:
    buttons = []
    for pkg in packages:
        vol_txt = "نامحدود" if pkg.volume_gb <= 0 else f"{pkg.volume_gb:g} GB"
        lim_txt = f" | {pkg.limit_ip} کاربره" if pkg.limit_ip > 0 else ""
        label = (
            f"📦 {pkg.name} ({vol_txt}{lim_txt} | {pkg.duration_days} روز) — {pkg.price_toman:,} ت"
        )
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"buy_pkg:{pkg.id}")])

    if config_type.allow_custom_gb and config_type.price_per_gb > 0:
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"✏️ خرید حجم دلخواه (گیگی {config_type.price_per_gb:,} ت)",
                    callback_data=f"buy_custom:{config_type.id}",
                )
            ]
        )

    buttons.append(
        [
            InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="cust:buy"),
            InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def checkout_confirm_keyboard(
    has_code: bool = False, can_afford: bool = True
) -> InlineKeyboardMarkup:
    buttons = []
    if can_afford:
        buttons.append(
            [
                InlineKeyboardButton(
                    text="✅ تأیید پرداخت و دریافت", callback_data="checkout:confirm"
                )
            ]
        )
    else:
        buttons.append(
            [InlineKeyboardButton(text=texts_fa.BTN_WALLET_TOPUP, callback_data="wallet:topup")]
        )
    if not has_code:
        buttons.append(
            [InlineKeyboardButton(text="🎟 وارد کردن کد تخفیف", callback_data="checkout:discount")]
        )
    buttons.append([InlineKeyboardButton(text=texts_fa.BTN_CANCEL, callback_data="nav:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def my_packages_keyboard(subs: list) -> InlineKeyboardMarkup:
    buttons = []
    for s in subs:
        if s.status == UserStatus.ACTIVE.value:
            icon = "🟢"
        elif s.status == UserStatus.DISABLED.value:
            icon = "⚫"
        else:
            icon = "🔴"
        tag = " [تست]" if getattr(s, "is_test", False) else ""
        vol_txt = "∞" if s.total_bytes == 0 else f"{s.total_bytes / (1024**3):.0f}G"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{icon} {s.name}{tag} ({vol_txt})",
                    callback_data=f"mypkg:view:{s.id}",
                )
            ]
        )
    buttons.append([InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def my_package_details_keyboard(bot_user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔗 دریافت لینک ساب", callback_data=f"mypkg:sub:{bot_user_id}"
                ),
                InlineKeyboardButton(
                    text="📄 دریافت کانفیگ‌ها", callback_data=f"mypkg:cfg:{bot_user_id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="📷 دریافت QR Code", callback_data=f"mypkg:qr:{bot_user_id}"
                )
            ],
            [
                InlineKeyboardButton(text=texts_fa.BTN_BACK, callback_data="cust:mypackages"),
                InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"),
            ],
        ]
    )


def test_config_types_keyboard(config_types: list) -> InlineKeyboardMarkup:
    buttons = []
    for ct in config_types:
        label = f"🧪 تست {ct.name} ({ct.test_volume_gb:g} GB | {ct.test_duration_hours} ساعت)"
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"claim_test:{ct.id}")])
    buttons.append([InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def store_admin_dashboard_keyboard(is_super_admin: bool = True) -> InlineKeyboardMarkup:
    last_row = [InlineKeyboardButton(text=texts_fa.BTN_SERVER_STATUS, callback_data="adm:status")]
    if is_super_admin:
        last_row.append(
            InlineKeyboardButton(text=texts_fa.BTN_ADMINS_MGMT, callback_data="adm:admins:1")
        )
    last_row.append(InlineKeyboardButton(text=texts_fa.BTN_HOME, callback_data="nav:menu"))

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🧩 انواع کانفیگ و بسته‌ها", callback_data="adm:config_types"
                ),
                InlineKeyboardButton(text="👥 مدیریت کاربران", callback_data="adm:users_filter"),
            ],
            [
                InlineKeyboardButton(text="➕ ساخت کاربر دستی", callback_data="nav:create_user"),
                InlineKeyboardButton(text="📢 پیام همگانی", callback_data="adm:broadcast"),
            ],
            [
                InlineKeyboardButton(
                    text="🖥 سرورهای ایران و گزارش مالی", callback_data="adm:finance"
                ),
                InlineKeyboardButton(
                    text="📊 اکسل فروش ماهانه", callback_data="adm:monthly_sales_excel"
                ),
            ],
            [
                InlineKeyboardButton(text="🎟 تخفیف‌ها و دعوت", callback_data="adm:discounts"),
                InlineKeyboardButton(
                    text="⚙️ تنظیمات ربات و تست", callback_data="adm:store_settings"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🧾 صورتحساب دوره‌ای و آرشیو", callback_data="nav:billing"
                ),
                InlineKeyboardButton(
                    text=texts_fa.BTN_RESET_BILLING, callback_data="adm:reset_billing"
                ),
            ],
            last_row,
        ]
    )
