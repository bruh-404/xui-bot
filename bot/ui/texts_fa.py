ACCESS_DENIED = "⛔ متأسفانه شما اجازهٔ دسترسی به این ربات را ندارید."
ADMIN_DEACTIVATED = "⚠️ حساب کاربری مدیریتی شما غیرفعال شده است."


WELCOME_MSG = "سلام! به ربات مدیریت پنل ۳x-ui خوش آمدید.\nلطفاً یکی از بخش‌های زیر را انتخاب کنید:"
MAIN_MENU_TITLE = "🏠 منوی اصلی ربات:"
CMD_START_DESC = "اجرا و نمایش منوی اصلی"
CMD_MENU_DESC = "نمایش منوی اصلی"

BTN_CREATE_USER = "➕ ساخت کاربر"
BTN_USERS_LIST = "👥 کاربرها"
BTN_BILLING = "🧾 صورتحساب"
BTN_ADMIN_PANEL = "⚙️ پنل مدیریت"

BTN_BACK = "🔙 بازگشت"
BTN_HOME = "🏠 منو"
BTN_CANCEL = "❌ لغو"
BTN_CONFIRM = "✅ تأیید"


STEP_INDICATOR = "📌 مرحلهٔ {current} از {total}"
CREATE_CHOOSE_SECTION = (
    "مرحلهٔ ۱ از ۴: نوع اتصال کاربر را انتخاب کنید:\n"
    "🚇 تانل: مخصوص سرورهای پشت سرور ایران\n"
    "🌐 عادی: مخصوص سرورهای اتصال مستقیم"
)
BTN_SECTION_TUNNEL = "🚇 تانل"
BTN_SECTION_NORMAL = "🌐 عادی"
SECTION_NOT_CONFIGURED_SUPER = "⚠️ هیچ اینباندی برای بخش «{section}» تنظیم نشده است. لطفاً ابتدا از بخش مدیریت، اینباندهای پنل را به این بخش نگاشت دهید."
SECTION_NOT_CONFIGURED_ADMIN = (
    "⚠️ در حال حاضر اینباندی برای بخش «{section}» تنظیم نشده است. لطفاً با مدیر اصلی تماس بگیرید."
)

CREATE_ENTER_NAME = (
    "مرحلهٔ ۲ از ۴: لطفاً نام کاربر را وارد کنید.\n"
    "💡 فقط حروف انگلیسی، عدد و _ مجاز است (۳ تا ۳۲ کاراکتر).\n"
    "مثال: <code>ali_reza</code> یا <code>user2026</code>"
)
INVALID_USERNAME_FORMAT = (
    "⚠️ نام وارد شده معتبر نیست!\n"
    "نام کاربر باید بین ۳ تا ۳۲ کاراکتر بوده و تنها شامل حروف انگلیسی، اعداد و خط زیر (_) باشد.\n"
    "مثال معتبر: <code>sara_vpn</code>"
)
USERNAME_ALREADY_EXISTS = "⚠️ کاربری با این نام قبلاً ساخته شده است. لطفاً نام دیگری انتخاب کنید."

CREATE_CHOOSE_VOLUME = (
    "مرحلهٔ ۳ از ۴: حجم بسته را به گیگابایت (GB) مشخص کنید:\n"
    "یکی از مقادیر سریع را انتخاب کنید یا مقدار دلخواه را بنویسید."
)
BTN_CUSTOM_VALUE = "✏️ مقدار دلخواه"
INVALID_VOLUME_ZERO = "⛔ حجم و زمان نامحدود مجاز نیست! لطفاً یک عدد بزرگ‌تر از صفر وارد کنید."
INVALID_NUMBER_POSITIVE = "⚠️ لطفاً یک عدد مثبت معتبر وارد کنید (مثال: 15 یا 25.5)."

CREATE_CHOOSE_DURATION = (
    "مرحلهٔ ۴ از ۴: مدت زمان اعتبار را به روز مشخص کنید:\n"
    "یکی از دکمه‌های سریع را انتخاب کرده یا مقدار دلخواه را بنویسید."
)
INVALID_DURATION_ZERO = "⛔ حجم و زمان نامحدود مجاز نیست! لطفاً یک عدد صحیح بزرگ‌تر از صفر وارد کنید."
INVALID_INTEGER_POSITIVE = "⚠️ لطفاً یک عدد صحیح مثبت معتبر وارد کنید (مثال: 30 یا 90)."

