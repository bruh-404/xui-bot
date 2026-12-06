TRANSLATIONS_FA_EXTRA: dict[str, str] = {
    "CHOOSE_LANG_PROMPT": (
        "🌐 <b>انتخاب زبان ربات</b>\n"
        "زبان مورد نظر خود را انتخاب کنید:\n\n"
        "<i>Choose your language / Wählen Sie Ihre Sprache</i>"
    ),
    "CMD_DESC_START": "شروع و منوی فروشگاه",
    "CMD_DESC_MENU": "نمایش منوی اصلی",
    "CMD_DESC_LANG": "تغییر زبان ربات (فارسی / EN / DE)",
    "CMD_DESC_CURRENCY": "تغییر واحد پول (تومان / یورو / دلار)",
    "CMD_DESC_ADMIN": "ورود به پنل مدیریت (ویژه ادمین)",
    "BTN_PREV": "◀️ قبلی",
    "BTN_NEXT": "بعدی ▶️",
    "PAGE_COUNTER": "صفحه {page} از {total}",
    "BTN_CLEAR_SEARCH": "🔄 پاک کردن جستجو",
    "BTN_ADD_VOL": "➕ افزودن حجم",
    "BTN_ADD_TIME": "➕ افزودن تایم",
    "BTN_CONFIRM_CLOSE_PERIOD": "✅ بله، ببند و آرشیو کن",
    "BTN_REFRESH": "🔄 به‌روزرسانی",
    "BTN_CHECKOUT_CONFIRM": "✅ تأیید پرداخت و دریافت",
    "BTN_CHECKOUT_DISCOUNT": "🎟 انتخاب / وارد کردن کد تخفیف",
    "BTN_CHECKOUT_CHANGE_DISCOUNT": "🎟 تغییر کد تخفیف ({n})",
    "BTN_CHECKOUT_DISABLE_DISCOUNT": "🚫 حذف تخفیف (نگه داشتن کد)",
    "BTN_DISCOUNT_MANUAL_ENTRY": "⌨️ وارد کردن کد دستی",
    "BTN_DISCOUNT_NONE_KEEP": "🚫 خرید بدون تخفیف (نگه داشتن کدها)",
    "BTN_BACK_TO_CHECKOUT": "🔙 بازگشت به فاکتور",
    "CHECKOUT_DISCOUNT_PICKER_TITLE": "🎟 <b>کدهای تخفیف فعال برای این بسته:</b>\n\nیکی از کدهای زیر را انتخاب کنید یا برای ذخیره کردن کدتان گزینهٔ «بدون تخفیف» را بزنید:",
    "CHECKOUT_DISCOUNT_PICKER_EMPTY": "🎟 در حال حاضر کد تخفیف فعالی برای این بسته ندارید.\nمی‌توانید کد تخفیف خود را به‌صورت دستی وارد کنید:",
    "CHECKOUT_DISCOUNT_DISABLED_NOTE": "\nℹ️ <i>تخفیف برای این خرید غیرفعال شد (کدهای شما ذخیره می‌مانند).</i>",
    "SELECT_CATEGORY": "📦 <b>پکیج‌های سرویس</b>\n\nلطفاً پکیج مورد نظر خود را انتخاب کنید:",
    "CATEGORY_UNASSIGNED": "📂 سایر سرویس‌ها",
    "CHECKOUT_REGION_LINE": "🌍 ریجن سرور: <b>{region}</b>\n",
    "CHECKOUT_SPECS_LINE": "📊 حجم: <b>{vol}</b>  |  ⏳ زمان: <b>{dur}</b>\n",
    "NO_TIME_LIMIT": "♾ بدون محدودیت زمانی",
    "DURATION_DAYS_FMT": "{d} روز",
    "WALLET_RESERVED_NOTICE": "\n🔒 <i>مبلغ <b>{reserved}</b> از کیف پول شما برای تمدید خودکار بسته(های) <b>{services}</b> بلوکه شده است. برای آزادسازی آن به بخش «بسته‌های من» بروید و تمدید خودکار را غیرفعال کنید.</i>",
    "ERR_INSUFFICIENT_WITH_RESERVED": "⚠️ موجودی قابل برداشت شما کافی نیست! شما <b>{shortfall}</b> کم دارید.\n\n🔒 مبلغ <b>{reserved}</b> از کیف پول شما برای تمدید خودکار بسته <b>{services}</b> بلوکه شده است. در صورت انصراف از بلوکه، به بخش «بسته‌های من» بروید و تمدید خودکار آن را غیرفعال کنید.",
    "BTN_AUTO_RENEW_ON": "🔄 تمدید خودکار: 🟢 فعال (لغو و آزادسازی)",
    "BTN_AUTO_RENEW_OFF": "🔄 فعال‌سازی تمدید خودکار",
    "AUTO_RENEW_ENABLED_OK": "✅ تمدید خودکار برای سرویس <code>{name}</code> فعال شد و مبلغ <b>{amount}</b> از کیف پول شما برای تمدید آن بلوکه گردید.",
    "AUTO_RENEW_DISABLED_OK": "✅ تمدید خودکار سرویس <code>{name}</code> غیرفعال شد و مبلغ <b>{amount}</b> در کیف پول شما آزاد گردید.",
    "AUTO_RENEW_EXECUTED_USER": "🔄 <b>تمدید خودکار انجام شد!</b>\n\nسرویس <code>{name}</code> با مبلغ بلوکه‌شدهٔ <b>{amount}</b> به‌صورت خودکار تمدید شد.\n📅 انقضای جدید: <b>{expiry}</b>",
    "AUTO_RENEW_DISABLED_ADMIN": "⚠️ قابلیت تمدید خودکار در حال حاضر توسط ادمین غیرفعال است.",
    "EXTRA_TRAFFIC_DISABLED_ERR": "⚠️ خرید ترافیک اضافه برای این بسته فعال نیست.",
    "BTN_BUY_EXTRA_TRAFFIC": "➕ خرید ترافیک اضافه",
    "PROMPT_EXTRA_TRAFFIC": "➕ <b>خرید ترافیک اضافه برای سرویس <code>{name}</code></b>\n\n💵 تعرفه هر گیگابایت: <b>{price_per_gb}</b>\n👛 موجودی قابل برداشت: <b>{avail_balance}</b>\n\nچند گیگابایت ترافیک اضافه می‌خواهید؟ (مثلاً <code>10</code> یا <code>25</code>):",
    "EXTRA_TRAFFIC_SUCCESS": "✅ <b>ترافیک اضافه با موفقیت اعمال شد!</b>\n\nسرویس: <code>{name}</code>\n➕ حجم اضافه‌شده: <b>{gb:g} GB</b>\n💵 مبلغ پرداختی: <b>{cost}</b>\n👛 موجودی باقی‌مانده: <b>{balance}</b>",
    "EXPIRY_ALERT_3D": "⏳ <b>یادآوری تمدید اشتراک (۳ روز مانده)</b>\n\nسرویس <code>{name}</code> تا <b>۳ روز دیگر</b> منقضی می‌شود. از دکمه زیر می‌توانید آن را تمدید کنید:",
    "LOW_VOL_10PCT_ALERT": "⚠️ <b>هشدار کاهش حجم (کمتر از ۱۰٪)</b>\n\nاز حجم سرویس <code>{name}</code> فقط <b>{rem}</b> باقی مانده است.{extra_note}",
    "LOW_VOL_1GB_ALERT": "⚠️ <b>هشدار ۱ گیگابایت پایانی</b>\n\nاز حجم سرویس <code>{name}</code> کمتر از <b>۱ گیگابایت</b> ({rem}) باقی مانده است.{extra_note}",
    "DEPLETED_VOL_ALERT": "🔴 <b>اتمام حجم سرویس</b>\n\nحجم سرویس <code>{name}</code> به پایان رسیده است.{extra_note}",
    "EXTRA_TRAFFIC_PRICE_NOTE": "\n➕ قیمت هر گیگ ترافیک اضافه برای این بسته: <b>{price}</b> — از دکمه زیر می‌توانید ترافیک اضافه تهیه کنید:",
    "FAIR_USE_ABUSE_ALERT": "⚠️ <b>هشدار مصرف غیرمتعارف</b>\n\nحجم سرویس نامحدود <code>{name}</code> پیش از گذشت <b>{days} روز</b> به پایان رسید و مشکوک به استفاده غیرمتعارف تشخیص داده شد.\nلطفاً به پشتیبانی پیام دهید یا از بخش خرید ترافیک اضافه اقدام نمایید.",
    "FAIR_USE_AUTO_RESET_USER": "♻️ <b>حجم سرویس نامحدود شما ریست شد!</b>\n\nحجم سرویس <code>{name}</code> به‌صورت خودکار تازه‌سازی شد (بدون تغییر در زمان اعتبار).",
    "FAIR_USE_REJECTED_USER": "ℹ️ درخواست ریست حجم سرویس <code>{name}</code> توسط ادمین تأیید نشد. می‌توانید به پشتیبانی پیام دهید یا ترافیک اضافه خریداری کنید.",
    "MY_PACKAGE_AUTO_RENEW_LINE": "\n🔄 تمدید خودکار: <b>{state}</b>",
    "MY_PACKAGE_REGION_LINE": "\n🌍 ریجن سرور: <b>{region}</b>",
    "BTN_MYPKG_SUB": "🔗 دریافت لینک ساب",
    "BTN_MYPKG_CFG": "📄 دریافت کانفیگ‌ها",
    "BTN_MYPKG_QR": "📷 دریافت QR Code",
    "BTN_ADM_CONFIG_TYPES": "🧩 انواع کانفیگ و بسته‌ها",
    "BTN_ADM_USERS": "👥 مدیریت کاربران",
    "BTN_ADM_CREATE_USER": "➕ ساخت کاربر دستی",
    "BTN_ADM_BROADCAST": "📢 پیام همگانی",
    "BTN_ADM_FINANCE": "🖥 سرورهای ایران و گزارش مالی",
    "BTN_ADM_SALES_EXCEL": "📊 اکسل فروش ماهانه",
    "BTN_ADM_DISCOUNTS": "🎟 تخفیف‌ها و دعوت",
    "BTN_ADM_SETTINGS": "⚙️ تنظیمات ربات و تست",
    "BTN_ADM_BILLING": "🧾 صورتحساب دوره‌ای و آرشیو",
    "BTN_TOGGLE_DEACTIVATE": "⚫ غیرفعال",
    "BTN_TOGGLE_ACTIVATE": "🟢 فعال",
    "BTN_DELETE": "🗑 حذف",
    "UNLIMITED_LABEL": "نامحدود",
    "UNLIMITED_INF": "نامحدود (∞)",
    "LIMIT_IP_USERS": "{n} کاربر هم‌زمان",
    "LIMIT_IP_SHORT": " | {n} کاربره",
    "DAYS_UNIT": "{days} روز",
    "HOURS_UNIT": "{hours} ساعت",
    "CUSTOM_GB_BTN": "✏️ خرید حجم دلخواه (گیگی {price:,} ت)",
    "TEST_PKG_BTN": "🧪 تست {name} ({vol:g} GB | {hours} ساعت)",
    "DEFAULT_ADMIN_NAME": "ادمین",
    "DEFAULT_NO_USERNAME": "بدون یوزرنیم",
    "DEFAULT_INBOUND_LABEL": "اینباند",
    "STATUS_ACTIVE": "فعال",
    "STATUS_DEPLETED": "پایان حجم",
    "STATUS_EXPIRED": "منقضی‌شده",
    "STATUS_DISABLED": "غیرفعال",
    "STATUS_UNHEALTHY": "ناسالم (حذف دستی در پنل)",
    "SECTION_TUNNEL": "تانل",
    "SECTION_NORMAL": "عادی / بین‌الملل",
    "CHECKOUT_FREE_NOTICE": "\n\n🎁 <i>این سفارش با کد هدیه به‌صورت کاملاً رایگان (۰ تومان) فعال می‌شود.</i>",
    "CHECKOUT_INSUFFICIENT": "\n\n⚠️ <i>موجودی کیف پول شما کافی نیست. ابتدا کیف پول را شارژ کنید.</i>",
    "FIRST_PURCHASE_TAG": "تخفیف خرید اول",
    "DISCOUNT_TAG": "تخفیف ({code})",
    "DISCOUNT_APPLIED": "✅ کد تخفیف <code>{code}</code> با موفقیت اعمال شد!",
    "INVALID_DISCOUNT_FALLBACK": "❌ کد تخفیف نامعتبر است.",
    "PKG_UNAVAILABLE": "⚠️ بسته در دسترس نیست.",
    "SECTION_INACTIVE": "⚠️ این بخش یافت نشد یا غیرفعال است.",
    "CUSTOM_GB_DISABLED": "⚠️ خرید حجم دلخواه غیرفعال است.",
    "VOLUME_RANGE_ERR": "⚠️ لطفاً عددی بین {min_gb:g} تا {max_gb:g} وارد کنید.",
    "SERVICE_NOT_FOUND": "⚠️ سرویس یافت نشد.",
    "NO_CONFIGS_FOUND": "⚠️ کانفیگی یافت نشد.",
    "SUB_LINK_HEADER": "🔗 <b>لینک اشتراک (Subscription):</b>\n<code>{sub_url}</code>",
    "CONFIGS_LIST_HEADER": "📄 <b>کانفیگ‌ها:</b>\n\n{formatted}",
    "SEPARATE_CONFIGS_HEADER": "📄 <b>کانفیگ‌های مجزا:</b>\n\n{formatted}",
    "QR_SERVICE_CAPTION": "📷 QR کد سرویس <code>{name}</code>",
    "SCAN_QR_CAPTION": "📷 اسکن سریع QR کد لینک اشتراک",
    "NEXT_TEST_AVAILABLE": "\n\n📅 زمان مجاز بعدی: <b>{date}</b>",
    "REFERRAL_REWARD_ROW": "🎁 جایزه هر <b>{threshold} {mode}</b>: <b>{reward}</b> کد تخفیف اختصاصی\n📊 پیشرفت فعلی: <b>{progress} / {threshold}</b>",
    "REFERRAL_LOCK_NOTE": "\n🔒 <i>شما هم‌اکنون یک کد تخفیف جایزهٔ مصرف‌نشده دارید؛ پس از استفاده از آن، شمارنده جایزهٔ بعدی باز می‌شود.</i>",
    "REFERRAL_DISABLED": "ℹ️ طرح جایزه دعوت در حال حاضر غیرفعال است.",
    "REFERRAL_MODE_SIGNUP": "عضویت",
    "REFERRAL_MODE_PURCHASE": "اولین خرید",
    "DEFAULT_SUPPORT_CONTACT": "⚠️ ادمین پشتیبانی هنوز توسط مدیریت تنظیم نشده است.",
    "SUPPORT_NOT_CONFIGURED": "⚠️ ادمین پشتیبانی هنوز توسط مدیریت تنظیم نشده است.",
    "DC_ERR_PACKAGES_ONLY": "⚠️ این کد فقط برای بسته‌های مشخص‌شده ({packages}) قابل استفاده است.",
    "FORCE_JOIN_PROMPT": "📢 <b>عضویت اجباری</b>\n\nبرای استفاده از امکانات ربات ابتدا در کانال/گروه‌های زیر عضو شوید و سپس دکمهٔ «✅ بررسی عضویت» را بزنید:",
    "BTN_FORCE_JOIN_CHECK": "✅ عضو شدم (بررسی عضویت)",
    "FORCE_JOIN_STILL_MISSING": "⚠️ هنوز عضو همهٔ کانال/گروه‌های الزامی نشده‌اید.",
    "FORCE_JOIN_OK": "✅ عضویت شما تأیید شد! خوش آمدید.",
    "INVALID_TOPUP_AMOUNT": "⚠️ لطفاً یک مبلغ صحیح حداقل ۱,۰۰۰ تومان به عدد وارد کنید (مثال: 150000).",
    "INVALID_RECEIPT_INPUT": "⚠️ لطفاً عکس رسید یا متن شماره پیگیری را ارسال نمایید.",
    "RECEIPT_APPROVED_USER": "✅ <b>رسید پرداخت شما (#{receipt_id}) تأیید شد!</b>\n\n💰 مبلغ افزوده‌شده: <b>{amount:,} تومان</b>\n👛 موجودی فعلی کیف پول شما: <b>{balance:,} تومان</b>",
    "RECEIPT_REJECTED_USER": "❌ <b>رسید پرداخت شما (#{receipt_id}) تأیید نشد.</b>\n💰 مبلغ: {amount:,} تومان\n📝 توضیح: {reason}\n\nدر صورت نیاز می‌توانید مجدداً رسید معتبر ارسال کنید یا با پشتیبانی تماس بگیرید.",
    "EXPIRY_ALERT_2D": "⏳ <b>یادآوری تمدید اشتراک (۲ روز باقی‌مانده)!</b>\n\nکمتر از <b>۲ روز</b> تا پایان اعتبار سرویس <code>{name}</code> باقی مانده است.\nلطفاً برای جلوگیری از قطع شدن، از دکمهٔ زیر اقدام به تمدید سرویس خود کنید (با تمدید، زمان و حجم سرویس ریست می‌شود).",
    "LOW_TIME_ALERT": "⏳ <b>یادآوری تمدید اشتراک (۱ روز باقی‌مانده)!</b>\n\nکمتر از <b>۱ روز (۲۴ ساعت)</b> تا پایان اعتبار سرویس <code>{name}</code> باقی مانده است.\nلطفاً همین حالا از دکمهٔ زیر سرویس خود را تمدید کنید تا زمان و حجم آن ریست شود.",
    "EXPIRY_ALERT_1H": "🚨 <b>هشدار فوری اتمام اشتراک (کمتر از ۱ ساعت)!</b>\n\nکمتر از <b>۱ ساعت</b> تا پایان اعتبار سرویس <code>{name}</code> باقی مانده است!\nبرای جلوگیری از قطع اتصال، همین الان دکمهٔ تمدید را بزنید تا زمان و حجم سرویس شما ریست شود.",
    "BTN_MYPKG_RENEW": "🔄 تمدید سرویس",
    "RENEW_NOT_ELIGIBLE_TEST": "⚠️ اکانت‌های تست قابلیت تمدید ندارند.",
    "RENEW_TOO_EARLY": "⚠️ گزینهٔ تمدید فقط زمانی فعال است که کمتر از ۲ روز (۴۸ ساعت) به پایان اعتبار سرویس باقی مانده باشد.",
    "RENEW_NO_PRICING": "⚠️ تعرفهٔ تمدید برای این سرویس یافت نشد. لطفاً سرویس جدید تهیه کنید.",
    "RENEW_SUCCESS": (
        "🎉 <b>سرویس شما با موفقیت تمدید شد!</b>\n\n"
        "🔹 سرویس: <code>{name}</code>\n"
        "📦 نوع / بسته: <b>{ct_name} — {pkg_label}</b>\n"
        "🔄 وضعیت: <b>زمان و حجم سرویس ریست شد</b>\n"
        "📅 تاریخ انقضای جدید: <b>{expiry_date}</b>\n"
        "💳 مبلغ پرداختی: <b>{final_display}</b>\n"
        "👛 موجودی باقی‌مانده: <b>{balance_display}</b>"
    ),
    "DIRECT_RENEW_AUTO_DONE": "🎉 پرداخت شما تأیید شد و سرویس به‌صورت خودکار تمدید (زمان و حجم ریست) شد!",
    "LOW_VOL_ALERT": "📦 <b>هشدار اتمام حجم سرویس!</b>\n\nکمتر از <b>۱ گیگابایت</b> از حجم سرویس <code>{name}</code> باقی مانده است (باقی‌مانده: <b>{rem}</b>).\nبرای جلوگیری از قطع شدن، سرویس جدید تهیه کنید.",
    "DC_ERR_INVALID": "❌ کد تخفیف واردشده معتبر نیست یا غیرفعال شده است.",
    "DC_ERR_OWNER_ONLY": "⛔ این کد تخفیف اختصاصی بوده و فقط روی حساب کاربری صاحب آن قابل استفاده است.",
    "DC_ERR_NOT_STARTED": "⏳ زمان استفاده از این کد تخفیف هنوز شروع نشده است.",
    "DC_ERR_EXPIRED": "⌛ مهلت استفاده از این کد تخفیف به پایان رسیده است.",
    "DC_ERR_MAX_USES": "⚠️ ظرفیت استفاده از این کد تخفیف تکمیل شده است.",
    "DC_ERR_FIRST_ONLY": "⚠️ این کد تخفیف فقط مخصوص اولین خرید کاربران جدید است.",
    "DC_ERR_ALREADY_USED": "⚠️ شما قبلاً از این کد تخفیف استفاده کرده‌اید.",
    "DC_ERR_CONFIG_TYPE_ONLY": "⚠️ این کد تخفیف فقط برای خرید از نوع «{ct_name}» معتبر است.",
    "DC_ERR_MIN_PURCHASE": "⚠️ حداقل مبلغ خرید برای این کد {amount} تومان است.",
    "DC_ERR_NO_CUSTOMER": "❌ حساب کاربری یافت نشد.",
    "DC_FREE_LABEL": "یک خرید رایگان",
    "DC_PERCENT_LABEL": "{value}٪ تخفیف",
    "DC_FIXED_LABEL": "{amount} تومان تخفیف",
    "DC_CT_SCOPE_SUFFIX": "{base} (مخصوص «{ct_name}»)",
    "DC_NOTIFY_REASON_REF": "🎉 تبریک! به‌خاطر تکمیل حد نصاب دعوت دوستان",
    "DC_NOTIFY_REASON_GIFT": "🎁 یک کد هدیه/تخفیف جدید",
    "DC_NOTIFY_REASON_CAMPAIGN": "🎉 تبریک! به‌عنوان جایزهٔ کمپین «{name}» یک کد تخفیف",
    "DC_ALLOWED_PKGS_LINE": "\n📦 بسته‌های مجاز: <b>{packages}</b>",
    "CAMP_SECTION_HEADER": "\n\n🎯 <b>کمپین‌ها و ایونت‌های فعال دریافت کد تخفیف:</b>",
    "CAMP_CLAIM_BTN": "🎁 دریافت جایزه: {name}",
    "CAMP_CHECK_REF_BTN": "🔍 بررسی دعوت کانال‌ها: {name}",
    "CAMP_REF_PROGRESS_ALERT": "📊 پیشرفت فعلی شما در «{name}»: {progress} از {threshold} نفر",
    "BTN_CURRENCY": "💱 واحد پول ({curr})",
    "CHOOSE_CURRENCY_PROMPT": "💱 <b>انتخاب واحد پول نمایش قیمت‌ها</b>\nواحد پول مورد نظر خود را انتخاب کنید:",
    "CURRENCY_UPDATED": "✅ واحد پول شما به <b>{label}</b> تغییر یافت.",
    "BTN_DIRECT_PAY": "💳 پرداخت مستقیم ({amount})",
    "PROMPT_DIRECT_PAY_RECEIPT": (
        "💳 <b>پرداخت مستقیم سفارش</b>\n\n"
        "📦 سفارش: <b>{order_label}</b>\n"
        "💰 مبلغ قابل واریز: <b>{amount_display}</b>{toman_equiv}\n\n"
        "💳 شماره کارت: <code>{card_number}</code>\n"
        "👤 به نام: <b>{card_holder}</b>\n\n"
        "📸 پس از واریز، <b>عکس رسید</b> یا <b>متن شماره پیگیری</b> را همینجا ارسال کنید تا پس از تأیید ادمین، سرویس شما به‌صورت خودکار فعال و ارسال شود:"
    ),
    "WALLET_CARD_CUSTOM": (
        "👛 <b>کیف پول من</b>\n\n"
        "💰 موجودی فعلی: <b>{balance_display}</b>\n"
        "💱 واحد پول فعال: <b>{currency_label}</b>\n\n"
        "برای خرید سرویس یا شارژ دلخواه از دکمه‌های زیر استفاده کنید:"
    ),
    "PROMPT_TOPUP_CUSTOM_CURR": (
        "💳 <b>شارژ کیف پول ({currency_label})</b>\n\n"
        "یکی از مبالغ زیر را انتخاب کنید یا <b>مبلغ دلخواه</b> خود را به عدد وارد کنید ({example}):"
    ),
    "PROMPT_SEND_RECEIPT_CURR": (
        "💳 لطفاً مبلغ <b>{amount_display}</b>{toman_equiv} را به شماره کارت زیر واریز کنید:\n\n"
        "💳 شماره کارت: <code>{card_number}</code>\n"
        "👤 به نام: <b>{card_holder}</b>\n\n"
        "📸 سپس <b>عکس رسید</b> یا <b>متن رسید / شماره پیگیری</b> را همینجا ارسال نمایید:"
    ),
    "INVALID_TOPUP_CURR": "⚠️ لطفاً یک مبلغ معتبر به عدد وارد کنید ({example}).",
    "RECEIPT_ADMIN_MSG_TO_USER": "💬 <b>پیام ادمین دربارهٔ رسید #{receipt_id}:</b>\n\n{text}",
    "BTN_USER_REPLY_RECEIPT": "↩️ پاسخ به ادمین (یک‌بار)",
    "PROMPT_USER_RECEIPT_REPLY": "✏️ پاسخ خود را دربارهٔ رسید <b>#{receipt_id}</b> ارسال کنید (متن یا عکس — پس از ارسال، تا پاسخ بعدی ادمین امکان ارسال مجدد نیست):",
    "USER_RECEIPT_REPLY_SENT": "✅ پاسخ شما دربارهٔ رسید <b>#{receipt_id}</b> برای ادمین ارسال شد.",
    "USER_RECEIPT_REPLY_USED": "⚠️ شما قبلاً به این پیام پاسخ داده‌اید. تا زمان پاسخ مجدد ادمین امکان ارسال مجدد وجود ندارد.",
    "RECEIPT_PRICE_ADJUSTED_USER": (
        "✅ <b>رسید پرداخت شما (#{receipt_id}) با مبلغ اصلاح‌شده تأیید شد!</b>\n\n"
        "💰 مبلغ واریز‌شده به کیف پول: <b>{amount_display}</b>\n"
        "👛 موجودی فعلی کیف پول: <b>{balance_display}</b>"
    ),
    "DIRECT_ORDER_AUTO_DELIVERED": "🎉 پرداخت شما تأیید شد و سفارش به‌صورت خودکار فعال گردید!",
    "DIRECT_ORDER_CREDITED_MANUAL": "✅ مبلغ به کیف پول شما واریز شد؛ اما در فعال‌سازی خودکار خطا رخ داد ({err}). موجودی در کیف پول شما محفوظ است و می‌توانید مجدداً از منوی خرید اقدام کنید.",
    "CHECKOUT_SUMMARY_CURR": (
        "🧾 <b>پیش‌فاکتور خرید</b>\n\n"
        "🔹 نوع کانفیگ: <b>{ct_name}</b>\n"
        "📦 بسته: <b>{pkg_label}</b>\n"
        "💵 مبلغ کل: <b>{gross_display}</b>\n"
        "{discount_line}"
        "✅ قابل پرداخت: <b>{final_display}</b>\n"
        "👛 موجودی کیف پول: <b>{wallet_display}</b>{shortfall_line}\n\n"
        "{action_hint}"
    ),
    "CHECKOUT_HINT_WALLET": "آیا پرداخت از کیف پول را تأیید می‌کنید؟",
    "CHECKOUT_HINT_DIRECT": "موجودی کیف پول کافی نیست؛ می‌توانید مابه‌التفاوت را مستقیماً کارت‌به‌کارت واریز کرده و رسید بفرستید:",
    "CHECKOUT_SHORTFALL_LINE": "\n💳 مبلغ مورد نیاز برای واریز: <b>{shortfall_display}</b>",
    "DC_NOTIFY_MSG": "{reason} اختصاصی برای شما ایجاد شد:\n\n🎟 کد تخفیف: <code>{code}</code>\n💰 اعتبار: <b>{label}</b>\n\nاین کد فقط روی حساب کاربری شما قابل استفاده است.",
    "DC_NOTIFY_LOCK_NOTE": "\n💡 توجه: جایزهٔ دعوت بعدی پس از استفاده از همین کد برای شما فعال می‌شود.",
    "PROMOS_HEADER": "🎁 <b>تخفیف‌ها و جشنواره‌های فعال:</b>\n",
    "PROMO_FIRST_PURCHASE": "🎊 تخفیف خودکار خرید اول: <b>{val}</b>",
    "PROMO_CODE_LINE": "🎟 کد <code>{code}</code> — <b>{val}</b>{tag}",
    "PROMO_PERSONAL_TAG": " (اختصاصی شما)",
    "PROMO_REFERRAL_LINE": "🤝 طرح دعوت: با هر <b>{threshold} {mode}</b> موفق، کد تخفیف <b>{reward}</b> بگیرید!",
    "ERR_START_FIRST": "❌ ابتدا دستور /start را ارسال کنید.",
    "ERR_CONFIG_TYPE_INACTIVE": "⚠️ این نوع کانفیگ یافت نشد یا غیرفعال است.",
    "ERR_PACKAGE_NOT_FOUND": "⚠️ بسته انتخاب‌شده در دسترس نیست.",
    "ERR_CUSTOM_GB_DISABLED": "⚠️ خرید حجم دلخواه برای این بخش فعال نیست.",
    "ERR_INVALID_VOLUME_RANGE": "⚠️ حجم درخواستی باید بین {min_gb:g} تا {max_gb:g} گیگابایت باشد.",
    "ERR_NO_INBOUNDS": "⚠️ هنوز اینباندی برای این نوع کانفیگ تنظیم نشده است.",
    "ERR_NO_VALID_INBOUNDS": "⚠️ اینباندهای متصل به این بخش روی پنل یافت نشدند.",
    "ERR_INVALID_DISCOUNT": "کد تخفیف معتبر نیست.",
    "ERR_INSUFFICIENT_BALANCE": "⚠️ موجودی کیف پول کافی نیست!\n💳 مبلغ قابل پرداخت: <b>{final_price:,} تومان</b>\n👛 موجودی فعلی: <b>{balance:,} تومان</b>",
    "ERR_INSUFFICIENT_BALANCE_SHORT": "⚠️ موجودی کیف پول کافی نیست.",
    "ERR_TEST_DISABLED": "⚠️ دریافت اکانت تست برای این نوع کانفیگ فعال نیست.",
    "ERR_TEST_LIMIT": "⚠️ شما قبلاً اکانت تست خود را دریافت کرده‌اید و هنوز زمان دریافت مجدد فرا نرسیده است.",
    "ERR_NO_TEST_INBOUNDS": "⚠️ اینباندی برای تست این نوع کانفیگ تنظیم نشده است.",
    "ERR_NO_VALID_TEST_INBOUNDS": "⚠️ اینباندهای تست روی پنل یافت نشدند.",
    "SESSION_EXPIRED": "⚠️ نشست قبلی منقضی شده است؛ لطفاً دوباره شروع کنید.",
    "BTN_RESET_LINK": "🔐 ریست لینک / UUID",
    "BTN_CONFIRM_LINK_RESET": "✅ بله، لینک قبلی باطل و لینک جدید صادر شود",
    "LINK_RESET_CONFIRM_WARN": (
        "🔐 <b>ریست لینک اشتراک و تغییر UUID</b>\n\n"
        "⚠️ با تأیید این عملیات:\n"
        "• لینک سابسکریپشن و تمام کانفیگ‌های قبلی این سرویس <b>فوراً باطل</b> می‌شوند.\n"
        "• یک لینک و UUID کاملاً جدید صادر می‌شود.\n"
        "• <b>حجم باقی‌مانده و تاریخ انقضا بدون هیچ تغییری حفظ می‌شوند.</b>\n\n"
        "آیا ادامه می‌دهید؟"
    ),
    "LINK_RESET_DISABLED": "⚠️ قابلیت ریست لینک اشتراک در حال حاضر غیرفعال است.",
    "LINK_RESET_NOT_ELIGIBLE": "⚠️ این سرویس (تست یا غیرفعال) مجاز به ریست لینک نیست.",
    "LINK_RESET_COOLDOWN": "⏳ اخیراً لینک خود را ریست کرده‌اید. لطفاً {minutes} دقیقه دیگر دوباره تلاش کنید.",
    "LINK_RESET_SUCCESS": (
        "🔐 <b>لینک اشتراک و UUID سرویس <code>{name}</code> با موفقیت تغییر یافت!</b>\n\n"
        "لینک قبلی باطل شد. لینک جدید شما:\n<code>{sub_url}</code>"
    ),
    "BTN_GIFT_HUB": "🎁 کادو و کارت هدیه",
    "BTN_GIFT_BUY": "🎁 خرید کادو برای دیگران",
    "BTN_GIFT_REDEEM": "🎟 وارد کردن کد هدیه",
    "BTN_GIFT_MINE": "📋 کادوهای خریداری‌شده من",
    "BTN_GIFT_TYPE_WALLET": "👛 شارژ کیف پول هدیه",
    "BTN_GIFT_TYPE_PACKAGE": "📦 هدیه یک بسته سرویس",
    "BTN_GIFT_MODE_DIRECT": "👤 ارسال مستقیم به آیدی / یوزرنیم تلگرام",
    "BTN_GIFT_MODE_CODE": "🎟 صدور کد هدیه زمان‌دار ({ttl} ساعت)",
    "BTN_GIFT_SKIP_MSG": "⏭ ادامه بدون متن پیام",
    "BTN_GIFT_CONFIRM_REC": "✅ تایید گیرنده",
    "BTN_GIFT_CHANGE_REC": "✏️ تغییر گیرنده",
    "BTN_GIFT_PAY_NOW": "💳 پرداخت از کیف پول و صدور کادو",
    "BTN_GIFT_REGEN_CODE": "🔄 تولید مجدد کد (رایگان)",
    "GIFT_FEATURE_DISABLED": "⚠️ سیستم کادو و کارت هدیه در حال حاضر غیرفعال است.",
    "GIFT_DIRECT_DISABLED": "⚠️ ارسال مستقیم کادو در حال حاضر غیرفعال است.",
    "GIFT_CODE_DISABLED": "⚠️ صدور/استفاده از کد هدیه در حال حاضر غیرفعال است.",
    "GIFT_SELF_NOT_ALLOWED": "⚠️ نمی‌توانید به حساب خودتان کادو مستقیم ارسال کنید.",
    "GIFT_MENU_TITLE": (
        "🎁 <b>بخش کادو و کارت هدیه</b>\n\n"
        "می‌توانید برای دوستانتان شارژ کیف پول یا بسته VPN هدیه بفرستید (مستقیم به آیدی یا با کد زمان‌دار {ttl} ساعته) یا کد هدیه دریافتی را ثبت کنید:"
    ),
    "GIFT_CHOOSE_TYPE": "🎁 <b>نوع کادو را انتخاب کنید:</b>",
    "GIFT_PROMPT_WALLET_AMT": "💵 مبلغ شارژ کیف پول هدیه را از گزینه‌ها انتخاب یا عدد دلخواه را ارسال کنید:",
    "GIFT_CHOOSE_CT": "🔹 نوع کانفیگ بستهٔ هدیه را انتخاب کنید:",
    "GIFT_CHOOSE_PKG": "📦 بستهٔ مورد نظر جهت هدیه را انتخاب کنید:",
    "GIFT_CHOOSE_DELIVERY_MODE": (
        "📮 <b>روش تحویل کادو را انتخاب کنید:</b>\n\n"
        "• <b>ارسال مستقیم:</b> آیدی یا یوزرنیم گیرنده را می‌دهید و پس از تایید برایش اعمال می‌شود.\n"
        "• <b>کد هدیه زمان‌دار:</b> یک کد امن و طولانی با اعتبار <b>{ttl} ساعت</b> صادر می‌شود (اگر تا آن زمان استفاده نشد، بدون پرداخت مجدد می‌توانید کد تازه تولید کنید)."
    ),
    "GIFT_PROMPT_RECIPIENT": "👤 آیدی عددی تلگرام یا <code>@username</code> گیرنده را ارسال کنید:",
    "GIFT_RECIPIENT_INVALID": "⚠️ شناسه یا یوزرنیم واردشده معتبر نیست. دوباره ارسال کنید:",
    "GIFT_REC_REGISTERED_YES": "🟢 عضو ربات (تحویل آنی)",
    "GIFT_REC_REGISTERED_NO": "🟡 هنوز ربات را استارت نکرده (تحویل خودکار در اولین ورود)",
    "GIFT_RECIPIENT_PREVIEW": (
        "👤 <b>اطلاعات گیرندهٔ کادو:</b>\n\n"
        "• نام: <b>{name}</b>\n"
        "• یوزرنیم: <code>{username}</code>\n"
        "• آیدی عددی: <code>{tg_id}</code>\n"
        "• وضعیت: {reg_status}\n\n"
        "آیا این کاربر را تایید می‌کنید؟"
    ),
    "GIFT_PROMPT_MESSAGE": "💌 در صورت تمایل یک <b>پیام تبریک یا توضیح دلخواه</b> برای گیرنده بنویسید (یا دکمه رد شدن را بزنید):",
    "GIFT_FINAL_CONFIRM": (
        "🎁 <b>تایید نهایی خرید کادو</b>\n\n"
        "• نوع هدیه: <b>{item}</b>\n"
        "• مبلغ پرداختی: <b>{amount}</b>\n"
        "• روش تحویل / گیرنده: <b>{target}</b>\n"
        "• پیام همراه: <i>{msg}</i>"
    ),
    "GIFT_CODE_ISSUED": (
        "🎉 <b>کد هدیه شما با موفقیت صادر شد!</b>\n\n"
        "🔑 کد هدیه (برای کپی لمس کنید):\n<code>{code}</code>\n\n"
        "⏳ مهلت استفاده: <b>{ttl} ساعت</b> (تا {expires_at})\n"
        "<i>💡 اگر گیرنده تا پایان مهلت از کد استفاده نکرد، از بخش «📋 کادوهای خریداری‌شده من» بدون پرداخت مجدد کد جدید تولید کنید.</i>"
    ),
    "GIFT_DIRECT_SENT_OK": "🎉 کادو (#{gift_id}) با موفقیت به گیرنده تحویل داده شد و پیام تبریک برای او ارسال گردید!",
    "GIFT_DIRECT_PENDING_OK": "✅ کادو (#{gift_id}) ثبت شد و به‌محض اینکه گیرنده ربات را استارت کند به‌طور خودکار تحویل داده می‌شود!",
    "GIFT_PROMPT_REDEEM_CODE": "🎟 لطفاً <b>کد هدیه</b> دریافتی خود را ارسال کنید:",
    "GIFT_CODE_INVALID": "❌ کد هدیه واردشده معتبر نیست.",
    "GIFT_ALREADY_REDEEMED": "⚠️ این کد هدیه قبلاً استفاده شده است.",
    "GIFT_CODE_EXPIRED_ASK_SENDER": (
        "⌛ <b>مهلت استفاده از این کد هدیه به پایان رسیده است!</b>\n\n"
        "لطفاً به ارسال‌کننده اطلاع دهید تا وارد بخش <b>«🎁 کادو و کارت هدیه ← 📋 کادوهای خریداری‌شده من»</b> شود و <b>بدون نیاز به پرداخت مجدد</b>، دکمه <b>«🔄 تولید مجدد کد»</b> را بزند و کد تازه را برایتان بفرستد."
    ),
    "GIFT_REDEEM_WALLET_OK": "🎉 کد هدیه با موفقیت اعمال شد! مبلغ <b>{amount} تومان</b> به کیف پول شما اضافه گردید.",
    "GIFT_REDEEM_PKG_OK": "🎉 کد هدیه با موفقیت فعال شد!\n📦 بسته: <b>{pkg_name}</b>\n🔗 لینک اشتراک:\n<code>{sub_url}</code>",
    "GIFT_CUSTOM_MSG_LINE": "\n💌 <b>پیام هدیه‌دهنده:</b>\n<i>{msg}</i>",
    "GIFT_RECEIVED_WALLET": (
        "🎁 <b>شما یک هدیه دریافت کردید!</b>\n\n"
        "👤 از طرف: <b>{sender}</b>\n"
        "💰 مبلغ شارژ کیف پول: <b>{amount}</b>\n"
        "👛 موجودی جدید کیف پول شما: <b>{balance}</b>{msg_block}"
    ),
    "GIFT_RECEIVED_PACKAGE": (
        "🎁 <b>شما یک بسته هدیه دریافت کردید!</b>\n\n"
        "👤 از طرف: <b>{sender}</b>\n"
        "📦 بسته: <b>{pkg_name}</b>\n"
        "🔗 لینک اشتراک:\n<code>{sub_url}</code>{msg_block}"
    ),
    "GIFT_CLAIMED_SENDER_NOTIFY": "🎉 کادوی شماره <b>#{gift_id}</b> شما با موفقیت توسط <b>{recipient}</b> دریافت و فعال شد!",
    "GIFT_NOT_FOUND": "⚠️ این کادو یافت نشد.",
    "GIFT_REGEN_NOT_ALLOWED": "⚠️ امکان تولید مجدد کد برای این کادو وجود ندارد.",
    "GIFT_REGEN_LOCKED_REDEEMED": "🔒 این کادو قبلاً توسط گیرنده استفاده شده است و امکان تولید مجدد کد ندارد.",
    "GIFT_MINE_EMPTY": "📭 شما هنوز هیچ کادویی خریداری نکرده‌اید.",
    "GIFT_MINE_LIST": "📋 <b>کادوهای خریداری‌شده من:</b>\nروی هر مورد بزنید تا جزئیات یا دکمه تولید مجدد کد را ببینید:",
    "GIFT_ST_REDEEMED": "✅ استفاده‌شده",
    "GIFT_ST_PENDING": "⏳ در انتظار ورود گیرنده به ربات",
    "GIFT_ST_EXPIRED": "⌛ منقضی (قابل تولید مجدد رایگان)",
    "GIFT_ST_ACTIVE": "🟢 فعال (در انتظار استفاده)",
    "GIFT_DETAIL_CARD": (
        "🎁 <b>جزئیات کادو #{gift_id}</b>\n\n"
        "💰 ارزش: <b>{amount}</b>\n"
        "📊 وضعیت: <b>{status}</b>{code_block}"
    ),
    "GIFT_REGEN_SUCCESS": (
        "🔄 <b>کد جدید با موفقیت (رایگان) تولید شد و کد قبلی باطل گردید!</b>\n\n"
        "🔑 کد جدید:\n<code>{code}</code>\n"
        "⏳ معتبر تا: <b>{expires_at}</b>"
    ),
    "BTN_TICKET_NEW": "📝 ارسال پیام / ثبت تیکت پشتیبانی",
    "BTN_TICKET_LIST": "📋 تیکت‌های من",
    "BTN_TICKET_REPLY": "💬 پاسخ به تیکت",
    "TICKET_PROMPT_MESSAGE": "📝 پیام، سؤال یا فایل/اسکرین‌شات خود را برای پشتیبانی ارسال کنید:",
    "TICKET_PROMPT_REPLY": "💬 پاسخ خود را برای تیکت <b>#T-{ticket_id}</b> ارسال کنید:",
    "TICKET_SUBMITTED_OK": "✅ پیام شما با شماره پیگیری <b>#T-{ticket_id}</b> برای پشتیبانی ثبت شد. پاسخ ادمین همینجا ارسال خواهد شد.",
    "TICKET_LIST_EMPTY": "📭 شما هنوز هیچ تیکتی ثبت نکرده‌اید.",
    "TICKET_LIST_HEADER": "📋 <b>تیکت‌های پشتیبانی شما:</b>\n",
    "TICKET_ADMIN_REPLY_HEADER": "👨‍💼 <b>پاسخ پشتیبانی (تیکت #T-{ticket_id}):</b>",
    "BTN_OPEN_WEBAPP": "🚀 ورود به وب‌اپ گرافیکی",
    "BTN_CUST_APPS": "📱 اپ و آموزش",
    "BTN_ONE_CLICK_APPS": "⚡ اتصال یک‌کلیکی به اپ‌ها",
    "BTN_TUTORIALS_LIST": "📚 آموزش‌های تصویری و ویدیویی",
    "BTN_APP_TG_FILE": "📎 فایل نصبی مستقیم",
    "APPS_HUB_TITLE": "📱 <b>اپلیکیشن‌ها و آموزش‌های اتصال</b>\n\nسیستم‌عامل دستگاه خود را انتخاب کنید تا آخرین نسخه برنامه‌ها و آموزش‌های تصویری را ببینید:",
    "APPS_NONE_AVAILABLE": "⚠️ اپلیکیشن فعالی برای این پلتفرم ثبت نشده است.",
    "APPS_PLATFORM_LIST": "⬇️ <b>لیست اپلیکیشن‌های {platform}</b>\n\nروی نام برنامه بزنید تا آخرین نسخه رسمی را دانلود کنید:",
    "APP_FILE_NOT_SET": "⚠️ هنوز فایل مستقیمی برای این اپلیکیشن آپلود نشده است.",
    "ONE_CLICK_CHOOSE_PLATFORM": "⚡ <b>اتصال یک‌کلیکی (خودکار)</b>\n\nسیستم‌عامل دستگاه خود را انتخاب کنید:",
    "ONE_CLICK_APP_PROMPT": "⚡ <b>اتصال یک‌کلیکی برای <code>{name}</code></b>\n\nروی اپلیکیشن مورد نظر بزنید تا اشتراک به‌صورت خودکار وارد برنامه شود (اگر برنامه نصب نیست همان صفحه لینک دانلود آخرین نسخه را نشان می‌دهد):\n\n🔗 لینک اشتراک:\n<code>{sub_url}</code>",
    "TUTORIALS_EMPTY": "📭 هنوز آموزشی ثبت نشده است.",
    "TUTORIALS_TITLE": "📚 <b>آموزش‌های تصویری و ویدیویی اتصال</b>\n\nآموزش برنامه مورد نظر را انتخاب کنید:",
    "BTN_PAY_MANUAL_CARD": "💳 کارت‌به‌کارت دستی (ارسال رسید)",
    "PROMPT_CHOOSE_PAYMENT_METHOD": "💳 <b>انتخاب روش پرداخت برای مبلغ {amount}</b>\n\nروش دلخواه خود را انتخاب کنید:",
    "GW_DISABLED": "⚠️ این درگاه پرداخت در حال حاضر غیرفعال است.",
    "GW_STARS_INV_TITLE": "شارژ کیف پول با Telegram Stars",
    "GW_STARS_INV_DESC": "شارژ آنی کیف پول به مبلغ {amount} تومان",
    "GW_SMS_CARD_INSTRUCTIONS": (
        "🤖 <b>کارت‌به‌کارت خودکار (تأیید آنی ۲۴ ساعته)</b>\n\n"
        "🧾 شناسه فاکتور: <code>{ref}</code>\n"
        "💳 شماره کارت:\n<code>{card}</code>\n"
        "👤 به نام: <b>{holder}</b>\n\n"
        "⚠️ <b>مهم — دقیقاً مبلغ زیر را واریز کنید:</b>\n"
        "💰 مبلغ دقیق قابل واریز: <b>{payable} تومان</b>\n"
        "<i>(پس از واریز، مبلغ {credit} تومان به‌طور کاملاً خودکار و بدون نیاز به ارسال رسید ظرف چند ثانیه به کیف پولتان واریز می‌شود؛ مهلت ۳۰ دقیقه)</i>"
    ),
    "GW_CRYPTO_DIRECT_INSTRUCTIONS": (
        "🔐 <b>واریز مستقیم TON / USDT (کارمزد صفر)</b>\n\n"
        "🧾 فاکتور: <code>{ref}</code>\n"
        "🏷 <b>تگ الزامی (Memo / Comment):</b>\n<code>{memo}</code>\n\n"
        "💎 <b>TON ({ton_amount} TON):</b>\n<code>{ton_wallet}</code>\n\n"
        "💵 <b>USDT TRC20 ({usdt_amount} USDT):</b>\n<code>{usdt_wallet}</code>\n\n"
        "<i>⚠️ حتماً تگ بالا را در قسمت Memo/Comment واریز TON وارد کنید، سپس دکمه بررسی تراکنش را بزنید.</i>"
    ),
    "BTN_GW_CHECK_TON": "🔄 بررسی و تأیید خودکار واریز TON",
    "BTN_GW_OPEN_PAY_LINK": "🌐 ورود به صفحه پرداخت آنلاین",
    "GW_PAY_LINK_READY": "🌐 <b>فاکتور پرداخت آنلاین آماده شد!</b>\n\n🧾 شناسه: <code>{ref}</code>\n💰 مبلغ: <b>{amount} تومان</b>\n\nروی دکمه زیر بزنید؛ پس از پرداخت موفق، کیف پول شما به‌طور خودکار شارژ خواهد شد:",
    "GW_TON_VERIFIED_OK": "✅ تراکنش TON برای فاکتور <code>{ref}</code> تأیید و کیف پول شما شارژ شد!",
    "GW_TON_NOT_FOUND_YET": "⏳ هنوز تراکنشی با این Memo روی شبکه TON ثبت نشده است. ۱ دقیقه دیگر دوباره بزنید.",
    "GW_PAYMENT_SUCCESS_USER": "🎉 <b>پرداخت آنلاین ({ref}) با موفقیت انجام شد!</b>\n\n💰 مبلغ افزوده‌شده: <b>{amount}</b>\n👛 موجودی جدید کیف پول: <b>{balance}</b>",
}