CREATE_SUMMARY_CARD = (
    "📋 <b>پیش‌نمایش مشخصات کاربر جدید:</b>\n\n"
    "🔹 نوع: <b>{section_fa}</b>\n"
    "👤 نام کاربر: <code>{name}</code>\n"
    "📦 حجم: <b>{volume_gb} گیگابایت</b>\n"
    "⏳ مدت اعتبار: <b>{duration_days} روز</b>\n\n"
    "آیا از ساخت این کاربر اطمینان دارید؟"
)
ACTION_CANCELLED = "❌ عملیات با موفقیت لغو شد."
PROCESSING_PANEL = "⏳ در حال ارتباط با پنل، لطفاً شکیبا باشید…"

USER_CREATED_SUCCESS = (
    "🎉 کاربر با موفقیت ساخته شد!\n\n"
    "👤 نام: <code>{name}</code>\n"
    "📦 حجم: <b>{volume_gb} GB</b> | ⏳ مدت: <b>{duration_days} روز</b>\n\n"
    "🔗 <b>لینک اشتراک (Subscription):</b>\n"
    "<code>{sub_link}</code>"
)
CONFIG_ITEM_TITLE = "کانفیگ {index} ({protocol}):"
BTN_MANAGE_THIS_USER = "⚙️ مدیریت این کاربر"


USERS_LIST_TITLE = "👥 <b>لیست کاربران (صفحهٔ {page} از {total_pages}):</b>\nبرای مشاهده جزئیات و مدیریت روی نام هر کاربر کلیک کنید:"
USERS_EMPTY = "📂 هنوز هیچ کاربری توسط شما در این بخش ساخته نشده است."
BTN_SEARCH_USER = "🔍 جستجوی کاربر"
PROMPT_SEARCH_USER = "لطفاً نام یا بخشی از نام کاربر مورد نظر را ارسال کنید:"
USER_NOT_FOUND = "⚠️ کاربر مورد نظر یافت نشد یا دسترسی به آن ندارید."

STATUS_ACTIVE_EMOJI = "🟢"
STATUS_WARNING_EMOJI = "🟡"
STATUS_DEPLETED_EMOJI = "🔴"
STATUS_DISABLED_EMOJI = "⚫"
STATUS_UNHEALTHY_EMOJI = "⚠️"
CLIENT_MISSING_ALERT = (
    "⚠️ <b>هشدار به مدیر اصلی:</b>\n"
    "کانفیگ کاربر <code>{name}</code> (ایمیل: <code>{email}</code>، اینباند: <code>{inbound_id}</code>) "
    "در پنل ۳x-ui یافت نشد یا دستی حذف شده است!\n"
    "وضعیت کاربر به «ناسالم» تغییر یافت. بررسی فرمایید."
)

USER_CARD_TITLE = (
    "👤 <b>اطلاعات کاربر: {name}</b> {status_emoji}\n\n"
    "🚇 بخش: <b>{section_fa}</b>\n"
    "📊 وضعیت: <b>{status_fa}</b>\n"
    "📦 حجم تنظیم‌شده: <b>{total_gb} گیگابایت</b>\n"
    "📈 مصرف کل: <b>{used_gb} گیگابایت</b>\n"
    "📉 باقی‌مانده: <b>{remaining_gb} گیگابایت</b>\n"
    "{progress_bar}\n\n"
    "⏳ زمان باقی‌مانده: <b>{remaining_time}</b>\n"
    "📅 تاریخ انقضا: <b>{expiry_date}</b>\n"
    "🔄 دفعات تمدید/ریست حجم: <b>{reset_count} بار</b>\n"
    "🗓 تاریخ ساخت: <b>{created_date}</b>\n"
    "{creator_info}\n"
    "🔗 <b>لینک ساب:</b>\n"
    "<code>{sub_url}</code>"
)
CREATOR_LABEL = "👤 سازنده: <b>{creator}</b>\n"

BTN_USER_DELETE = "🗑 حذف کاربر"
BTN_USER_RESET_VOL = "🔄 ریست حجم"
BTN_USER_RESET_TIME = "⏱ ریست تایم"
BTN_USER_CHANGE_VOL = "📦 تغییر حجم"
BTN_USER_CHANGE_TIME = "🕒 تغییر تایم"
BTN_USER_DISABLE = "⏸ غیرفعال‌سازی"
BTN_USER_ENABLE = "▶️ فعال‌سازی"
BTN_USER_RESEND = "📨 ارسال مجدد ساب و کانفیگ‌ها"

CONFIRM_DELETE_TITLE = (
    "⚠️ <b>هشدار حذف کاربر!</b>\n\n"
    "آیا مطمئن هستید که می‌خواهید کاربر <code>{name}</code> را حذف کنید؟\n"
    "این عملیات تمام کانفیگ‌های کاربر را از پنل پاک می‌کند و غیرقابل بازگشت است."
)
USER_DELETED_SUCCESS = "🗑 کاربر <code>{name}</code> با موفقیت از پنل حذف شد."

CONFIRM_RESET_VOL = "آیا از صفر کردن مصرف کاربر <code>{name}</code> و تمدید سهمیه اطمینان دارید؟"
VOL_RESET_SUCCESS = "✅ حجم کاربر <code>{name}</code> ریست شد و مصرف به صفر بازگشت."

CONFIRM_RESET_TIME = "آیا می‌خواهید مدت زمان اولیه ({duration_days} روز) برای کاربر <code>{name}</code> از همین لحظه دوباره شروع شود؟"
TIME_RESET_SUCCESS = "✅ زمان کاربر <code>{name}</code> ریست شد و اعتبار مجدداً فعال گردید."

ENTER_NEW_VOLUME = "لطفاً سهمیه حجم جدید کاربر <code>{name}</code> را به گیگابایت وارد کنید:"
VOL_CHANGE_SUCCESS = "✅ حجم کاربر <code>{name}</code> با موفقیت به <b>{new_gb} GB</b> تغییر یافت."

ENTER_NEW_DURATION = "لطفاً مدت زمان جدید اعتبار را به روز وارد کنید (از همین لحظه محاسبه می‌شود):"
TIME_CHANGE_SUCCESS = (
    "✅ مدت زمان اعتبار کاربر <code>{name}</code> به <b>{new_days} روز</b> از اکنون تنظیم شد."
)

USER_DISABLED_SUCCESS = "⏸ کاربر <code>{name}</code> غیرفعال شد."
USER_ENABLED_SUCCESS = "▶️ کاربر <code>{name}</code> مجدداً فعال شد."
CANNOT_ENABLE_DEPLETED = (
    "⚠️ این کاربر حجم یا زمانش تمام شده است. ابتدا حجم یا زمان را ریست/تغییر دهید و سپس فعال کنید."
)


BILLING_TITLE = "🧾 <b>بخش صورتحساب</b>\nلطفاً نوع اتصال مورد نظر را انتخاب کنید:"
BILLING_SUMMARY_CHAT = (
    "🧾 <b>خلاصهٔ صورتحساب بازهٔ جاری ({section_fa})</b>\n\n"
    "👥 تعداد کاربران مشمول: <b>{users_count} نفر</b>\n"
    "📦 مجموع حجم تخصیص‌یافته: <b>{total_allocated_gb} گیگابایت</b>\n"
    "📈 مجموع حجم مصرف‌شده: <b>{total_used_gb} گیگابایت</b>\n"
    "📅 تاریخ شروع بازه: <b>{started_at}</b>\n\n"
    "برای مشاهدهٔ ریز جزئیات، فایل اکسل را دریافت کنید:"
)
BTN_BILLING_TUNNEL = "🚇 صورتحساب تانل"
BTN_BILLING_NORMAL = "🌐 صورتحساب عادی"
BTN_GET_EXCEL = "📄 دریافت فایل Excel"
BILLING_EMPTY = "فایلی برای دریافت وجود ندارد یا هنوز هیچ کاربری ثبت نشده است."


ADMIN_PANEL_TITLE = "⚙️ <b>پنل مدیریت سرور و سیستم:</b>"
BTN_INBOUND_MAP = "🔌 تنظیم اینباندها"
BTN_ADMINS_MGMT = "👥 مدیریت ادمین‌ها"
BTN_RESET_BILLING = "🧾 صفر کردن صورتحساب"
BTN_SERVER_STATUS = "📡 وضعیت پنل"

INBOUND_MAP_TITLE = (
    "🔌 <b>نگاشت اینباندهای پنل به بخش‌ها:</b>\n"
    "روی دکمهٔ هر اینباند ضربه بزنید تا بین حالت‌ها تغییر کند:\n"
    "⬜ بدون بخش  ⟵  🚇 تانل  ⟵  🌐 عادی\n\n"
    "⚠️ <i>نکته: تغییر بخش اینباند، روی کاربرهای ساخته‌شدهٔ قبلی تأثیر خودکار ندارد.</i>"
)
INBOUND_BTN_LABEL = "{icon} #{id} | {remark} ({proto}:{port})"