TRANSLATIONS_EN: dict[str, str] = {
    "ACCESS_DENIED": "⛔ Sorry, you do not have permission to access this feature.",
    "ADMIN_DEACTIVATED": "⚠️ Your admin account has been deactivated.",
    "WELCOME_MSG": "Hello! Welcome to the 3x-ui Management Bot.\nPlease select an option below:",
    "MAIN_MENU_TITLE": "🏠 Main Menu:",
    "ADMIN_PANEL_TITLE": "⚙️ <b>Management Panel</b>\nChoose a management action below:",
    "CUSTOMER_MENU_TITLE": "🏠 <b>Main Store Menu</b>\nPlease choose an option below:",
    "STORE_WELCOME_DEFAULT": (
        "Hello dear <b>{name}</b>! 👋\n"
        "Welcome to the VPN subscription store & management bot.\n"
        "Use the menu below to purchase or manage your services:"
    ),
    "BTN_CREATE_USER": "➕ Create User",
    "BTN_USERS_LIST": "👥 Users",
    "BTN_BILLING": "🧾 Billing",
    "BTN_ADMIN_PANEL": "⚙️ Admin Panel",
    "BTN_BACK": "🔙 Back",
    "BTN_HOME": "🏠 Menu",
    "BTN_CANCEL": "❌ Cancel",
    "BTN_CONFIRM": "✅ Confirm",
    "BTN_LANGUAGE": "🌐 Language",
    "CHOOSE_LANG_PROMPT": ("🌐 <b>Select Bot Language</b>\nChoose your preferred language below:"),
    "LANGUAGE_UPDATED": "✅ Bot language changed to <b>English</b>.",
    "CMD_DESC_START": "Start & open store menu",
    "CMD_DESC_MENU": "Show main menu",
    "CMD_DESC_LANG": "Change bot language (EN / FA / DE)",
    "CMD_DESC_CURRENCY": "Change currency (IRT / EUR / USD)",
    "CMD_DESC_ADMIN": "Open admin panel (Admins only)",
    "BTN_PREV": "◀️ Prev",
    "BTN_NEXT": "Next ▶️",
    "PAGE_COUNTER": "Page {page} of {total}",
    "BTN_CLEAR_SEARCH": "🔄 Clear Search",
    "BTN_SEARCH_USER": "🔍 Search User",
    "BTN_USER_DELETE": "🗑 Delete User",
    "BTN_USER_RESET_VOL": "🔄 Reset Traffic",
    "BTN_USER_RESET_TIME": "⏱ Reset Duration",
    "BTN_USER_CHANGE_VOL": "📦 Set Traffic",
    "BTN_USER_CHANGE_TIME": "🕒 Set Duration",
    "BTN_USER_DISABLE": "⏸ Disable",
    "BTN_USER_ENABLE": "▶️ Enable",
    "BTN_USER_RESEND": "📨 Resend Sub & Configs",
    "BTN_ADD_VOL": "➕ Add Traffic",
    "BTN_ADD_TIME": "➕ Add Days",
    "BTN_CONFIRM_CLOSE_PERIOD": "✅ Yes, Close & Archive",
    "BTN_REFRESH": "🔄 Refresh",
    "BTN_ADMINS_MGMT": "👑 Manage Admins",
    "BTN_ADD_ADMIN": "➕ Add New Admin",
    "BTN_INBOUND_MAP": "🗺 Inbound Mapping",
    "BTN_RESET_BILLING": "🗑 Close Billing Period",
    "BTN_SERVER_STATUS": "📡 Server & Panel Status",
    "BTN_BILLING_TUNNEL": "🚇 Tunnel Billing",
    "BTN_BILLING_NORMAL": "🌐 Standard Billing",
    "BTN_GET_EXCEL": "📥 Download Excel File",
    "BTN_RESET_BILLING_TUNNEL": "🗑 Close Tunnel Period",
    "BTN_RESET_BILLING_NORMAL": "🗑 Close Standard Period",
    "BTN_RESET_BILLING_BOTH": "⚠️ Close Both Periods",
    "BTN_ARCHIVED_BILLINGS": "📁 Archived Reports",
    "BTN_TRY_AGAIN": "🔄 Try Again",
    "BTN_EXCEL_DOWNLOAD": "📥 Download File",
    "BTN_CUST_BUY": "🛒 Buy Service / Plan",
    "BTN_CUST_TEST": "🧪 Get Free Trial",
    "BTN_CUST_MY_PACKAGES": "📦 My Packages",
    "BTN_CUST_WALLET": "👛 My Wallet",
    "BTN_CUST_REFERRAL": "🤝 Referrals & Rewards",
    "BTN_CUST_SUPPORT": "💬 Support",
    "BTN_WALLET_TOPUP": "💳 Top Up Wallet (Card Transfer)",
    "BTN_CHECKOUT_CONFIRM": "✅ Confirm & Pay",
    "BTN_CHECKOUT_DISCOUNT": "🎟 Choose / Enter Promo Code",
    "BTN_CHECKOUT_CHANGE_DISCOUNT": "🎟 Change Promo Code ({n})",
    "BTN_CHECKOUT_DISABLE_DISCOUNT": "🚫 Disable Discount (Save Code)",
    "BTN_DISCOUNT_MANUAL_ENTRY": "⌨️ Enter Code Manually",
    "BTN_DISCOUNT_NONE_KEEP": "🚫 Buy Without Discount (Save Codes)",
    "BTN_BACK_TO_CHECKOUT": "🔙 Back to Checkout",
    "CHECKOUT_DISCOUNT_PICKER_TITLE": "🎟 <b>Active Discount Codes for This Plan:</b>\n\nPick a code below to apply it, or choose «No Discount» to save your codes for later:",
    "CHECKOUT_DISCOUNT_PICKER_EMPTY": "🎟 You have no active discount codes matching this plan.\nYou can enter a code manually below:",
    "CHECKOUT_DISCOUNT_DISABLED_NOTE": "\nℹ️ <i>Discount disabled for this order (your codes remain saved).</i>",
    "SELECT_CATEGORY": "📦 <b>Service Packages</b>\n\nPlease choose a package category below:",
    "CATEGORY_UNASSIGNED": "📂 Other Services",
    "CHECKOUT_REGION_LINE": "🌍 Server Region: <b>{region}</b>\n",
    "CHECKOUT_SPECS_LINE": "📊 Traffic: <b>{vol}</b>  |  ⏳ Duration: <b>{dur}</b>\n",
    "NO_TIME_LIMIT": "♾ No time limit",
    "DURATION_DAYS_FMT": "{d} days",
    "WALLET_RESERVED_NOTICE": "\n🔒 <i><b>{reserved}</b> of your wallet balance is reserved for auto-renewal of <b>{services}</b>. To release it, open «My Packages» and disable Auto-Renew.</i>",
    "ERR_INSUFFICIENT_WITH_RESERVED": "⚠️ Insufficient available balance! You are short <b>{shortfall}</b>.\n\n🔒 <b>{reserved}</b> of your wallet is reserved for auto-renewal of <b>{services}</b>. To unblock it, go to «My Packages» and disable Auto-Renew for that service.",
    "BTN_AUTO_RENEW_ON": "🔄 Auto-Renew: 🟢 ON (Disable & Unblock)",
    "BTN_AUTO_RENEW_OFF": "🔄 Enable Auto-Renew",
    "AUTO_RENEW_ENABLED_OK": "✅ Auto-Renew enabled for <code>{name}</code>. <b>{amount}</b> has been reserved in your wallet for its renewal.",
    "AUTO_RENEW_DISABLED_OK": "✅ Auto-Renew disabled for <code>{name}</code>. <b>{amount}</b> has been released back to your available balance.",
    "AUTO_RENEW_EXECUTED_USER": "🔄 <b>Auto-Renewal Completed!</b>\n\nService <code>{name}</code> was automatically renewed using your reserved <b>{amount}</b>.\n📅 New Expiry: <b>{expiry}</b>",
    "AUTO_RENEW_DISABLED_ADMIN": "⚠️ Auto-Renew is currently disabled by the administrator.",
    "EXTRA_TRAFFIC_DISABLED_ERR": "⚠️ Extra traffic purchase is not enabled for this plan.",
    "BTN_BUY_EXTRA_TRAFFIC": "➕ Buy Extra Traffic",
    "PROMPT_EXTRA_TRAFFIC": "➕ <b>Buy Extra Traffic for <code>{name}</code></b>\n\n💵 Price per GB: <b>{price_per_gb}</b>\n👛 Available Balance: <b>{avail_balance}</b>\n\nHow many GB of extra traffic would you like? (e.g. <code>10</code> or <code>25</code>):",
    "EXTRA_TRAFFIC_SUCCESS": "✅ <b>Extra Traffic Added!</b>\n\nService: <code>{name}</code>\n➕ Added Volume: <b>{gb:g} GB</b>\n💵 Paid: <b>{cost}</b>\n👛 Remaining Balance: <b>{balance}</b>",
    "EXPIRY_ALERT_3D": "⏳ <b>Renewal Reminder (3 Days Left)</b>\n\nYour service <code>{name}</code> expires in <b>3 days</b>. Tap below to renew:",
    "LOW_VOL_10PCT_ALERT": "⚠️ <b>Low Traffic Alert (Under 10%)</b>\n\nYour service <code>{name}</code> has only <b>{rem}</b> left.{extra_note}",
    "LOW_VOL_1GB_ALERT": "⚠️ <b>Final 1 GB Traffic Alert</b>\n\nYour service <code>{name}</code> has less than <b>1 GB</b> ({rem}) left.{extra_note}",
    "DEPLETED_VOL_ALERT": "🔴 <b>Traffic Depleted</b>\n\nYour service <code>{name}</code> has run out of traffic.{extra_note}",
    "EXTRA_TRAFFIC_PRICE_NOTE": "\n➕ Extra traffic tariff for this plan: <b>{price}/GB</b> — tap below to top up traffic:",
    "FAIR_USE_ABUSE_ALERT": "⚠️ <b>Unusual Usage Detected</b>\n\nYour unlimited service <code>{name}</code> reached its fair-use threshold in under <b>{days} days</b>.\nPlease contact support or purchase extra traffic below.",
    "FAIR_USE_AUTO_RESET_USER": "♻️ <b>Unlimited Traffic Refreshed!</b>\n\nThe traffic counter for <code>{name}</code> has been automatically reset (expiry unchanged).",
    "FAIR_USE_REJECTED_USER": "ℹ️ The traffic reset request for <code>{name}</code> was not approved. Please contact support or purchase extra traffic.",
    "MY_PACKAGE_AUTO_RENEW_LINE": "\n🔄 Auto-Renew: <b>{state}</b>",
    "MY_PACKAGE_REGION_LINE": "\n🌍 Server Region: <b>{region}</b>",
    "BTN_MYPKG_SUB": "🔗 Get Subscription Link",
    "BTN_MYPKG_CFG": "📄 Get Config Links",
    "BTN_MYPKG_QR": "📷 Get QR Code",
    "BTN_ADM_CONFIG_TYPES": "🧩 Config Types & Plans",
    "BTN_ADM_USERS": "👥 Manage Users",
    "BTN_ADM_CREATE_USER": "➕ Create Manual User",
    "BTN_ADM_BROADCAST": "📢 Broadcast",
    "BTN_ADM_FINANCE": "🖥 Iran Servers & Finance",
    "BTN_ADM_SALES_EXCEL": "📊 Monthly Sales Excel",
    "BTN_ADM_DISCOUNTS": "🎟 Discounts & Referrals",
    "BTN_ADM_SETTINGS": "⚙️ Bot & Test Settings",
    "BTN_ADM_BILLING": "🧾 Periodic Billing & Archives",
    "BTN_TOGGLE_DEACTIVATE": "⚫ Deactivate",
    "BTN_TOGGLE_ACTIVATE": "🟢 Activate",
    "BTN_DELETE": "🗑 Delete",
    "ACTION_CANCELLED": "❌ Action cancelled.",
    "PROCESSING_PANEL": "⏳ Connecting to the panel, please wait...",
    "PANEL_COMMUNICATION_ERROR": "❌ Could not reach the 3x-ui panel!\nPlease try again shortly.",
    "INTERNAL_ERROR": "❌ An error occurred. Please try again.",
    "UNLIMITED_LABEL": "Unlimited",
    "UNLIMITED_INF": "Unlimited (∞)",
    "LIMIT_IP_USERS": "{n} concurrent devices",
    "LIMIT_IP_SHORT": " | {n} IP",
    "DAYS_UNIT": "{days}d",
    "HOURS_UNIT": "{hours}h",
    "CUSTOM_GB_BTN": "✏️ Custom Traffic ({price:,} T/GB)",
    "TEST_PKG_BTN": "🧪 Trial {name} ({vol:g} GB | {hours}h)",
    "DEFAULT_ADMIN_NAME": "Admin",
    "DEFAULT_NO_USERNAME": "No username",
    "DEFAULT_INBOUND_LABEL": "Inbound",
    "STATUS_ACTIVE": "Active",
    "STATUS_DEPLETED": "Depleted",
    "STATUS_EXPIRED": "Expired",
    "STATUS_DISABLED": "Disabled",
    "STATUS_UNHEALTHY": "Unhealthy (Removed from Panel)",
    "SECTION_TUNNEL": "Tunnel",
    "SECTION_NORMAL": "Direct / International",
    "WALLET_CARD_TEXT": (
        "👛 <b>My Wallet</b>\n\n"
        "💰 Current Balance: <b>{balance:,} Toman</b>\n\n"
        "Top up your wallet below before purchasing a plan:"
    ),
    "PROMPT_TOPUP_AMOUNT": (
        "💳 <b>Wallet Top-Up</b>\n\n"
        "Select a quick amount below or type a custom amount in <b>Toman</b> (e.g. 200000):"
    ),
    "PROMPT_SEND_RECEIPT": (
        "💳 Please transfer <b>{amount:,} Toman</b> to the bank card below:\n\n"
        "💳 Card Number: <code>{card_number}</code>\n"
        "👤 Account Holder: <b>{card_holder}</b>\n\n"
        "📸 After transferring, send a <b>receipt photo</b> or <b>transaction reference text</b> right here:"
    ),
    "RECEIPT_SUBMITTED_OK": (
        "✅ <b>Receipt (#{receipt_id}) submitted successfully!</b>\n"
        "Your receipt has been forwarded for review. Once approved, your wallet will be credited automatically."
    ),
    "NO_PAYMENT_CONFIG": "⚠️ Bank card or receipt verification channel is not configured yet. Please contact support.",
    "BUY_CHOOSE_CONFIG_TYPE": "🛒 <b>Buy Service</b>\nSelect your desired connection type:",
    "NO_ACTIVE_CONFIG_TYPES": "⚠️ No active service categories are currently available.",
    "BUY_CHOOSE_PACKAGE": "\u200e📦 <b>{ct_name} Plans:</b>\nPick a plan below or customize your traffic:",
    "PROMPT_CUSTOM_GB": (
        "\u200e✏️ <b>Custom Traffic Order ({ct_name})</b>\n\n"
        "💵 Price per GB: <b>{price_per_gb}</b>\n"
        "⏳ Duration: <b>{days} days</b>\n"
        "💡 Allowed range: <b>{min_gb:g}</b> to <b>{max_gb:g} GB</b>\n\n"
        "Enter your desired traffic in GB (e.g. 25):"
    ),
    "CHECKOUT_SUMMARY": (
        "🧾 <b>Order Checkout</b>\n\n"
        "🔹 Config Type: <b>{ct_name}</b>\n"
        "📦 Plan: <b>{pkg_label}</b>\n"
        "💵 Subtotal: <b>{gross_price:,} Toman</b>\n"
        "{discount_line}"
        "✅ Total Payable: <b>{final_price:,} Toman</b>\n"
        "👛 Wallet Balance: <b>{wallet_balance:,} Toman</b>\n\n"
        "Do you confirm this purchase?"
    ),
    "CHECKOUT_FREE_NOTICE": "\n\n🎁 <i>This gift code makes your order 100% free (0 Toman).</i>",
    "CHECKOUT_INSUFFICIENT": "\n\n⚠️ <i>Insufficient wallet balance. Please top up your wallet first.</i>",
    "FIRST_PURCHASE_TAG": "First-purchase promo",
    "DISCOUNT_TAG": "Discount ({code})",
    "DISCOUNT_APPLIED": "✅ Promo code <code>{code}</code> applied!",
    "PROMPT_DISCOUNT_CODE": "🎟 Please enter your <b>promo code</b>:",
    "INVALID_DISCOUNT_FALLBACK": "❌ Invalid promo code.",
    "PURCHASE_SUCCESS": (
        "🎉 <b>Purchase Successful!</b>\n\n"
        "📦 Service: <b>{ct_name} — {pkg_label}</b>\n"
        "💳 Paid: <b>{final_price:,} Toman</b>\n"
        "👛 Remaining Balance: <b>{new_balance:,} Toman</b>\n\n"
        "🔗 <b>Subscription Link:</b>\n"
        "<code>{sub_url}</code>"
    ),
    "MY_PACKAGES_EMPTY": '📦 You have no active packages yet.\nUse "🛒 Buy Service" to get started.',
    "MY_PACKAGES_LIST": "📦 <b>My Packages</b>\nSelect a subscription to view usage, remaining days, and config links:",
    "MY_PACKAGE_DETAIL": (
        "📦 <b>Service Details: {name}</b> {status_emoji}\n\n"
        "🔹 Type: <b>{ct_name}</b>\n"
        "📊 Status: <b>{status_fa}</b>\n"
        "📦 Remaining Traffic: <b>{remaining_vol}</b>\n"
        "📈 Used: <b>{used_vol}</b>\n"
        "{progress_section}"
        "⏳ Remaining Time: <b>{remaining_time}</b>\n"
        "📅 Expires At: <b>{expiry_date}</b>\n"
        "👥 IP Limit: <b>{limit_ip}</b>"
    ),
    "TEST_CHOOSE_TYPE": "🧪 <b>Free Trial Account</b>\nChoose the config type you want to test:",
    "NO_TEST_TYPES_AVAILABLE": "⚠️ Free trials are currently disabled for all categories.",
    "TEST_CREATED_SUCCESS": (
        "🧪 <b>Your Trial Account Is Ready!</b>\n\n"
        "🔹 Type: <b>{ct_name}</b>\n"
        "📦 Traffic: <b>{vol_gb:g} GB</b>\n"
        "⏳ Duration: <b>{hours} hours</b>\n\n"
        "🔗 <b>Trial Subscription Link:</b>\n"
        "<code>{sub_url}</code>"
    ),
    "REFERRAL_INFO": (
        "🤝 <b>Referral Program & Rewards</b>\n\n"
        "👥 Total Invited Users: <b>{total_invited}</b>\n"
        "🛒 Invited Buyers: <b>{purchased_invited}</b>\n"
        "{milestone_section}\n\n"
        "🔗 <b>Your Personal Invite Link:</b>\n"
        "<code>{ref_link}</code>\n\n"
        "Share this link with friends to earn promo rewards!"
    ),
    "SUPPORT_INFO": "💬 <b>Support & Admin Contact:</b>\n\n{contacts}",
    "UNBLOCKED_ONLY_NOTICE": "⛔ Your access to the bot has been restricted by administration.",
    "ANTI_SPAM_TRIGGERED": (
        "🛡 Too many requests sent in a short time.\n"
        "Please wait {seconds} seconds before trying again."
    ),
    "PKG_UNAVAILABLE": "⚠️ Package is not available.",
    "SECTION_INACTIVE": "⚠️ Category not found or inactive.",
    "CUSTOM_GB_DISABLED": "⚠️ Custom traffic purchase is disabled here.",
    "VOLUME_RANGE_ERR": "⚠️ Please enter a number between {min_gb:g} and {max_gb:g}.",
    "INVALID_NUMBER_POSITIVE": "⚠️ Please enter a valid positive number (e.g. 15 or 25.5).",
    "SERVICE_NOT_FOUND": "⚠️ Service not found.",
    "NO_CONFIGS_FOUND": "⚠️ No configs found.",
    "SUB_LINK_HEADER": "🔗 <b>Subscription Link:</b>\n<code>{sub_url}</code>",
    "CONFIGS_LIST_HEADER": "📄 <b>Config Links:</b>\n\n{formatted}",
    "SEPARATE_CONFIGS_HEADER": "📄 <b>Individual Configs:</b>\n\n{formatted}",
    "QR_SERVICE_CAPTION": "📷 QR Code for <code>{name}</code>",
    "SCAN_QR_CAPTION": "📷 Scan QR code for your subscription link",
    "NEXT_TEST_AVAILABLE": "\n\n📅 Next available at: <b>{date}</b>",
    "REFERRAL_REWARD_ROW": "🎁 Reward every <b>{threshold} {mode}</b>: <b>{reward}</b> personal promo code\n📊 Current progress: <b>{progress} / {threshold}</b>",
    "REFERRAL_LOCK_NOTE": "\n🔒 <i>You currently hold an unused reward code; redeem it first to unlock the next milestone counter.</i>",
    "REFERRAL_DISABLED": "ℹ️ The referral reward program is currently inactive.",
    "REFERRAL_MODE_SIGNUP": "signups",
    "REFERRAL_MODE_PURCHASE": "first purchases",
    "DEFAULT_SUPPORT_CONTACT": "⚠️ Support admin contact has not been configured yet.",
    "SUPPORT_NOT_CONFIGURED": "⚠️ Support admin contact has not been configured yet.",
    "DC_ERR_PACKAGES_ONLY": "⚠️ This code is only valid for specific packages: {packages}.",
    "FORCE_JOIN_PROMPT": "📢 <b>Required Membership</b>\n\nPlease join the channel(s)/group(s) below first, then tap «✅ Verify Membership»:",
    "BTN_FORCE_JOIN_CHECK": "✅ I Joined (Verify)",
    "FORCE_JOIN_STILL_MISSING": "⚠️ You haven't joined all required channels/groups yet.",
    "FORCE_JOIN_OK": "✅ Membership verified! Welcome.",
    "INVALID_TOPUP_AMOUNT": "⚠️ Please enter a valid amount of at least 1,000 Toman (e.g. 150000).",
    "INVALID_RECEIPT_INPUT": "⚠️ Please send a receipt photo or transaction text reference.",
    "RECEIPT_APPROVED_USER": "✅ <b>Your payment receipt (#{receipt_id}) was approved!</b>\n\n💰 Credited: <b>{amount:,} Toman</b>\n👛 New Wallet Balance: <b>{balance:,} Toman</b>",
    "RECEIPT_REJECTED_USER": "❌ <b>Your payment receipt (#{receipt_id}) was rejected.</b>\n💰 Amount: {amount:,} Toman\n📝 Reason: {reason}\n\nPlease double-check and resend or contact support.",
    "EXPIRY_ALERT_2D": "\u200e⏳ <b>Renewal Reminder (2 Days Left)!</b>\n\nLess than <b>2 days</b> remain on your service <code>{name}</code>.\nTap below to renew now — both your duration and traffic will be freshly reset.",
    "LOW_TIME_ALERT": "\u200e⏳ <b>Renewal Reminder (1 Day Left)!</b>\n\nLess than <b>24 hours</b> remain on your service <code>{name}</code>.\nRenew now using the button below so your duration and traffic reset without interruption.",
    "EXPIRY_ALERT_1H": "\u200e🚨 <b>Urgent Expiry Warning (Less Than 1 Hour Left)!</b>\n\nLess than <b>1 hour</b> remains on your service <code>{name}</code>!\nTap Renew below right now to reset your time and traffic immediately.",
    "BTN_MYPKG_RENEW": "🔄 Renew Service",
    "RENEW_NOT_ELIGIBLE_TEST": "⚠️ Trial accounts cannot be renewed.",
    "RENEW_TOO_EARLY": "⚠️ Renewal is only available when 2 days (48 hours) or less remain on your service.",
    "RENEW_NO_PRICING": "⚠️ Renewal pricing is not available for this service. Please buy a new plan.",
    "RENEW_SUCCESS": (
        "\u200e🎉 <b>Service Renewed Successfully!</b>\n\n"
        "🔹 Service: <code>{name}</code>\n"
        "📦 Plan: <b>{ct_name} — {pkg_label}</b>\n"
        "🔄 Status: <b>Duration & traffic have been reset</b>\n"
        "📅 New Expiry: <b>{expiry_date}</b>\n"
        "💳 Paid: <b>{final_display}</b>\n"
        "👛 Remaining Balance: <b>{balance_display}</b>"
    ),
    "DIRECT_RENEW_AUTO_DONE": "🎉 Payment approved! Your service was renewed automatically (time & traffic reset).",
    "LOW_VOL_ALERT": "📦 <b>Low Traffic Warning!</b>\n\nLess than <b>1 GB</b> remains on your service <code>{name}</code> (remaining: <b>{rem}</b>).\nPlease renew or get a new plan soon.",
    "DC_ERR_INVALID": "❌ Promo code is invalid or inactive.",
    "DC_ERR_OWNER_ONLY": "⛔ This promo code is personal and can only be used by its owner.",
    "DC_ERR_NOT_STARTED": "⏳ This promo code is not active yet.",
    "DC_ERR_EXPIRED": "⌛ This promo code has expired.",
    "DC_ERR_MAX_USES": "⚠️ This promo code has reached its usage limit.",
    "DC_ERR_FIRST_ONLY": "⚠️ This promo code is valid for first-time purchases only.",
    "DC_ERR_ALREADY_USED": "⚠️ You have already used this promo code.",
    "DC_ERR_CONFIG_TYPE_ONLY": "⚠️ This promo code is only valid for «{ct_name}».",
    "DC_ERR_MIN_PURCHASE": "⚠️ Minimum order required for this code is {amount} Toman.",
    "DC_ERR_NO_CUSTOMER": "❌ Customer account not found.",
    "DC_FREE_LABEL": "1 Free Purchase",
    "DC_PERCENT_LABEL": "{value}% Off",
    "DC_FIXED_LABEL": "{amount} Toman Off",
    "DC_CT_SCOPE_SUFFIX": "{base} (For «{ct_name}» only)",
    "DC_NOTIFY_REASON_REF": "🎉 Congratulations! For reaching your referral milestone",
    "DC_NOTIFY_REASON_GIFT": "🎁 A personal gift/promo code",
    "DC_NOTIFY_REASON_CAMPAIGN": "🎉 Congratulations! For campaign «{name}», a reward code",
    "DC_ALLOWED_PKGS_LINE": "\n📦 Eligible packages: <b>{packages}</b>",
    "CAMP_SECTION_HEADER": "\n\n🎯 <b>Active Campaigns & Reward Events:</b>",
    "CAMP_CLAIM_BTN": "🎁 Claim Reward: {name}",
    "CAMP_CHECK_REF_BTN": "🔍 Check Channel Invites: {name}",
    "CAMP_REF_PROGRESS_ALERT": "📊 Progress in «{name}»: {progress} / {threshold}",
    "BTN_CURRENCY": "💱 Currency ({curr})",
    "CHOOSE_CURRENCY_PROMPT": "💱 <b>Select Display Currency</b>\nChoose your preferred currency below:",
    "CURRENCY_UPDATED": "✅ Currency changed to <b>{label}</b>.",
    "BTN_DIRECT_PAY": "💳 Pay Directly ({amount})",
    "PROMPT_DIRECT_PAY_RECEIPT": (
        "\u200e💳 <b>Direct Order Payment</b>\n\n"
        "📦 Order: <b>{order_label}</b>\n"
        "💰 Amount Due: <b>{amount_display}</b>{toman_equiv}\n\n"
        "💳 Card / Account: <code>{card_number}</code>\n"
        "👤 Account Holder: <b>{card_holder}</b>\n\n"
        "📸 After transferring, send your <b>receipt photo</b> or <b>reference text</b> right here. Once approved, your service activates automatically:"
    ),
    "WALLET_CARD_CUSTOM": (
        "\u200e👛 <b>My Wallet</b>\n\n"
        "💰 Current Balance: <b>{balance_display}</b>\n"
        "💱 Currency: <b>{currency_label}</b>\n\n"
        "Top up any custom amount or change your display currency below:"
    ),
    "PROMPT_TOPUP_CUSTOM_CURR": (
        "\u200e💳 <b>Wallet Top-Up ({currency_label})</b>\n\n"
        "Pick a preset amount or type your own <b>custom amount</b> ({example}):"
    ),
    "PROMPT_SEND_RECEIPT_CURR": (
        "\u200e💳 Please transfer <b>{amount_display}</b>{toman_equiv} to:\n\n"
        "💳 Card / Account: <code>{card_number}</code>\n"
        "👤 Account Holder: <b>{card_holder}</b>\n\n"
        "📸 Then send your <b>receipt photo</b> or <b>transaction text</b> right here:"
    ),
    "INVALID_TOPUP_CURR": "⚠️ Please enter a valid amount ({example}).",
    "RECEIPT_ADMIN_MSG_TO_USER": "\u200e💬 <b>Admin Message Regarding Receipt #{receipt_id}:</b>\n\n{text}",
    "BTN_USER_REPLY_RECEIPT": "↩️ Reply to Admin (1x)",
    "PROMPT_USER_RECEIPT_REPLY": "\u200e✏️ Send your reply for receipt <b>#{receipt_id}</b> (text or photo — one reply allowed until admin responds again):",
    "USER_RECEIPT_REPLY_SENT": "✅ Your reply for receipt <b>#{receipt_id}</b> was sent to the admin.",
    "USER_RECEIPT_REPLY_USED": "⚠️ You already replied to this message. Please wait for the admin to respond again.",
    "RECEIPT_PRICE_ADJUSTED_USER": (
        "\u200e✅ <b>Your receipt (#{receipt_id}) was approved with an adjusted amount!</b>\n\n"
        "💰 Credited to Wallet: <b>{amount_display}</b>\n"
        "👛 New Wallet Balance: <b>{balance_display}</b>"
    ),
    "DIRECT_ORDER_AUTO_DELIVERED": "🎉 Payment approved! Your service has been activated automatically.",
    "DIRECT_ORDER_CREDITED_MANUAL": "✅ Credited to your wallet, but auto-provisioning hit an error ({err}). Your funds are safe in your wallet — you can confirm your order again.",
    "CHECKOUT_SUMMARY_CURR": (
        "\u200e🧾 <b>Order Checkout</b>\n\n"
        "🔹 Config Type: <b>{ct_name}</b>\n"
        "📦 Plan: <b>{pkg_label}</b>\n"
        "💵 Subtotal: <b>{gross_display}</b>\n"
        "{discount_line}"
        "✅ Total Payable: <b>{final_display}</b>\n"
        "👛 Wallet Balance: <b>{wallet_display}</b>{shortfall_line}\n\n"
        "{action_hint}"
    ),
    "CHECKOUT_HINT_WALLET": "Do you confirm paying from your wallet?",
    "CHECKOUT_HINT_DIRECT": "Wallet balance is insufficient — you can pay the remaining amount directly and send your receipt:",
    "CHECKOUT_SHORTFALL_LINE": "\n💳 Amount to Transfer: <b>{shortfall_display}</b>",
    "DC_NOTIFY_MSG": "{reason} has been issued to your account:\n\n🎟 Promo Code: <code>{code}</code>\n💰 Benefit: <b>{label}</b>\n\nThis code is valid exclusively on your account.",
    "DC_NOTIFY_LOCK_NOTE": "\n💡 Note: Your next referral milestone reward unlocks after you redeem this code.",
    "PROMOS_HEADER": "🎁 <b>Active Promotions & Offers:</b>\n",
    "PROMO_FIRST_PURCHASE": "🎊 Auto First-Purchase Promo: <b>{val}</b>",
    "PROMO_CODE_LINE": "🎟 Code <code>{code}</code> — <b>{val}</b>{tag}",
    "PROMO_PERSONAL_TAG": " (Exclusive to you)",
    "PROMO_REFERRAL_LINE": "🤝 Referral Offer: Get <b>{reward}</b> for every <b>{threshold} {mode}</b>!",
    "ERR_START_FIRST": "❌ Please send /start first.",
    "ERR_CONFIG_TYPE_INACTIVE": "⚠️ Config category not found or inactive.",
    "ERR_PACKAGE_NOT_FOUND": "⚠️ Selected package is unavailable.",
    "ERR_CUSTOM_GB_DISABLED": "⚠️ Custom traffic purchase is disabled for this category.",
    "ERR_INVALID_VOLUME_RANGE": "⚠️ Requested traffic must be between {min_gb:g} and {max_gb:g} GB.",
    "ERR_NO_INBOUNDS": "⚠️ No panel inbounds are linked to this category yet.",
    "ERR_NO_VALID_INBOUNDS": "⚠️ Linked inbounds were not found on the 3x-ui panel.",
    "ERR_INVALID_DISCOUNT": "Promo code is not valid.",
    "ERR_INSUFFICIENT_BALANCE": "⚠️ Insufficient wallet balance!\n💳 Payable: <b>{final_price:,} Toman</b>\n👛 Current Balance: <b>{balance:,} Toman</b>",
    "ERR_INSUFFICIENT_BALANCE_SHORT": "⚠️ Insufficient wallet balance.",
    "ERR_TEST_DISABLED": "⚠️ Free trials are disabled for this category.",
    "ERR_TEST_LIMIT": "⚠️ You have already claimed your free trial and the cooldown period has not elapsed.",
    "ERR_NO_TEST_INBOUNDS": "⚠️ No trial inbounds configured for this category.",
    "ERR_NO_VALID_TEST_INBOUNDS": "⚠️ Configured trial inbounds were not found on the panel.",
    "SERVER_STATUS_CARD": (
        "📡 <b>Server Resources & Panel Health:</b>\n\n"
        "🖥 <b>Bot Host Server:</b>\n"
        "🔹 CPU Usage: <b>{host_cpu_percent}%</b> ({host_cpu_cores} cores)\n"
        "🔹 Memory (RAM): <b>{host_ram_used} / {host_ram_total}</b> (<b>{host_ram_percent}%</b>)\n"
        "🔹 Disk Usage: <b>{host_disk_used} / {host_disk_total}</b> (<b>{host_disk_percent}%</b>)\n"
        "🔹 Bot Process RAM: <b>{bot_ram_mb} MB</b>\n"
        "🔹 Host Uptime: <b>{host_uptime}</b>\n\n"
        "🌐 <b>Remote 3x-ui Panel:</b>\n"
        "🔹 Panel Version: <b>{panel_version}</b>\n"
        "🔹 Xray Version: <b>{xray_version}</b>\n"
        "🔹 Connection: <b>{conn_status}</b>\n"
        "🔹 Panel CPU: <b>{cpu_percent}%</b>\n"
        "🔹 Panel RAM: <b>{mem_used} / {mem_total}</b>\n"
        "🔹 Total Inbounds: <b>{inbounds_count} inbounds</b>\n"
        "🔹 Last Sync: <b>{last_sync}</b>"
    ),
    "PANEL_ONLINE": "🟢 Online & Connected",
    "PANEL_OFFLINE": "🔴 Offline or Unreachable",
    "ADMINS_LIST_TITLE": "👥 <b>Bot Admins</b>\nAdd, toggle, or remove admins below:",
    "ADMIN_ADDED_SUCCESS": "✅ User <code>{id}</code> added as an admin.",
    "CANNOT_REMOVE_SUPER": "⛔ Cannot modify or remove the Super Admin.",
    "ADMIN_STATUS_CHANGED": "✅ Admin status updated.",
    "ADMIN_DELETED_SUCCESS": "🗑 Admin removed and users transferred to Super Admin.",
    "BILLING_TITLE": "🧾 <b>Billing Section</b>\nChoose connection category:",
    "BILLING_SUMMARY_CHAT": (
        "🧾 <b>Active Billing Period ({section_fa})</b>\n\n"
        "👥 Users: <b>{users_count}</b>\n"
        "📦 Total Allocated: <b>{total_allocated_gb} GB</b>\n"
        "📈 Total Used: <b>{total_used_gb} GB</b>\n"
        "📅 Period Started: <b>{started_at}</b>"
    ),
    "RESET_BILLING_CHOOSE_SECTION": "⚠️ <b>Close & Archive Billing Period</b>\nChoose which period to close and reset:",
    "SESSION_EXPIRED": "⚠️ Your session expired. Please start again.",
    "BTN_RESET_LINK": "🔐 Reset Link / UUID",
    "BTN_CONFIRM_LINK_RESET": "✅ Yes, revoke old link & issue new one",
    "LINK_RESET_CONFIRM_WARN": (
        "🔐 <b>Revoke Subscription Link & Rotate UUID</b>\n\n"
        "⚠️ Confirming this action will:\n"
        "• <b>Immediately invalidate</b> the old subscription link and configs.\n"
        "• Issue a brand-new UUID and subscription link.\n"
        "• <b>Preserve your remaining traffic and expiry date unchanged.</b>\n\n"
        "Proceed?"
    ),
    "LINK_RESET_DISABLED": "⚠️ Subscription link reset is currently disabled.",
    "LINK_RESET_NOT_ELIGIBLE": "⚠️ This service is not eligible for link reset.",
    "LINK_RESET_COOLDOWN": "⏳ You recently reset this link. Please try again in {minutes} minute(s).",
    "LINK_RESET_SUCCESS": (
        "🔐 <b>Link & UUID rotated for <code>{name}</code>!</b>\n\n"
        "Your old link has been revoked. New subscription URL:\n<code>{sub_url}</code>"
    ),
    "BTN_GIFT_HUB": "🎁 Gifts & Vouchers",
    "BTN_GIFT_BUY": "🎁 Buy a Gift",
    "BTN_GIFT_REDEEM": "🎟 Redeem Gift Code",
    "BTN_GIFT_MINE": "📋 My Purchased Gifts",
    "BTN_GIFT_TYPE_WALLET": "👛 Wallet Balance Gift",
    "BTN_GIFT_TYPE_PACKAGE": "📦 VPN Package Gift",
    "BTN_GIFT_MODE_DIRECT": "👤 Send Directly by Telegram ID / Username",
    "BTN_GIFT_MODE_CODE": "🎟 Generate Timed Gift Code ({ttl}h)",
    "BTN_GIFT_SKIP_MSG": "⏭ Continue Without Message",
    "BTN_GIFT_CONFIRM_REC": "✅ Confirm Recipient",
    "BTN_GIFT_CHANGE_REC": "✏️ Change Recipient",
    "BTN_GIFT_PAY_NOW": "💳 Pay from Wallet & Issue Gift",
    "BTN_GIFT_REGEN_CODE": "🔄 Regenerate Code (Free)",
    "GIFT_FEATURE_DISABLED": "⚠️ Gift & voucher system is currently disabled.",
    "GIFT_DIRECT_DISABLED": "⚠️ Direct gift delivery is currently disabled.",
    "GIFT_CODE_DISABLED": "⚠️ Gift codes are currently disabled.",
    "GIFT_SELF_NOT_ALLOWED": "⚠️ You cannot send a direct gift to yourself.",
    "GIFT_MENU_TITLE": (
        "🎁 <b>Gifts & Vouchers</b>\n\n"
        "Send wallet credit or VPN packages to friends (directly by Telegram ID or via a timed {ttl}h code), or redeem a gift code:"
    ),
    "GIFT_CHOOSE_TYPE": "🎁 <b>Choose gift type:</b>",
    "GIFT_PROMPT_WALLET_AMT": "💵 Choose or type the wallet credit amount to gift:",
    "GIFT_CHOOSE_CT": "🔹 Choose the Config Type for the gifted package:",
    "GIFT_CHOOSE_PKG": "📦 Choose the package to gift:",
    "GIFT_CHOOSE_DELIVERY_MODE": (
        "📮 <b>Choose delivery method:</b>\n\n"
        "• <b>Direct Send:</b> Enter recipient ID/@username, verify profile, and deliver directly.\n"
        "• <b>Timed Gift Code:</b> Generates a long secure code valid for <b>{ttl}h</b> (if unused after expiry, you can regenerate a fresh code for free)."
    ),
    "GIFT_PROMPT_RECIPIENT": "👤 Send the recipient's Telegram numeric ID or <code>@username</code>:",
    "GIFT_RECIPIENT_INVALID": "⚠️ Invalid Telegram ID or username. Please try again:",
    "GIFT_REC_REGISTERED_YES": "🟢 Bot user (instant delivery)",
    "GIFT_REC_REGISTERED_NO": "🟡 Not started bot yet (auto-delivered on first /start)",
    "GIFT_RECIPIENT_PREVIEW": (
        "👤 <b>Recipient Details:</b>\n\n"
        "• Name: <b>{name}</b>\n"
        "• Username: <code>{username}</code>\n"
        "• Telegram ID: <code>{tg_id}</code>\n"
        "• Status: {reg_status}\n\n"
        "Confirm this recipient?"
    ),
    "GIFT_PROMPT_MESSAGE": "💌 Optionally type a <b>personal gift message</b> for the recipient (or skip):",
    "GIFT_FINAL_CONFIRM": (
        "🎁 <b>Confirm Gift Purchase</b>\n\n"
        "• Item: <b>{item}</b>\n"
        "• Total: <b>{amount}</b>\n"
        "• Delivery: <b>{target}</b>\n"
        "• Message: <i>{msg}</i>"
    ),
    "GIFT_CODE_ISSUED": (
        "🎉 <b>Your gift code is ready!</b>\n\n"
        "🔑 Gift Code (tap to copy):\n<code>{code}</code>\n\n"
        "⏳ Valid for: <b>{ttl} hours</b> (until {expires_at})\n"
        "<i>💡 If unused after expiry, regenerate a new code for free from «My Purchased Gifts».</i>"
    ),
    "GIFT_DIRECT_SENT_OK": "🎉 Gift (#{gift_id}) has been delivered and the recipient was notified!",
    "GIFT_DIRECT_PENDING_OK": "✅ Gift (#{gift_id}) saved! It will be delivered automatically when the recipient starts the bot.",
    "GIFT_PROMPT_REDEEM_CODE": "🎟 Please enter your <b>Gift Code</b>:",
    "GIFT_CODE_INVALID": "❌ Invalid gift code.",
    "GIFT_ALREADY_REDEEMED": "⚠️ This gift code has already been redeemed.",
    "GIFT_CODE_EXPIRED_ASK_SENDER": (
        "⌛ <b>This gift code has expired!</b>\n\n"
        "Please ask the sender to open <b>«Gifts & Vouchers → My Purchased Gifts»</b> and tap <b>«Regenerate Code»</b> (no extra payment required) to send you a fresh code."
    ),
    "GIFT_REDEEM_WALLET_OK": "🎉 Gift code redeemed! <b>{amount} Toman</b> added to your wallet.",
    "GIFT_REDEEM_PKG_OK": "🎉 Gift package activated!\n📦 Plan: <b>{pkg_name}</b>\n🔗 Sub URL:\n<code>{sub_url}</code>",
    "GIFT_CUSTOM_MSG_LINE": "\n💌 <b>Sender Message:</b>\n<i>{msg}</i>",
    "GIFT_RECEIVED_WALLET": (
        "🎁 <b>You received a gift!</b>\n\n"
        "👤 From: <b>{sender}</b>\n"
        "💰 Wallet Credit: <b>{amount}</b>\n"
        "👛 New Balance: <b>{balance}</b>{msg_block}"
    ),
    "GIFT_RECEIVED_PACKAGE": (
        "🎁 <b>You received a gifted VPN package!</b>\n\n"
        "👤 From: <b>{sender}</b>\n"
        "📦 Plan: <b>{pkg_name}</b>\n"
        "🔗 Sub URL:\n<code>{sub_url}</code>{msg_block}"
    ),
    "GIFT_CLAIMED_SENDER_NOTIFY": "🎉 Your gift <b>#{gift_id}</b> was redeemed by <b>{recipient}</b>!",
    "GIFT_NOT_FOUND": "⚠️ Gift not found.",
    "GIFT_REGEN_NOT_ALLOWED": "⚠️ Code regeneration is not available for this gift.",
    "GIFT_REGEN_LOCKED_REDEEMED": "🔒 This gift was already redeemed and cannot be regenerated.",
    "GIFT_MINE_EMPTY": "📭 You have not purchased any gifts yet.",
    "GIFT_MINE_LIST": "📋 <b>My Purchased Gifts:</b>\nSelect a gift to inspect or regenerate its code:",
    "GIFT_ST_REDEEMED": "✅ Redeemed",
    "GIFT_ST_PENDING": "⏳ Waiting for recipient to start bot",
    "GIFT_ST_EXPIRED": "⌛ Expired (free regeneration available)",
    "GIFT_ST_ACTIVE": "🟢 Active (unused)",
    "GIFT_DETAIL_CARD": (
        "🎁 <b>Gift #{gift_id}</b>\n\n"
        "💰 Value: <b>{amount}</b>\n"
        "📊 Status: <b>{status}</b>{code_block}"
    ),
    "GIFT_REGEN_SUCCESS": (
        "🔄 <b>Fresh gift code generated for free! Previous code is now invalid.</b>\n\n"
        "🔑 New Code:\n<code>{code}</code>\n"
        "⏳ Valid until: <b>{expires_at}</b>"
    ),
    "BTN_TICKET_NEW": "📝 Open Support Ticket",
    "BTN_TICKET_LIST": "📋 My Tickets",
    "BTN_TICKET_REPLY": "💬 Reply to Ticket",
    "TICKET_PROMPT_MESSAGE": "📝 Send your support message, question, or screenshot:",
    "TICKET_PROMPT_REPLY": "💬 Send your reply for ticket <b>#T-{ticket_id}</b>:",
    "TICKET_SUBMITTED_OK": "✅ Your ticket <b>#T-{ticket_id}</b> has been sent to support. You will receive the admin's reply right here.",
    "TICKET_LIST_EMPTY": "📭 You have no support tickets yet.",
    "TICKET_LIST_HEADER": "📋 <b>Your Support Tickets:</b>\n",
    "TICKET_ADMIN_REPLY_HEADER": "👨‍💼 <b>Support Reply (Ticket #T-{ticket_id}):</b>",
    "BTN_OPEN_WEBAPP": "🚀 Open Web App",
    "BTN_CUST_APPS": "📱 Apps & Guides",
    "BTN_ONE_CLICK_APPS": "⚡ 1-Click App Import",
    "BTN_TUTORIALS_LIST": "📚 Video & Visual Guides",
    "BTN_APP_TG_FILE": "📎 Direct File",
    "APPS_HUB_TITLE": "📱 <b>VPN Apps & Connection Guides</b>\n\nSelect your device platform to download the latest apps or view setup guides:",
    "APPS_NONE_AVAILABLE": "⚠️ No active apps configured for this platform.",
    "APPS_PLATFORM_LIST": "⬇️ <b>{platform} Applications</b>\n\nTap any app to download the latest official release:",
    "APP_FILE_NOT_SET": "⚠️ No direct installer file attached for this app yet.",
    "ONE_CLICK_CHOOSE_PLATFORM": "⚡ <b>1-Click Auto Import</b>\n\nSelect your device platform:",
    "ONE_CLICK_APP_PROMPT": "⚡ <b>1-Click Import for <code>{name}</code></b>\n\nTap your app to import automatically (if not installed, the page offers the latest download link):\n\n🔗 Subscription URL:\n<code>{sub_url}</code>",
    "TUTORIALS_EMPTY": "📭 No tutorials published yet.",
    "TUTORIALS_TITLE": "📚 <b>Video & Step-by-Step Guides</b>\n\nSelect a tutorial below:",
    "BTN_PAY_MANUAL_CARD": "💳 Card-to-Card (Send Receipt)",
    "PROMPT_CHOOSE_PAYMENT_METHOD": "💳 <b>Choose Payment Method for {amount}</b>\n\nSelect your preferred payment option:",
    "GW_DISABLED": "⚠️ This payment gateway is currently disabled.",
    "GW_STARS_INV_TITLE": "Wallet Top-Up via Telegram Stars",
    "GW_STARS_INV_DESC": "Instant wallet credit of {amount} Toman",
    "GW_SMS_CARD_INSTRUCTIONS": (
        "🤖 <b>Auto-SMS Card-to-Card (Instant 24/7)</b>\n\n"
        "🧾 Invoice: <code>{ref}</code>\n"
        "💳 Card Number:\n<code>{card}</code>\n"
        "👤 Holder: <b>{holder}</b>\n\n"
        "⚠️ <b>Transfer the EXACT amount below:</b>\n"
        "💰 Exact Payable Amount: <b>{payable} Toman</b>\n"
        "<i>(Once transferred, {credit} Toman is credited automatically within seconds; valid 30 min)</i>"
    ),
    "GW_CRYPTO_DIRECT_INSTRUCTIONS": (
        "🔐 <b>Direct TON / USDT Deposit (Zero Fee)</b>\n\n"
        "🧾 Invoice: <code>{ref}</code>\n"
        "🏷 <b>Required Memo / Comment Tag:</b>\n<code>{memo}</code>\n\n"
        "💎 <b>TON ({ton_amount} TON):</b>\n<code>{ton_wallet}</code>\n\n"
        "💵 <b>USDT TRC20 ({usdt_amount} USDT):</b>\n<code>{usdt_wallet}</code>\n\n"
        "<i>⚠️ Include the exact Memo Tag above in your TON transfer, then tap Check Transaction.</i>"
    ),
    "BTN_GW_CHECK_TON": "🔄 Verify TON Deposit Now",
    "BTN_GW_OPEN_PAY_LINK": "🌐 Open Payment Checkout",
    "GW_PAY_LINK_READY": "🌐 <b>Online Payment Ready!</b>\n\n🧾 Invoice: <code>{ref}</code>\n💰 Amount: <b>{amount} Toman</b>\n\nTap below to pay; your wallet will be credited automatically upon confirmation:",
    "GW_TON_VERIFIED_OK": "✅ TON deposit for <code>{ref}</code> verified and credited to your wallet!",
    "GW_TON_NOT_FOUND_YET": "⏳ Transaction not detected on TON blockchain yet. Please retry in 1 minute.",
    "GW_PAYMENT_SUCCESS_USER": "🎉 <b>Online payment ({ref}) confirmed!</b>\n\n💰 Credited: <b>{amount}</b>\n👛 New Balance: <b>{balance}</b>",
}