ADMINS_LIST_TITLE = "👥 <b>لیست ادمین‌های ربات:</b>"
BTN_ADD_ADMIN = "➕ افزودن ادمین جدید"
PROMPT_ADD_ADMIN = (
    "لطفاً شناسهٔ عددی (Telegram ID) ادمین جدید را وارد کنید یا پیامی از او را به اینجا فوروارد کنید:"
)
ADMIN_ADDED_SUCCESS = "✅ ادمین جدید با شناسهٔ <code>{id}</code> با موفقیت اضافه شد."
INVALID_TELEGRAM_ID = "⚠️ شناسه تلگرام باید یک عدد مثبت باشد (مثال: <code>123456789</code>)."
CANNOT_REMOVE_SUPER = "⛔ ادمین اصلی (Super Admin) قابل تغییر یا حذف نیست."
ADMIN_STATUS_CHANGED = "✅ وضعیت ادمین تغییر کرد."
ADMIN_DELETED_SUCCESS = "🗑 ادمین با موفقیت حذف شد و تمام کاربرانش به شما (مدیر اصلی) منتقل شدند."

RESET_BILLING_CHOOSE_SECTION = (
    "🧾 <b>صفر کردن صورتحساب و بستن دوره:</b>\n\n"
    "لطفاً بخشی که می‌خواهید صورتحساب آن بسته و دورهٔ جدید شروع شود را انتخاب کنید:"
)
BTN_RESET_BILLING_TUNNEL = "🚇 بستن دوره تانل"
BTN_RESET_BILLING_NORMAL = "🌐 بستن دوره عادی"
BTN_RESET_BILLING_BOTH = "🔄 بستن هر دو دوره"
BTN_ARCHIVED_BILLINGS = "🗄 دانلود آرشیو دوره‌ها"

CONFIRM_CLOSE_PERIOD = (
    "⚠️ <b>تأیید بستن دوره صورتحساب ({section_fa})</b>\n\n"
    "📊 آمار این دوره:\n"
    "👥 تعداد کاربران: <b>{users_count} نفر</b>\n"
    "📦 مجموع حجم تخصیص‌یافته: <b>{allocated_gb} گیگابایت</b>\n"
    "📈 مجموع حجم مصرفی: <b>{used_gb} گیگابایت</b>\n\n"
    "با تأیید، فایل اکسل نهایی برای شما ارسال شده، دوره آرشیو می‌شود و دورهٔ جدید از صفر آغاز می‌گردد.\n"
    "آیا مطمئن هستید؟"
)
PERIOD_CLOSED_SUCCESS = "✅ دوره صورتحساب با موفقیت بسته شد و در آرشیو ثبت گردید."

SERVER_STATUS_CARD = (
    "📡 <b>وضعیت اتصال و منابع سرور:</b>\n\n"
    "🖥 <b>سرور میزبان ربات:</b>\n"
    "🔹 پردازنده (CPU): <b>{host_cpu_percent}٪</b> ({host_cpu_cores} هسته)\n"
    "🔹 حافظه رم: <b>{host_ram_used} / {host_ram_total}</b> (<b>{host_ram_percent}٪</b>)\n"
    "🔹 فضای دیسک: <b>{host_disk_used} / {host_disk_total}</b> (<b>{host_disk_percent}٪</b>)\n"
    "🔹 مصرف رم ربات: <b>{bot_ram_mb} MB</b>\n"
    "🔹 آپتایم سرور: <b>{host_uptime}</b>\n\n"
    "🌐 <b>پنل ریموت سنایی (3x-ui):</b>\n"
    "🔹 نسخهٔ پنل سنایی: <b>{panel_version}</b>\n"
    "🔹 نسخهٔ Xray: <b>{xray_version}</b>\n"
    "🔹 اتصال به پنل: <b>{conn_status}</b>\n"
    "🔹 پردازنده پنل (CPU): <b>{cpu_percent}٪</b>\n"
    "🔹 حافظه رم پنل: <b>{mem_used} / {mem_total}</b>\n"
    "🔹 تعداد کل اینباندها: <b>{inbounds_count} اینباند</b>\n"
    "🔹 آخرین همگام‌سازی: <b>{last_sync}</b>"
)
PANEL_ONLINE = "🟢 متصل و فعال"
PANEL_OFFLINE = "🔴 قطع یا عدم پاسخ‌گویی"


PANEL_COMMUNICATION_ERROR = (
    "❌ خطا در برقراری ارتباط با پنل سنایی!\nلطفاً لحظاتی بعد دوباره امتحان کنید."
)
INTERNAL_ERROR = "❌ خطایی رخ داده است. لطفاً دوباره تلاش کنید."
BTN_TRY_AGAIN = "🔄 تلاش مجدد"
BTN_EXCEL_DOWNLOAD = "📥 دانلود فایل"


STORE_WELCOME_DEFAULT = (
    "سلام <b>{name}</b> عزیز! 👋\n"
    "به ربات فروش و مدیریت اشتراک VPN خوش آمدید.\n"
    "از منوی زیر می‌توانید سرویس دلخواه خود را تهیه یا مدیریت کنید:"
)
CUSTOMER_MENU_TITLE = "🏠 <b>منوی اصلی فروشگاه</b>\nلطفاً گزینه مورد نظر خود را انتخاب کنید:"

BTN_CUST_BUY = "🛒 خرید سرویس / بسته"
BTN_CUST_TEST = "🧪 دریافت اکانت تست"
BTN_CUST_MY_PACKAGES = "📦 بسته‌های من"
BTN_CUST_WALLET = "👛 کیف پول من"
BTN_CUST_REFERRAL = "🤝 لینک دعوت و امتیاز"
BTN_CUST_SUPPORT = "💬 پیام به ادمین"


WALLET_CARD_TEXT = (
    "👛 <b>کیف پول من</b>\n\n"
    "💰 موجودی فعلی: <b>{balance:,} تومان</b>\n\n"
    "برای خرید بسته‌ها و سرویس‌ها ابتدا کیف پول خود را شارژ کنید:"
)
BTN_WALLET_TOPUP = "💳 شارژ کیف پول (کارت‌به‌کارت)"
PROMPT_TOPUP_AMOUNT = (
    "💳 <b>شارژ کیف پول</b>\n\n"
    "لطفاً مبلغ مورد نظر را انتخاب کنید یا مبلغ دلخواه را به <b>تومان</b> تایپ نمایید (مثلاً 200000):"
)
PROMPT_SEND_RECEIPT = (
    "💳 لطفاً مبلغ <b>{amount:,} تومان</b> را به شماره کارت زیر واریز کنید:\n\n"
    "💳 شماره کارت: <code>{card_number}</code>\n"
    "👤 به نام: <b>{card_holder}</b>\n\n"
    "📸 پس از واریز، <b>عکس رسید</b> یا <b>متن شماره پیگیری</b> را همین‌جا ارسال نمایید:"
)
RECEIPT_SUBMITTED_OK = (
    "✅ <b>رسید شما (#{receipt_id}) با موفقیت ثبت شد!</b>\n"
    "رسید شما برای بررسی به ادمین ارسال شد. به محض تأیید، موجودی کیف پول شما خودکار شارژ و به شما اطلاع داده می‌شود."
)
NO_PAYMENT_CONFIG = "⚠️ در حال حاضر اطلاعات کارت بانکی یا کانال رسید توسط ادمین تنظیم نشده است. لطفاً به پشتیبانی پیام دهید."


BUY_CHOOSE_CONFIG_TYPE = (
    "🛒 <b>خرید سرویس</b>\nلطفاً نوع اتصال (نوع کانفیگ) مورد نظر خود را انتخاب کنید:"
)
NO_ACTIVE_CONFIG_TYPES = "⚠️ در حال حاضر هیچ نوع کانفیگی برای فروش تعریف نشده است."
BUY_CHOOSE_PACKAGE = (
    "📦 <b>بسته‌های {ct_name}:</b>\nیکی از بسته‌های زیر را انتخاب کنید یا حجم دلخواه بسازید:"
)
PROMPT_CUSTOM_GB = (
    "✏️ <b>خرید حجم دلخواه ({ct_name})</b>\n\n"
    "💵 قیمت هر گیگابایت: <b>{price_per_gb:,} تومان</b>\n"
    "⏳ مدت اعتبار: <b>{days} روز</b>\n"
    "💡 حجم مجاز: بین <b>{min_gb:g}</b> تا <b>{max_gb:g}</b> گیگابایت\n\n"
    "لطفاً حجم مورد نیاز خود را به عدد وارد کنید (مثلاً 25):"
)
CHECKOUT_SUMMARY = (
    "🧾 <b>پیش‌فاکتور خرید اشتراک</b>\n\n"
    "🔹 نوع کانفیگ: <b>{ct_name}</b>\n"
    "📦 بسته: <b>{pkg_label}</b>\n"
    "💵 مبلغ کل: <b>{gross_price:,} تومان</b>\n"
    "{discount_line}"
    "✅ مبلغ قابل پرداخت: <b>{final_price:,} تومان</b>\n"
    "👛 موجودی کیف پول شما: <b>{wallet_balance:,} تومان</b>\n\n"
    "آیا خرید را تأیید می‌کنید؟"
)
PROMPT_DISCOUNT_CODE = "🎟 لطفاً <b>کد تخفیف</b> خود را ارسال کنید:"
PURCHASE_SUCCESS = (
    "🎉 <b>خرید شما با موفقیت انجام شد!</b>\n\n"
    "📦 سرویس: <b>{ct_name} — {pkg_label}</b>\n"
    "💳 مبلغ پرداخت‌شده: <b>{final_price:,} تومان</b>\n"
    "👛 موجودی باقی‌مانده: <b>{new_balance:,} تومان</b>\n\n"
    "🔗 <b>لینک اشتراک (Subscription):</b>\n"
    "<code>{sub_url}</code>"
)