TRANSLATIONS_DE: dict[str, str] = {
    "ACCESS_DENIED": "⛔ Sie haben leider keine Berechtigung für diese Funktion.",
    "ADMIN_DEACTIVATED": "⚠️ Ihr Admin-Konto wurde deaktiviert.",
    "WELCOME_MSG": "Hallo! Willkommen beim 3x-ui Verwaltungsbot.\nBitte wählen Sie eine Option:",
    "MAIN_MENU_TITLE": "🏠 Hauptmenü:",
    "ADMIN_PANEL_TITLE": "⚙️ <b>Verwaltungsbereich</b>\nBitte wählen Sie eine Aktion:",
    "CUSTOMER_MENU_TITLE": "🏠 <b>Hauptmenü</b>\nBitte wählen Sie eine Option:",
    "STORE_WELCOME_DEFAULT": (
        "Hallo <b>{name}</b>! 👋\n"
        "Willkommen im VPN-Shop und Verwaltungsbot.\n"
        "Über das Menü unten können Sie Tarife kaufen oder verwalten:"
    ),
    "BTN_CREATE_USER": "➕ Nutzer erstellen",
    "BTN_USERS_LIST": "👥 Nutzerliste",
    "BTN_BILLING": "🧾 Abrechnung",
    "BTN_ADMIN_PANEL": "⚙️ Admin-Bereich",
    "BTN_BACK": "🔙 Zurück",
    "BTN_HOME": "🏠 Menü",
    "BTN_CANCEL": "❌ Abbrechen",
    "BTN_CONFIRM": "✅ Bestätigen",
    "BTN_LANGUAGE": "🌐 Sprache",
    "CHOOSE_LANG_PROMPT": ("🌐 <b>Bot-Sprache wählen</b>\nWählen Sie Ihre gewünschte Sprache:"),
    "LANGUAGE_UPDATED": "✅ Die Bot-Sprache wurde auf <b>Deutsch</b> geändert.",
    "CMD_DESC_START": "Starten & Shop-Menü öffnen",
    "CMD_DESC_MENU": "Hauptmenü anzeigen",
    "CMD_DESC_LANG": "Sprache ändern (DE / EN / FA)",
    "CMD_DESC_CURRENCY": "Währung wählen (EUR / USD / IRT)",
    "CMD_DESC_ADMIN": "Admin-Bereich öffnen",
    "BTN_PREV": "◀️ Zurück",
    "BTN_NEXT": "Weiter ▶️",
    "PAGE_COUNTER": "Seite {page} von {total}",
    "BTN_CLEAR_SEARCH": "🔄 Suche zurücksetzen",
    "BTN_SEARCH_USER": "🔍 Nutzer suchen",
    "BTN_USER_DELETE": "🗑 Nutzer löschen",
    "BTN_USER_RESET_VOL": "🔄 Traffic zurücksetzen",
    "BTN_USER_RESET_TIME": "⏱ Laufzeit zurücksetzen",
    "BTN_USER_CHANGE_VOL": "📦 Traffic ändern",
    "BTN_USER_CHANGE_TIME": "🕒 Laufzeit ändern",
    "BTN_USER_DISABLE": "⏸ Deaktivieren",
    "BTN_USER_ENABLE": "▶️ Aktivieren",
    "BTN_USER_RESEND": "📨 Abo & Configs erneut senden",
    "BTN_ADD_VOL": "➕ Traffic hinzufügen",
    "BTN_ADD_TIME": "➕ Tage hinzufügen",
    "BTN_CONFIRM_CLOSE_PERIOD": "✅ Ja, abschließen & archivieren",
    "BTN_REFRESH": "🔄 Aktualisieren",
    "BTN_ADMINS_MGMT": "👑 Admins verwalten",
    "BTN_ADD_ADMIN": "➕ Neuen Admin hinzufügen",
    "BTN_INBOUND_MAP": "🗺 Inbound-Zuordnung",
    "BTN_RESET_BILLING": "🗑 Abrechnungszeitraum schließen",
    "BTN_SERVER_STATUS": "📡 Server- & Panel-Status",
    "BTN_BILLING_TUNNEL": "🚇 Tunnel-Abrechnung",
    "BTN_BILLING_NORMAL": "🌐 Standard-Abrechnung",
    "BTN_GET_EXCEL": "📥 Excel-Datei herunterladen",
    "BTN_RESET_BILLING_TUNNEL": "🗑 Tunnel-Zeitraum schließen",
    "BTN_RESET_BILLING_NORMAL": "🗑 Standard-Zeitraum schließen",
    "BTN_RESET_BILLING_BOTH": "⚠️ Beide Zeiträume schließen",
    "BTN_ARCHIVED_BILLINGS": "📁 Archivierte Berichte",
    "BTN_TRY_AGAIN": "🔄 Erneut versuchen",
    "BTN_EXCEL_DOWNLOAD": "📥 Datei herunterladen",
    "BTN_CUST_BUY": "🛒 Dienst / Paket kaufen",
    "BTN_CUST_TEST": "🧪 Kostenlosen Test holen",
    "BTN_CUST_MY_PACKAGES": "📦 Meine Pakete",
    "BTN_CUST_WALLET": "👛 Mein Guthaben",
    "BTN_CUST_REFERRAL": "🤝 Einladungen & Boni",
    "BTN_CUST_SUPPORT": "💬 Support",
    "BTN_WALLET_TOPUP": "💳 Guthaben aufladen (Überweisung)",
    "BTN_CHECKOUT_CONFIRM": "✅ Zahlung bestätigen",
    "BTN_CHECKOUT_DISCOUNT": "🎟 Rabattcode wählen / eingeben",
    "BTN_CHECKOUT_CHANGE_DISCOUNT": "🎟 Rabattcode ändern ({n})",
    "BTN_CHECKOUT_DISABLE_DISCOUNT": "🚫 Rabatt deaktivieren (Code behalten)",
    "BTN_DISCOUNT_MANUAL_ENTRY": "⌨️ Code manuell eingeben",
    "BTN_DISCOUNT_NONE_KEEP": "🚫 Ohne Rabatt kaufen (Codes behalten)",
    "BTN_BACK_TO_CHECKOUT": "🔙 Zurück zur Kasse",
    "CHECKOUT_DISCOUNT_PICKER_TITLE": "🎟 <b>Aktive Rabattcodes für diesen Tarif:</b>\n\nWählen Sie einen Code aus oder klicken Sie auf «Ohne Rabatt», um Ihre Codes aufzuheben:",
    "CHECKOUT_DISCOUNT_PICKER_EMPTY": "🎟 Derzeit gibt es keinen aktiven Rabattcode für diesen Tarif.\nSie können einen Code manuell eingeben:",
    "CHECKOUT_DISCOUNT_DISABLED_NOTE": "\nℹ️ <i>Rabatt für diese Bestellung deaktiviert (Ihre Codes bleiben gespeichert).</i>",
    "SELECT_CATEGORY": "📦 <b>Service-Pakete</b>\n\nBitte wählen Sie eine Paket-Kategorie:",
    "CATEGORY_UNASSIGNED": "📂 Weitere Dienste",
    "CHECKOUT_REGION_LINE": "🌍 Server-Region: <b>{region}</b>\n",
    "CHECKOUT_SPECS_LINE": "📊 Volumen: <b>{vol}</b>  |  ⏳ Laufzeit: <b>{dur}</b>\n",
    "NO_TIME_LIMIT": "♾ Unbegrenzte Laufzeit",
    "DURATION_DAYS_FMT": "{d} Tage",
    "WALLET_RESERVED_NOTICE": "\n🔒 <i><b>{reserved}</b> Ihres Guthabens sind für die automatische Verlängerung von <b>{services}</b> reserviert. Zum Freigeben deaktivieren Sie diese unter «Meine Pakete».</i>",
    "ERR_INSUFFICIENT_WITH_RESERVED": "⚠️ Verfügbares Guthaben reicht nicht aus! Es fehlen <b>{shortfall}</b>.\n\n🔒 <b>{reserved}</b> sind für die automatische Verlängerung von <b>{services}</b> blockiert. Zum Freigeben deaktivieren Sie die Auto-Verlängerung unter «Meine Pakete».",
    "BTN_AUTO_RENEW_ON": "🔄 Auto-Verlängerung: 🟢 AN (Deaktivieren)",
    "BTN_AUTO_RENEW_OFF": "🔄 Auto-Verlängerung aktivieren",
    "AUTO_RENEW_ENABLED_OK": "✅ Automatische Verlängerung für <code>{name}</code> aktiviert. <b>{amount}</b> wurden im Wallet reserviert.",
    "AUTO_RENEW_DISABLED_OK": "✅ Automatische Verlängerung für <code>{name}</code> deaktiviert. <b>{amount}</b> wurden wieder freigegeben.",
    "AUTO_RENEW_EXECUTED_USER": "🔄 <b>Automatisch verlängert!</b>\n\nIhr Dienst <code>{name}</code> wurde automatisch für <b>{amount}</b> verlängert.\n📅 Neues Ablaufdatum: <b>{expiry}</b>",
    "AUTO_RENEW_DISABLED_ADMIN": "⚠️ Die automatische Verlängerung ist derzeit vom Administrator deaktiviert.",
    "EXTRA_TRAFFIC_DISABLED_ERR": "⚠️ Zusätzliches Datenvolumen ist für diesen Tarif nicht aktiviert.",
    "BTN_BUY_EXTRA_TRAFFIC": "➕ Zusätzliches Datenvolumen",
    "PROMPT_EXTRA_TRAFFIC": "➕ <b>Zusätzliches Datenvolumen für <code>{name}</code></b>\n\n💵 Preis pro GB: <b>{price_per_gb}</b>\n👛 Verfügbares Guthaben: <b>{avail_balance}</b>\n\nWie viele GB möchten Sie hinzufügen? (z. B. <code>10</code> oder <code>25</code>):",
    "EXTRA_TRAFFIC_SUCCESS": "✅ <b>Datenvolumen hinzugefügt!</b>\n\nDienst: <code>{name}</code>\n➕ Hinzugefügt: <b>{gb:g} GB</b>\n💵 Bezahlt: <b>{cost}</b>\n👛 Restguthaben: <b>{balance}</b>",
    "EXPIRY_ALERT_3D": "⏳ <b>Verlängerungserinnerung (noch 3 Tage)</b>\n\nIhr Dienst <code>{name}</code> läuft in <b>3 Tagen</b> ab. Jetzt verlängern:",
    "LOW_VOL_10PCT_ALERT": "⚠️ <b>Volumenwarnung (unter 10 %)</b>\n\nFür <code>{name}</code> sind nur noch <b>{rem}</b> übrig.{extra_note}",
    "LOW_VOL_1GB_ALERT": "⚠️ <b>Letztes 1 GB Datenvolumen</b>\n\nFür <code>{name}</code> ist weniger als <b>1 GB</b> ({rem}) übrig.{extra_note}",
    "DEPLETED_VOL_ALERT": "🔴 <b>Datenvolumen aufgebraucht</b>\n\nDas Datenvolumen für <code>{name}</code> ist aufgebraucht.{extra_note}",
    "EXTRA_TRAFFIC_PRICE_NOTE": "\n➕ Preis für Zusatz-Traffic in diesem Tarif: <b>{price}/GB</b> — unten direkt nachbuchen:",
    "FAIR_USE_ABUSE_ALERT": "⚠️ <b>Ungewöhnlicher Verbrauch erkannt</b>\n\nIhr Unbegrenzt-Dienst <code>{name}</code> hat das Fair-Use-Limit vor Ablauf von <b>{days} Tagen</b> erreicht.\nBitte kontaktieren Sie den Support oder kaufen Sie Zusatz-Traffic.",
    "FAIR_USE_AUTO_RESET_USER": "♻️ <b>Datenvolumen zurückgesetzt!</b>\n\nDas Volumen für Ihren Unbegrenzt-Dienst <code>{name}</code> wurde automatisch zurückgesetzt (Laufzeit unverändert).",
    "FAIR_USE_REJECTED_USER": "ℹ️ Die Volumen-Zurücksetzung für <code>{name}</code> wurde nicht genehmigt. Bitte wenden Sie sich an den Support oder buchen Sie Zusatz-Traffic.",
    "MY_PACKAGE_AUTO_RENEW_LINE": "\n🔄 Auto-Verlängerung: <b>{state}</b>",
    "MY_PACKAGE_REGION_LINE": "\n🌍 Server-Region: <b>{region}</b>",
    "BTN_MYPKG_SUB": "🔗 Abo-Link abrufen",
    "BTN_MYPKG_CFG": "📄 Config-Links abrufen",
    "BTN_MYPKG_QR": "📷 QR-Code abrufen",
    "BTN_ADM_CONFIG_TYPES": "🧩 Config-Typen & Pakete",
    "BTN_ADM_USERS": "👥 Nutzerverwaltung",
    "BTN_ADM_CREATE_USER": "➕ Nutzer manuell anlegen",
    "BTN_ADM_BROADCAST": "📢 Rundsendung",
    "BTN_ADM_FINANCE": "🖥 Iran-Server & Finanzen",
    "BTN_ADM_SALES_EXCEL": "📊 Monatlicher Verkaufs-Excel",
    "BTN_ADM_DISCOUNTS": "🎟 Rabatte & Empfehlungen",
    "BTN_ADM_SETTINGS": "⚙️ Bot- & Testeinstellungen",
    "BTN_ADM_BILLING": "🧾 Periodenabrechnung & Archiv",
    "BTN_TOGGLE_DEACTIVATE": "⚫ Deaktivieren",
    "BTN_TOGGLE_ACTIVATE": "🟢 Aktivieren",
    "BTN_DELETE": "🗑 Löschen",
    "ACTION_CANCELLED": "❌ Vorgang abgebrochen.",
    "PROCESSING_PANEL": "⏳ Verbindung zum Panel wird hergestellt...",
    "PANEL_COMMUNICATION_ERROR": "❌ Fehler bei der Verbindung zum 3x-ui-Panel!\nBitte versuchen Sie es gleich erneut.",
    "INTERNAL_ERROR": "❌ Ein Fehler ist aufgetreten. Bitte erneut versuchen.",
    "UNLIMITED_LABEL": "Unbegrenzt",
    "UNLIMITED_INF": "Unbegrenzt (∞)",
    "LIMIT_IP_USERS": "{n} gleichzeitige Geräte",
    "LIMIT_IP_SHORT": " | {n} IP",
    "DAYS_UNIT": "{days}T",
    "HOURS_UNIT": "{hours}Std",
    "CUSTOM_GB_BTN": "✏️ Wunsch-Traffic ({price:,} T/GB)",
    "TEST_PKG_BTN": "🧪 Test {name} ({vol:g} GB | {hours}Std)",
    "DEFAULT_ADMIN_NAME": "Admin",
    "DEFAULT_NO_USERNAME": "Kein Benutzername",
    "DEFAULT_INBOUND_LABEL": "Inbound",
    "STATUS_ACTIVE": "Aktiv",
    "STATUS_DEPLETED": "Aufgebraucht",
    "STATUS_EXPIRED": "Abgelaufen",
    "STATUS_DISABLED": "Deaktiviert",
    "STATUS_UNHEALTHY": "Fehlerhaft (Im Panel gelöscht)",
    "SECTION_TUNNEL": "Tunnel",
    "SECTION_NORMAL": "Direkt / International",
    "WALLET_CARD_TEXT": (
        "👛 <b>Mein Guthaben</b>\n\n"
        "💰 Aktuelles Guthaben: <b>{balance:,} Toman</b>\n\n"
        "Laden Sie vor dem Kauf eines Tarifs zuerst Ihr Wallet auf:"
    ),
    "PROMPT_TOPUP_AMOUNT": (
        "💳 <b>Guthaben aufladen</b>\n\n"
        "Wählen Sie einen Betrag oder geben Sie ihn in <b>Toman</b> ein (z. B. 200000):"
    ),
    "PROMPT_SEND_RECEIPT": (
        "💳 Bitte überweisen Sie <b>{amount:,} Toman</b> an folgende Bankkarte:\n\n"
        "💳 Kartennummer: <code>{card_number}</code>\n"
        "👤 Kontoinhaber: <b>{card_holder}</b>\n\n"
        "📸 Senden Sie nach der Überweisung das <b>Belegfoto</b> oder die <b>Referenznummer</b> direkt hierher:"
    ),
    "RECEIPT_SUBMITTED_OK": (
        "✅ <b>Beleg (#{receipt_id}) erfolgreich eingereicht!</b>\n"
        "Ihr Zahlungsbeleg wird geprüft. Nach Bestätigung wird Ihr Guthaben automatisch gutgeschrieben."
    ),
    "NO_PAYMENT_CONFIG": "⚠️ Bankkarte oder Verifizierungskanal ist noch nicht konfiguriert. Bitte kontaktieren Sie den Support.",
    "BUY_CHOOSE_CONFIG_TYPE": "🛒 <b>Dienst kaufen</b>\nWählen Sie die gewünschte Verbindungsart:",
    "NO_ACTIVE_CONFIG_TYPES": "⚠️ Derzeit sind keine aktiven Kategorien verfügbar.",
    "BUY_CHOOSE_PACKAGE": "\u200e📦 <b>Tarife für {ct_name}:</b>\nWählen Sie ein Paket oder eigenes Datenvolumen:",
    "PROMPT_CUSTOM_GB": (
        "\u200e✏️ <b>Wunsch-Traffic ({ct_name})</b>\n\n"
        "💵 Preis pro GB: <b>{price_per_gb}</b>\n"
        "⏳ Laufzeit: <b>{days} Tage</b>\n"
        "💡 Zulässig: <b>{min_gb:g}</b> bis <b>{max_gb:g} GB</b>\n\n"
        "Geben Sie Ihr gewünschtes Volumen in GB ein (z. B. 25):"
    ),
    "CHECKOUT_SUMMARY": (
        "🧾 <b>Bestellübersicht</b>\n\n"
        "🔹 Config-Typ: <b>{ct_name}</b>\n"
        "📦 Paket: <b>{pkg_label}</b>\n"
        "💵 Gesamtbetrag: <b>{gross_price:,} Toman</b>\n"
        "{discount_line}"
        "✅ Zu zahlen: <b>{final_price:,} Toman</b>\n"
        "👛 Ihr Guthaben: <b>{wallet_balance:,} Toman</b>\n\n"
        "Möchten Sie den Kauf bestätigen?"
    ),
    "CHECKOUT_FREE_NOTICE": "\n\n🎁 <i>Mit diesem Geschenkcode ist Ihre Bestellung kostenlos (0 Toman).</i>",
    "CHECKOUT_INSUFFICIENT": "\n\n⚠️ <i>Nicht genügend Guthaben. Bitte laden Sie zuerst Ihr Wallet auf.</i>",
    "FIRST_PURCHASE_TAG": "Erstkauf-Rabatt",
    "DISCOUNT_TAG": "Rabatt ({code})",
    "DISCOUNT_APPLIED": "✅ Rabattcode <code>{code}</code> angewendet!",
    "PROMPT_DISCOUNT_CODE": "🎟 Bitte geben Sie Ihren <b>Rabattcode</b> ein:",
    "INVALID_DISCOUNT_FALLBACK": "❌ Ungültiger Rabattcode.",
    "PURCHASE_SUCCESS": (
        "🎉 <b>Kauf erfolgreich abgeschlossen!</b>\n\n"
        "📦 Dienst: <b>{ct_name} — {pkg_label}</b>\n"
        "💳 Bezahlt: <b>{final_price:,} Toman</b>\n"
        "👛 Restguthaben: <b>{new_balance:,} Toman</b>\n\n"
        "🔗 <b>Subscription-Link:</b>\n"
        "<code>{sub_url}</code>"
    ),
    "MY_PACKAGES_EMPTY": "📦 Sie haben derzeit keine aktiven Pakete.\nKaufen Sie zuerst unter „🛒 Dienst / Paket kaufen“.",
    "MY_PACKAGES_LIST": "📦 <b>Meine Pakete</b>\nWählen Sie ein Paket für Details, Restlaufzeit und Links:",
    "MY_PACKAGE_DETAIL": (
        "📦 <b>Dienst-Details: {name}</b> {status_emoji}\n\n"
        "🔹 Typ: <b>{ct_name}</b>\n"
        "📊 Status: <b>{status_fa}</b>\n"
        "📦 Verbleibendes Volumen: <b>{remaining_vol}</b>\n"
        "📈 Verbraucht: <b>{used_vol}</b>\n"
        "{progress_section}"
        "⏳ Restlaufzeit: <b>{remaining_time}</b>\n"
        "📅 Ablaufdatum: <b>{expiry_date}</b>\n"
        "👥 IP-Limit: <b>{limit_ip}</b>"
    ),
    "TEST_CHOOSE_TYPE": "🧪 <b>Kostenloser Test-Account</b>\nWählen Sie die zu testende Kategorie:",
    "NO_TEST_TYPES_AVAILABLE": "⚠️ Kostenlose Test-Accounts sind derzeit deaktiviert.",
    "TEST_CREATED_SUCCESS": (
        "🧪 <b>Ihr Test-Account ist bereit!</b>\n\n"
        "🔹 Typ: <b>{ct_name}</b>\n"
        "📦 Traffic: <b>{vol_gb:g} GB</b>\n"
        "⏳ Laufzeit: <b>{hours} Stunden</b>\n\n"
        "🔗 <b>Test-Subscription-Link:</b>\n"
        "<code>{sub_url}</code>"
    ),
    "REFERRAL_INFO": (
        "🤝 <b>Empfehlungsprogramm & Boni</b>\n\n"
        "👥 Eingeladene Nutzer: <b>{total_invited}</b>\n"
        "🛒 Käufe durch Einladungen: <b>{purchased_invited}</b>\n"
        "{milestone_section}\n\n"
        "🔗 <b>Ihr persönlicher Einladungslink:</b>\n"
        "<code>{ref_link}</code>\n\n"
        "Teilen Sie diesen Link mit Freunden, um Gutscheine zu erhalten!"
    ),
    "SUPPORT_INFO": "💬 <b>Support & Admin-Kontakt:</b>\n\n{contacts}",
    "UNBLOCKED_ONLY_NOTICE": "⛔ Ihr Zugang zum Bot wurde durch die Administration eingeschränkt.",
    "ANTI_SPAM_TRIGGERED": (
        "🛡 Zu viele Anfragen in kurzer Zeit.\n"
        "Bitte warten Sie {seconds} Sekunden, bevor Sie es erneut versuchen."
    ),
    "PKG_UNAVAILABLE": "⚠️ Paket nicht verfügbar.",
    "SECTION_INACTIVE": "⚠️ Kategorie nicht gefunden oder deaktiviert.",
    "CUSTOM_GB_DISABLED": "⚠️ Wunsch-Traffic ist hier deaktiviert.",
    "VOLUME_RANGE_ERR": "⚠️ Bitte geben Sie eine Zahl zwischen {min_gb:g} und {max_gb:g} ein.",
    "INVALID_NUMBER_POSITIVE": "⚠️ Bitte geben Sie eine gültige positive Zahl ein (z. B. 15 oder 25.5).",
    "SERVICE_NOT_FOUND": "⚠️ Dienst nicht gefunden.",
    "NO_CONFIGS_FOUND": "⚠️ Keine Configs gefunden.",
    "SUB_LINK_HEADER": "🔗 <b>Subscription-Link:</b>\n<code>{sub_url}</code>",
    "CONFIGS_LIST_HEADER": "📄 <b>Config-Links:</b>\n\n{formatted}",
    "SEPARATE_CONFIGS_HEADER": "📄 <b>Einzelne Configs:</b>\n\n{formatted}",
    "QR_SERVICE_CAPTION": "📷 QR-Code für <code>{name}</code>",
    "SCAN_QR_CAPTION": "📷 QR-Code für Ihren Abo-Link scannen",
    "NEXT_TEST_AVAILABLE": "\n\n📅 Nächster Test verfügbar ab: <b>{date}</b>",
    "REFERRAL_REWARD_ROW": "🎁 Belohnung alle <b>{threshold} {mode}</b>: <b>{reward}</b> persönlicher Code\n📊 Fortschritt: <b>{progress} / {threshold}</b>",
    "REFERRAL_LOCK_NOTE": "\n🔒 <i>Sie haben noch einen ungenutzten Bonuscode; lösen Sie ihn zuerst ein, um den nächsten Meilenstein freizuschalten.</i>",
    "REFERRAL_DISABLED": "ℹ️ Das Empfehlungsprogramm ist derzeit deaktiviert.",
    "REFERRAL_MODE_SIGNUP": "Registrierungen",
    "REFERRAL_MODE_PURCHASE": "Erstkäufe",
    "DEFAULT_SUPPORT_CONTACT": "⚠️ Der Support-Kontakt wurde noch nicht konfiguriert.",
    "SUPPORT_NOT_CONFIGURED": "⚠️ Der Support-Kontakt wurde noch nicht konfiguriert.",
    "DC_ERR_PACKAGES_ONLY": "⚠️ Dieser Code gilt nur für bestimmte Pakete: {packages}.",
    "FORCE_JOIN_PROMPT": "📢 <b>Pflichtmitgliedschaft</b>\n\nBitte treten Sie zuerst den folgenden Kanälen/Gruppen bei und tippen Sie dann auf „✅ Mitgliedschaft prüfen“:",
    "BTN_FORCE_JOIN_CHECK": "✅ Beigetreten (Prüfen)",
    "FORCE_JOIN_STILL_MISSING": "⚠️ Sie sind noch nicht allen erforderlichen Kanälen/Gruppen beigetreten.",
    "FORCE_JOIN_OK": "✅ Mitgliedschaft bestätigt! Willkommen.",
    "INVALID_TOPUP_AMOUNT": "⚠️ Bitte geben Sie mindestens 1.000 Toman als Zahl ein (z. B. 150000).",
    "INVALID_RECEIPT_INPUT": "⚠️ Bitte senden Sie ein Belegfoto oder eine Referenznummer.",
    "RECEIPT_APPROVED_USER": "✅ <b>Ihr Zahlungsbeleg (#{receipt_id}) wurde bestätigt!</b>\n\n💰 Gutgeschrieben: <b>{amount:,} Toman</b>\n👛 Neues Guthaben: <b>{balance:,} Toman</b>",
    "RECEIPT_REJECTED_USER": "❌ <b>Ihr Zahlungsbeleg (#{receipt_id}) wurde abgelehnt.</b>\n💰 Betrag: {amount:,} Toman\n📝 Grund: {reason}\n\nBitte prüfen Sie die Angaben oder kontaktieren Sie den Support.",
    "EXPIRY_ALERT_2D": "\u200e⏳ <b>Verlängerungserinnerung (2 Tage übrig)!</b>\n\nFür Ihren Dienst <code>{name}</code> verbleiben weniger als <b>2 Tage</b>.\nVerlängern Sie jetzt über den Button unten — Laufzeit und Datenvolumen werden zurückgesetzt.",
    "LOW_TIME_ALERT": "\u200e⏳ <b>Verlängerungserinnerung (1 Tag übrig)!</b>\n\nFür Ihren Dienst <code>{name}</code> verbleiben weniger als <b>24 Stunden</b>.\nTippen Sie unten auf Verlängern, um Laufzeit und Traffic nahtlos zurückzusetzen.",
    "EXPIRY_ALERT_1H": "\u200e🚨 <b>Dringende Ablaufwarnung (unter 1 Stunde)!</b>\n\nFür Ihren Dienst <code>{name}</code> verbleibt weniger als <b>1 Stunde</b>!\nVerlängern Sie jetzt sofort, um Laufzeit und Traffic zurückzusetzen.",
    "BTN_MYPKG_RENEW": "🔄 Dienst verlängern",
    "RENEW_NOT_ELIGIBLE_TEST": "⚠️ Test-Accounts können nicht verlängert werden.",
    "RENEW_TOO_EARLY": "⚠️ Eine Verlängerung ist erst ab maximal 2 Tagen (48 Stunden) Restlaufzeit verfügbar.",
    "RENEW_NO_PRICING": "⚠️ Für diesen Dienst ist kein Verlängerungstarif verfügbar.",
    "RENEW_SUCCESS": (
        "\u200e🎉 <b>Dienst erfolgreich verlängert!</b>\n\n"
        "🔹 Dienst: <code>{name}</code>\n"
        "📦 Tarif: <b>{ct_name} — {pkg_label}</b>\n"
        "🔄 Status: <b>Laufzeit & Traffic wurden zurückgesetzt</b>\n"
        "📅 Neues Ablaufdatum: <b>{expiry_date}</b>\n"
        "💳 Bezahlt: <b>{final_display}</b>\n"
        "👛 Restguthaben: <b>{balance_display}</b>"
    ),
    "DIRECT_RENEW_AUTO_DONE": "🎉 Zahlung bestätigt! Ihr Dienst wurde automatisch verlängert (Zeit & Traffic zurückgesetzt).",
    "LOW_VOL_ALERT": "📦 <b>Wenig Datenvolumen übrig!</b>\n\nFür Ihren Dienst <code>{name}</code> ist weniger als <b>1 GB</b> übrig (Rest: <b>{rem}</b>).\nBitte erneuern oder kaufen Sie ein neues Paket.",
    "DC_ERR_INVALID": "❌ Rabattcode ist ungültig oder deaktiviert.",
    "DC_ERR_OWNER_ONLY": "⛔ Dieser Code ist personengebunden und nur für den Inhaber gültig.",
    "DC_ERR_NOT_STARTED": "⏳ Dieser Rabattcode ist noch nicht aktiv.",
    "DC_ERR_EXPIRED": "⌛ Dieser Rabattcode ist abgelaufen.",
    "DC_ERR_MAX_USES": "⚠️ Das Nutzungslimit dieses Codes wurde erreicht.",
    "DC_ERR_FIRST_ONLY": "⚠️ Dieser Code gilt nur für Erstkäufe neuer Nutzer.",
    "DC_ERR_ALREADY_USED": "⚠️ Sie haben diesen Rabattcode bereits verwendet.",
    "DC_ERR_CONFIG_TYPE_ONLY": "⚠️ Dieser Code gilt nur für den Config-Typ «{ct_name}».",
    "DC_ERR_MIN_PURCHASE": "⚠️ Mindestbestellwert für diesen Code: {amount} Toman.",
    "DC_ERR_NO_CUSTOMER": "❌ Kundenkonto nicht gefunden.",
    "DC_FREE_LABEL": "1 Gratis-Kauf",
    "DC_PERCENT_LABEL": "{value}% Rabatt",
    "DC_FIXED_LABEL": "{amount} Toman Rabatt",
    "DC_CT_SCOPE_SUFFIX": "{base} (Nur für «{ct_name}»)",
    "DC_NOTIFY_REASON_REF": "🎉 Glückwunsch! Für Ihren Empfehlungs-Meilenstein",
    "DC_NOTIFY_REASON_GIFT": "🎁 Ein persönlicher Geschenk-/Rabattcode",
    "DC_NOTIFY_REASON_CAMPAIGN": "🎉 Glückwunsch! Als Belohnung der Aktion «{name}»",
    "DC_ALLOWED_PKGS_LINE": "\n📦 Gültige Pakete: <b>{packages}</b>",
    "CAMP_SECTION_HEADER": "\n\n🎯 <b>Aktive Aktionen & Belohnungen:</b>",
    "CAMP_CLAIM_BTN": "🎁 Bonus abholen: {name}",
    "CAMP_CHECK_REF_BTN": "🔍 Kanal-Einladungen prüfen: {name}",
    "CAMP_REF_PROGRESS_ALERT": "📊 Fortschritt in «{name}»: {progress} / {threshold}",
    "BTN_CURRENCY": "💱 Währung ({curr})",
    "CHOOSE_CURRENCY_PROMPT": "💱 <b>Währung wählen</b>\nWählen Sie Ihre bevorzugte Währung für alle Preise:",
    "CURRENCY_UPDATED": "✅ Ihre Währung wurde auf <b>{label}</b> geändert.",
    "BTN_DIRECT_PAY": "💳 Direkt bezahlen ({amount})",
    "PROMPT_DIRECT_PAY_RECEIPT": (
        "\u200e💳 <b>Direktzahlung für Bestellung</b>\n\n"
        "📦 Bestellung: <b>{order_label}</b>\n"
        "💰 Zu überweisen: <b>{amount_display}</b>{toman_equiv}\n\n"
        "💳 Karte / Konto: <code>{card_number}</code>\n"
        "👤 Inhaber: <b>{card_holder}</b>\n\n"
        "📸 Senden Sie nach der Überweisung das <b>Belegfoto</b> oder die <b>Referenznummer</b> hierher. Nach Prüfung wird Ihr Paket automatisch aktiviert:"
    ),
    "WALLET_CARD_CUSTOM": (
        "\u200e👛 <b>Mein Guthaben</b>\n\n"
        "💰 Aktuelles Guthaben: <b>{balance_display}</b>\n"
        "💱 Währung: <b>{currency_label}</b>\n\n"
        "Laden Sie einen beliebigen Betrag auf oder wechseln Sie Ihre Währung:"
    ),
    "PROMPT_TOPUP_CUSTOM_CURR": (
        "\u200e💳 <b>Guthaben aufladen ({currency_label})</b>\n\n"
        "Wählen Sie einen Betrag oder geben Sie Ihren <b>Wunschbetrag</b> ein ({example}):"
    ),
    "PROMPT_SEND_RECEIPT_CURR": (
        "\u200e💳 Bitte überweisen Sie <b>{amount_display}</b>{toman_equiv} an:\n\n"
        "💳 Karte / Konto: <code>{card_number}</code>\n"
        "👤 Inhaber: <b>{card_holder}</b>\n\n"
        "📸 Senden Sie danach das <b>Belegfoto</b> oder den <b>Überweisungstext</b> direkt hierher:"
    ),
    "INVALID_TOPUP_CURR": "⚠️ Bitte geben Sie einen gültigen Betrag ein ({example}).",
    "RECEIPT_ADMIN_MSG_TO_USER": "\u200e💬 <b>Nachricht vom Admin zu Beleg #{receipt_id}:</b>\n\n{text}",
    "BTN_USER_REPLY_RECEIPT": "↩️ Antworten (1x)",
    "PROMPT_USER_RECEIPT_REPLY": "\u200e✏️ Senden Sie Ihre Antwort zu Beleg <b>#{receipt_id}</b> (Text oder Foto — eine Antwort möglich, bis der Admin erneut schreibt):",
    "USER_RECEIPT_REPLY_SENT": "✅ Ihre Antwort zu Beleg <b>#{receipt_id}</b> wurde an den Admin gesendet.",
    "USER_RECEIPT_REPLY_USED": "⚠️ Sie haben bereits geantwortet. Bitte warten Sie auf eine neue Nachricht vom Admin.",
    "RECEIPT_PRICE_ADJUSTED_USER": (
        "\u200e✅ <b>Ihr Beleg (#{receipt_id}) wurde mit angepasstem Betrag bestätigt!</b>\n\n"
        "💰 Gutgeschrieben: <b>{amount_display}</b>\n"
        "👛 Neues Guthaben: <b>{balance_display}</b>"
    ),
    "DIRECT_ORDER_AUTO_DELIVERED": "🎉 Zahlung bestätigt! Ihr Paket wurde automatisch aktiviert.",
    "DIRECT_ORDER_CREDITED_MANUAL": "✅ Guthaben wurde gutgeschrieben, aber die automatische Aktivierung schlug fehl ({err}). Ihr Guthaben bleibt erhalten.",
    "CHECKOUT_SUMMARY_CURR": (
        "\u200e🧾 <b>Bestellübersicht</b>\n\n"
        "🔹 Config-Typ: <b>{ct_name}</b>\n"
        "📦 Paket: <b>{pkg_label}</b>\n"
        "💵 Gesamtbetrag: <b>{gross_display}</b>\n"
        "{discount_line}"
        "✅ Zu zahlen: <b>{final_display}</b>\n"
        "👛 Ihr Guthaben: <b>{wallet_display}</b>{shortfall_line}\n\n"
        "{action_hint}"
    ),
    "CHECKOUT_HINT_WALLET": "Möchten Sie die Zahlung vom Guthaben bestätigen?",
    "CHECKOUT_HINT_DIRECT": "Ihr Guthaben reicht nicht aus — Sie können den Differenzbetrag direkt überweisen und den Beleg senden:",
    "CHECKOUT_SHORTFALL_LINE": "\n💳 Zu überweisender Betrag: <b>{shortfall_display}</b>",
    "DC_NOTIFY_MSG": "{reason} wurde für Ihr Konto erstellt:\n\n🎟 Code: <code>{code}</code>\n💰 Vorteil: <b>{label}</b>\n\nDieser Code gilt ausschließlich für Ihr Konto.",
    "DC_NOTIFY_LOCK_NOTE": "\n💡 Hinweis: Der nächste Empfehlungsbonus wird nach Einlösung dieses Codes freigeschaltet.",
    "PROMOS_HEADER": "🎁 <b>Aktive Aktionen & Angebote:</b>\n",
    "PROMO_FIRST_PURCHASE": "🎊 Auto-Erstkauf-Rabatt: <b>{val}</b>",
    "PROMO_CODE_LINE": "🎟 Code <code>{code}</code> — <b>{val}</b>{tag}",
    "PROMO_PERSONAL_TAG": " (Exklusiv für Sie)",
    "PROMO_REFERRAL_LINE": "🤝 Einladen & Sparen: <b>{reward}</b> alle <b>{threshold} {mode}</b>!",
    "ERR_START_FIRST": "❌ Bitte senden Sie zuerst /start.",
    "ERR_CONFIG_TYPE_INACTIVE": "⚠️ Config-Typ nicht gefunden oder deaktiviert.",
    "ERR_PACKAGE_NOT_FOUND": "⚠️ Ausgewähltes Paket nicht verfügbar.",
    "ERR_CUSTOM_GB_DISABLED": "⚠️ Wunsch-Traffic ist für diese Kategorie deaktiviert.",
    "ERR_INVALID_VOLUME_RANGE": "⚠️ Volumen muss zwischen {min_gb:g} und {max_gb:g} GB liegen.",
    "ERR_NO_INBOUNDS": "⚠️ Dieser Kategorie sind noch keine Inbounds zugeordnet.",
    "ERR_NO_VALID_INBOUNDS": "⚠️ Verknüpfte Inbounds wurden auf dem 3x-ui-Panel nicht gefunden.",
    "ERR_INVALID_DISCOUNT": "Rabattcode ist ungültig.",
    "ERR_INSUFFICIENT_BALANCE": "⚠️ Guthaben nicht ausreichend!\n💳 Zu zahlen: <b>{final_price:,} Toman</b>\n👛 Guthaben: <b>{balance:,} Toman</b>",
    "ERR_INSUFFICIENT_BALANCE_SHORT": "⚠️ Nicht genügend Guthaben.",
    "ERR_TEST_DISABLED": "⚠️ Test-Accounts sind für diese Kategorie deaktiviert.",
    "ERR_TEST_LIMIT": "⚠️ Sie haben Ihren Test-Account bereits erhalten; die Wartezeit ist noch nicht abgelaufen.",
    "ERR_NO_TEST_INBOUNDS": "⚠️ Keine Test-Inbounds konfiguriert.",
    "ERR_NO_VALID_TEST_INBOUNDS": "⚠️ Konfigurierte Test-Inbounds auf dem Panel nicht gefunden.",
    "SERVER_STATUS_CARD": (
        "📡 <b>Serverressourcen & Panel-Status:</b>\n\n"
        "🖥 <b>Bot-Host-Server:</b>\n"
        "🔹 CPU-Auslastung: <b>{host_cpu_percent}%</b> ({host_cpu_cores} Kerne)\n"
        "🔹 Arbeitsspeicher (RAM): <b>{host_ram_used} / {host_ram_total}</b> (<b>{host_ram_percent}%</b>)\n"
        "🔹 Speicherplatz: <b>{host_disk_used} / {host_disk_total}</b> (<b>{host_disk_percent}%</b>)\n"
        "🔹 Bot-RAM-Verbrauch: <b>{bot_ram_mb} MB</b>\n"
        "🔹 Server-Laufzeit: <b>{host_uptime}</b>\n\n"
        "🌐 <b>Remote 3x-ui-Panel:</b>\n"
        "🔹 Panel-Version: <b>{panel_version}</b>\n"
        "🔹 Xray-Version: <b>{xray_version}</b>\n"
        "🔹 Verbindung: <b>{conn_status}</b>\n"
        "🔹 Panel-CPU: <b>{cpu_percent}%</b>\n"
        "🔹 Panel-RAM: <b>{mem_used} / {mem_total}</b>\n"
        "🔹 Inbounds gesamt: <b>{inbounds_count} Inbounds</b>\n"
        "🔹 Letzter Abgleich: <b>{last_sync}</b>"
    ),
    "PANEL_ONLINE": "🟢 Online & Verbunden",
    "PANEL_OFFLINE": "🔴 Offline oder Nicht Erreichbar",
    "ADMINS_LIST_TITLE": "👥 <b>Bot-Administratoren</b>\nAdmins hinzufügen, umschalten oder entfernen:",
    "ADMIN_ADDED_SUCCESS": "✅ Nutzer <code>{id}</code> als Admin hinzugefügt.",
    "CANNOT_REMOVE_SUPER": "⛔ Haupt-Administrator kann nicht entfernt werden.",
    "ADMIN_STATUS_CHANGED": "✅ Admin-Status aktualisiert.",
    "ADMIN_DELETED_SUCCESS": "🗑 Admin entfernt und Nutzer übertragen.",
    "BILLING_TITLE": "🧾 <b>Abrechnungsbereich</b>\nKategorie wählen:",
    "BILLING_SUMMARY_CHAT": (
        "🧾 <b>Aktuelle Abrechnungsperiode ({section_fa})</b>\n\n"
        "👥 Nutzer: <b>{users_count}</b>\n"
        "📦 Zugewiesen gesamt: <b>{total_allocated_gb} GB</b>\n"
        "📈 Verbraucht gesamt: <b>{total_used_gb} GB</b>\n"
        "📅 Periodenbeginn: <b>{started_at}</b>"
    ),
    "RESET_BILLING_CHOOSE_SECTION": "⚠️ <b>Abrechnungsperiode schließen & archivieren</b>\nBereich wählen:",
    "SESSION_EXPIRED": "⚠️ Ihre Sitzung ist abgelaufen. Bitte starten Sie erneut.",
    "BTN_RESET_LINK": "🔐 Link / UUID zurücksetzen",
    "BTN_CONFIRM_LINK_RESET": "✅ Ja, alten Link widerrufen & neu erstellen",
    "LINK_RESET_CONFIRM_WARN": (
        "🔐 <b>Abo-Link widerrufen & UUID erneuern</b>\n\n"
        "⚠️ Mit dieser Aktion wird:\n"
        "• Der alte Abo-Link inkl. Konfigurationen <b>sofort ungültig</b>.\n"
        "• Eine neue UUID und ein neuer Abo-Link erstellt.\n"
        "• <b>Restvolumen und Ablaufdatum bleiben unverändert.</b>\n\n"
        "Fortfahren?"
    ),
    "LINK_RESET_DISABLED": "⚠️ Das Zurücksetzen von Links ist derzeit deaktiviert.",
    "LINK_RESET_NOT_ELIGIBLE": "⚠️ Dieser Dienst unterstützt kein Link-Reset.",
    "LINK_RESET_COOLDOWN": "⏳ Sie haben den Link kürzlich zurückgesetzt. Bitte warten Sie {minutes} Minute(n).",
    "LINK_RESET_SUCCESS": (
        "🔐 <b>Link & UUID für <code>{name}</code> erfolgreich erneuert!</b>\n\n"
        "Der alte Link wurde gesperrt. Neuer Abo-Link:\n<code>{sub_url}</code>"
    ),
    "BTN_GIFT_HUB": "🎁 Geschenke & Gutscheine",
    "BTN_GIFT_BUY": "🎁 Geschenk kaufen",
    "BTN_GIFT_REDEEM": "🎟 Geschenkcode einlösen",
    "BTN_GIFT_MINE": "📋 Meine gekauften Geschenke",
    "BTN_GIFT_TYPE_WALLET": "👛 Guthaben-Geschenk",
    "BTN_GIFT_TYPE_PACKAGE": "📦 VPN-Paket verschenken",
    "BTN_GIFT_MODE_DIRECT": "👤 Direkt per Telegram-ID / Benutzername senden",
    "BTN_GIFT_MODE_CODE": "🎟 Zeitlich begrenzten Code erzeugen ({ttl} Std.)",
    "BTN_GIFT_SKIP_MSG": "⏭ Ohne Nachricht fortfahren",
    "BTN_GIFT_CONFIRM_REC": "✅ Empfänger bestätigen",
    "BTN_GIFT_CHANGE_REC": "✏️ Empfänger ändern",
    "BTN_GIFT_PAY_NOW": "💳 Mit Guthaben zahlen & senden",
    "BTN_GIFT_REGEN_CODE": "🔄 Code kostenlos neu erzeugen",
    "GIFT_FEATURE_DISABLED": "⚠️ Das Geschenksystem ist derzeit deaktiviert.",
    "GIFT_DIRECT_DISABLED": "⚠️ Direktversand von Geschenken ist derzeit deaktiviert.",
    "GIFT_CODE_DISABLED": "⚠️ Geschenkcodes sind derzeit deaktiviert.",
    "GIFT_SELF_NOT_ALLOWED": "⚠️ Sie können kein direktes Geschenk an sich selbst senden.",
    "GIFT_MENU_TITLE": (
        "🎁 <b>Geschenke & Gutscheine</b>\n\n"
        "Verschenken Sie Guthaben oder VPN-Pakete direkt per Telegram-ID oder als {ttl}-Stunden-Code, oder lösen Sie einen Code ein:"
    ),
    "GIFT_CHOOSE_TYPE": "🎁 <b>Geschenkart wählen:</b>",
    "GIFT_PROMPT_WALLET_AMT": "💵 Wählen oder senden Sie den gewünschten Geschenkbetrag:",
    "GIFT_CHOOSE_CT": "🔹 Wählen Sie den Config-Typ des Geschenkpakets:",
    "GIFT_CHOOSE_PKG": "📦 Wählen Sie das Paket zum Verschenken:",
    "GIFT_CHOOSE_DELIVERY_MODE": (
        "📮 <b>Versandart wählen:</b>\n\n"
        "• <b>Direktversand:</b> ID/@Benutzername eingeben, Profil prüfen und direkt zustellen.\n"
        "• <b>Zeitcode:</b> Langer Sicherheitscode gültig für <b>{ttl} Std.</b> (bei Nichteinlösung kostenlos neu erzeugbar)."
    ),
    "GIFT_PROMPT_RECIPIENT": "👤 Senden Sie die Telegram-ID oder den <code>@Benutzernamen</code> des Empfängers:",
    "GIFT_RECIPIENT_INVALID": "⚠️ Ungültige Telegram-ID oder Benutzername. Bitte erneut senden:",
    "GIFT_REC_REGISTERED_YES": "🟢 Im Bot registriert (sofortige Zustellung)",
    "GIFT_REC_REGISTERED_NO": "🟡 Noch nicht im Bot aktiv (automatische Zustellung bei /start)",
    "GIFT_RECIPIENT_PREVIEW": (
        "👤 <b>Empfängerprofil:</b>\n\n"
        "• Name: <b>{name}</b>\n"
        "• Benutzername: <code>{username}</code>\n"
        "• Telegram-ID: <code>{tg_id}</code>\n"
        "• Status: {reg_status}\n\n"
        "Empfänger bestätigen?"
    ),
    "GIFT_PROMPT_MESSAGE": "💌 Schreiben Sie optional eine <b>persönliche Nachricht</b> für den Empfänger (oder überspringen):",
    "GIFT_FINAL_CONFIRM": (
        "🎁 <b>Geschenkkauf bestätigen</b>\n\n"
        "• Geschenk: <b>{item}</b>\n"
        "• Betrag: <b>{amount}</b>\n"
        "• Zustellung: <b>{target}</b>\n"
        "• Nachricht: <i>{msg}</i>"
    ),
    "GIFT_CODE_ISSUED": (
        "🎉 <b>Ihr Geschenkcode wurde erstellt!</b>\n\n"
        "🔑 Code (zum Kopieren tippen):\n<code>{code}</code>\n\n"
        "⏳ Gültig für: <b>{ttl} Stunden</b> (bis {expires_at})\n"
        "<i>💡 Falls ungenutzt abgelaufen, können Sie unter «Meine gekauften Geschenke» kostenlos einen neuen Code erzeugen.</i>"
    ),
    "GIFT_DIRECT_SENT_OK": "🎉 Geschenk (#{gift_id}) wurde erfolgreich zugestellt!",
    "GIFT_DIRECT_PENDING_OK": "✅ Geschenk (#{gift_id}) gespeichert und wird beim ersten /start des Empfängers zugestellt.",
    "GIFT_PROMPT_REDEEM_CODE": "🎟 Bitte geben Sie Ihren <b>Geschenkcode</b> ein:",
    "GIFT_CODE_INVALID": "❌ Ungültiger Geschenkcode.",
    "GIFT_ALREADY_REDEEMED": "⚠️ Dieser Geschenkcode wurde bereits eingelöst.",
    "GIFT_CODE_EXPIRED_ASK_SENDER": (
        "⌛ <b>Dieser Geschenkcode ist abgelaufen!</b>\n\n"
        "Bitte bitten Sie den Absender, unter <b>«Geschenke → Meine gekauften Geschenke»</b> kostenlos auf <b>«Code neu erzeugen»</b> zu tippen (keine erneute Zahlung nötig)."
    ),
    "GIFT_REDEEM_WALLET_OK": "🎉 Geschenkcode eingelöst! <b>{amount} Toman</b> wurden gutgeschrieben.",
    "GIFT_REDEEM_PKG_OK": "🎉 Geschenkpaket aktiviert!\n📦 Paket: <b>{pkg_name}</b>\n🔗 Abo-Link:\n<code>{sub_url}</code>",
    "GIFT_CUSTOM_MSG_LINE": "\n💌 <b>Nachricht des Absenders:</b>\n<i>{msg}</i>",
    "GIFT_RECEIVED_WALLET": (
        "🎁 <b>Sie haben ein Geschenk erhalten!</b>\n\n"
        "👤 Von: <b>{sender}</b>\n"
        "💰 Guthaben: <b>{amount}</b>\n"
        "👛 Neues Guthaben: <b>{balance}</b>{msg_block}"
    ),
    "GIFT_RECEIVED_PACKAGE": (
        "🎁 <b>Sie haben ein VPN-Paket geschenkt bekommen!</b>\n\n"
        "👤 Von: <b>{sender}</b>\n"
        "📦 Paket: <b>{pkg_name}</b>\n"
        "🔗 Abo-Link:\n<code>{sub_url}</code>{msg_block}"
    ),
    "GIFT_CLAIMED_SENDER_NOTIFY": "🎉 Ihr Geschenk <b>#{gift_id}</b> wurde von <b>{recipient}</b> eingelöst!",
    "GIFT_NOT_FOUND": "⚠️ Geschenk nicht gefunden.",
    "GIFT_REGEN_NOT_ALLOWED": "⚠️ Code-Erneuerung ist für dieses Geschenk nicht möglich.",
    "GIFT_REGEN_LOCKED_REDEEMED": "🔒 Dieses Geschenk wurde bereits eingelöst und kann nicht neu erzeugt werden.",
    "GIFT_MINE_EMPTY": "📭 Sie haben noch keine Geschenke gekauft.",
    "GIFT_MINE_LIST": "📋 <b>Meine gekauften Geschenke:</b>\nWählen Sie einen Eintrag für Details oder Code-Erneuerung:",
    "GIFT_ST_REDEEMED": "✅ Eingelöst",
    "GIFT_ST_PENDING": "⏳ Wartet auf Bot-Start des Empfängers",
    "GIFT_ST_EXPIRED": "⌛ Abgelaufen (kostenlos neu erzeugbar)",
    "GIFT_ST_ACTIVE": "🟢 Aktiv (ungenutzt)",
    "GIFT_DETAIL_CARD": (
        "🎁 <b>Geschenk #{gift_id}</b>\n\n"
        "💰 Wert: <b>{amount}</b>\n"
        "📊 Status: <b>{status}</b>{code_block}"
    ),
    "GIFT_REGEN_SUCCESS": (
        "🔄 <b>Neuer Code kostenlos erzeugt! Der alte Code ist ungültig.</b>\n\n"
        "🔑 Neuer Code:\n<code>{code}</code>\n"
        "⏳ Gültig bis: <b>{expires_at}</b>"
    ),
    "BTN_TICKET_NEW": "📝 Support-Ticket öffnen",
    "BTN_TICKET_LIST": "📋 Meine Tickets",
    "BTN_TICKET_REPLY": "💬 Auf Ticket antworten",
    "TICKET_PROMPT_MESSAGE": "📝 Senden Sie Ihre Nachricht, Frage oder einen Screenshot an den Support:",
    "TICKET_PROMPT_REPLY": "💬 Senden Sie Ihre Antwort zu Ticket <b>#T-{ticket_id}</b>:",
    "TICKET_SUBMITTED_OK": "✅ Ihr Ticket <b>#T-{ticket_id}</b> wurde an den Support übermittelt. Die Antwort erscheint direkt hier.",
    "TICKET_LIST_EMPTY": "📭 Sie haben noch keine Support-Tickets.",
    "TICKET_LIST_HEADER": "📋 <b>Ihre Support-Tickets:</b>\n",
    "TICKET_ADMIN_REPLY_HEADER": "👨‍💼 <b>Support-Antwort (Ticket #T-{ticket_id}):</b>",
    "BTN_OPEN_WEBAPP": "🚀 Web-App öffnen",
    "BTN_CUST_APPS": "📱 Apps & Hilfe",
    "BTN_ONE_CLICK_APPS": "⚡ 1-Klick-App-Import",
    "BTN_TUTORIALS_LIST": "📚 Video-Anleitungen",
    "BTN_APP_TG_FILE": "📎 Direkte Datei",
    "APPS_HUB_TITLE": "📱 <b>VPN-Apps & Anleitungen</b>\n\nWählen Sie Ihr Betriebssystem für Downloads und Video-Guides:",
    "APPS_NONE_AVAILABLE": "⚠️ Keine aktiven Apps für diese Plattform verfügbar.",
    "APPS_PLATFORM_LIST": "⬇️ <b>{platform}-Anwendungen</b>\n\nTippen Sie auf eine App für den Download:",
    "APP_FILE_NOT_SET": "⚠️ Noch keine Installationsdatei hinterlegt.",
    "ONE_CLICK_CHOOSE_PLATFORM": "⚡ <b>1-Klick-Import</b>\n\nWählen Sie Ihre Plattform:",
    "ONE_CLICK_APP_PROMPT": "⚡ <b>1-Klick-Import für <code>{name}</code></b>\n\nTippen Sie auf Ihre App für den automatischen Import:\n\n🔗 Abo-Link:\n<code>{sub_url}</code>",
    "TUTORIALS_EMPTY": "📭 Noch keine Anleitungen vorhanden.",
    "TUTORIALS_TITLE": "📚 <b>Video- & Schritt-für-Schritt-Anleitungen</b>\n\nWählen Sie eine Anleitung:",
    "BTN_PAY_MANUAL_CARD": "💳 Banküberweisung (Beleg senden)",
    "PROMPT_CHOOSE_PAYMENT_METHOD": "💳 <b>Zahlungsmethode für {amount} wählen</b>\n\nBitte wählen Sie eine Option:",
    "GW_DISABLED": "⚠️ Dieses Zahlungsgateway ist derzeit deaktiviert.",
    "GW_STARS_INV_TITLE": "Aufladung mit Telegram Stars",
    "GW_STARS_INV_DESC": "Sofortige Gutschrift von {amount} Toman",
    "GW_SMS_CARD_INSTRUCTIONS": (
        "🤖 <b>Auto-SMS Überweisung (24/7 sofort)</b>\n\n"
        "🧾 Rechnung: <code>{ref}</code>\n"
        "💳 Kartennummer:\n<code>{card}</code>\n"
        "👤 Inhaber: <b>{holder}</b>\n\n"
        "⚠️ <b>Bitte überweisen Sie EXAKT folgenden Betrag:</b>\n"
        "💰 Exakter Betrag: <b>{payable} Toman</b>\n"
        "<i>(Gutschrift von {credit} Toman erfolgt automatisch; gültig 30 Min.)</i>"
    ),
    "GW_CRYPTO_DIRECT_INSTRUCTIONS": (
        "🔐 <b>Direkte TON / USDT Einzahlung (0% Gebühr)</b>\n\n"
        "🧾 Rechnung: <code>{ref}</code>\n"
        "🏷 <b>Pflicht-Memo / Kommentar:</b>\n<code>{memo}</code>\n\n"
        "💎 <b>TON ({ton_amount} TON):</b>\n<code>{ton_wallet}</code>\n\n"
        "💵 <b>USDT TRC20 ({usdt_amount} USDT):</b>\n<code>{usdt_wallet}</code>\n\n"
        "<i>⚠️ Memo-Tag zwingend angeben und danach auf Prüfen tippen.</i>"
    ),
    "BTN_GW_CHECK_TON": "🔄 TON-Einzahlung jetzt prüfen",
    "BTN_GW_OPEN_PAY_LINK": "🌐 Online-Zahlung öffnen",
    "GW_PAY_LINK_READY": "🌐 <b>Zahlungslink bereit!</b>\n\n🧾 Rechnung: <code>{ref}</code>\n💰 Betrag: <b>{amount} Toman</b>\n\nNach erfolgreicher Zahlung wird Ihr Guthaben automatisch gutgeschrieben:",
    "GW_TON_VERIFIED_OK": "✅ TON-Zahlung für <code>{ref}</code> bestätigt und gutgeschrieben!",
    "GW_TON_NOT_FOUND_YET": "⏳ Noch keine passende TON-Transaktion gefunden. Bitte in 1 Min. erneut prüfen.",
    "GW_PAYMENT_SUCCESS_USER": "🎉 <b>Online-Zahlung ({ref}) bestätigt!</b>\n\n💰 Gutgeschrieben: <b>{amount}</b>\n👛 Neues Guthaben: <b>{balance}</b>",
}