MY_PACKAGES_EMPTY = "📦 شما در حال حاضر هیچ بستهٔ فعالی ندارید.\nبرای تهیه سرویس از دکمه «🛒 خرید سرویس» استفاده کنید."
MY_PACKAGES_LIST = (
    "📦 <b>بسته‌های من</b>\nبرای مشاهده حجم، زمان باقی‌مانده و دریافت کانفیگ روی هر سرویس کلیک کنید:"
)
MY_PACKAGE_DETAIL = (
    "📦 <b>مشخصات سرویس: {name}</b> {status_emoji}\n\n"
    "🔹 نوع کانفیگ: <b>{ct_name}</b>\n"
    "📊 وضعیت: <b>{status_fa}</b>\n"
    "📦 حجم باقی‌مانده: <b>{remaining_vol}</b>\n"
    "📈 مصرف‌شده: <b>{used_vol}</b>\n"
    "{progress_section}"
    "⏳ زمان باقی‌مانده: <b>{remaining_time}</b>\n"
    "📅 تاریخ انقضا: <b>{expiry_date}</b>\n"
    "👥 محدودیت کاربر (IP): <b>{limit_ip}</b>"
)


TEST_CHOOSE_TYPE = (
    "🧪 <b>دریافت اکانت تست رایگان</b>\nلطفاً نوع کانفیگی که می‌خواهید تست بگیرید را انتخاب کنید:"
)
NO_TEST_TYPES_AVAILABLE = "⚠️ در حال حاضر اکانت تست برای هیچ نوع کانفیگی فعال نیست."
TEST_CREATED_SUCCESS = (
    "🧪 <b>اکانت تست شما آماده است!</b>\n\n"
    "🔹 نوع: <b>{ct_name}</b>\n"
    "📦 حجم تست: <b>{vol_gb:g} GB</b>\n"
    "⏳ مدت زمان: <b>{hours} ساعت</b>\n\n"
    "🔗 <b>لینک اشتراک تست:</b>\n"
    "<code>{sub_url}</code>"
)


REFERRAL_INFO = (
    "🤝 <b>سیستم دعوت دوستان و دریافت کد تخفیف</b>\n\n"
    "👥 تعداد افراد دعوت‌شده توسط شما: <b>{total_invited} نفر</b>\n"
    "🛒 تعداد دعوت‌های خرید کرده: <b>{purchased_invited} نفر</b>\n"
    "{milestone_section}\n\n"
    "🔗 <b>لینک اختصاصی دعوت شما:</b>\n"
    "<code>{ref_link}</code>\n\n"
    "کافی است این لینک را برای دوستان خود بفرستید!"
)
SUPPORT_INFO = "💬 <b>ارتباط با پشتیبانی و ادمین:</b>\n\n{contacts}"
UNBLOCKED_ONLY_NOTICE = "⛔ دسترسی شما به ربات توسط مدیریت محدود شده است."
ANTI_SPAM_TRIGGERED = (
    "🛡 تعداد درخواست‌های شما بیش از حد مجاز است.\n"
    "لطفاً {seconds} ثانیه صبر کنید و سپس دوباره تلاش نمایید."
)
BTN_LANGUAGE = "🌐 زبان / Lang"
CHOOSE_LANGUAGE_TEXT = (
    "🌐 <b>انتخاب زبان ربات</b>\nChoose your preferred language / Wählen Sie Ihre Sprache:"
)
LANGUAGE_UPDATED = "✅ زبان ربات به <b>فارسی</b> تغییر یافت."
