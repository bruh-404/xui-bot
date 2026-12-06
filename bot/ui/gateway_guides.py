import io

from PIL import Image, ImageDraw, ImageFont

GATEWAY_META: dict[str, dict] = {
    "stars": {
        "title_fa": "⭐ Telegram Stars (استارز تلگرام)",
        "title_en": "⭐ Telegram Stars",
        "title_de": "⭐ Telegram Stars",
        "accent": (245, 178, 36),
        "steps_en": [
            "1. Native Telegram Bot API payment (currency = XTR)",
            "2. No external website, API key, or KYC required!",
            "3. Set Toman rate per 1 Star (e.g. 1,500 Toman)",
            "4. Toggle ON -> instant auto-credit after payment",
        ],
        "guide_fa": (
            "⭐ <b>راهنمای فعال‌سازی درگاه Telegram Stars</b>\n\n"
            "این درگاه کاملاً بومی داخل خود تلگرام است و به <b>هیچ ثبت‌نام، کلید API یا احراز هویت خارجی نیاز ندارد</b>:\n\n"
            "1️⃣ روی دکمه <b>«💱 تنظیم نرخ هر ۱ استار»</b> بزنید و معادل تومانی هر استار را مشخص کنید (مثلاً <code>1500</code> تومان).\n"
            "2️⃣ دکمه <b>«🟢 فعال‌سازی درگاه»</b> را بزنید.\n"
            "3️⃣ از همین لحظه کاربران (مخصوصاً کاربران خارج از ایران) می‌توانند با Apple Pay / Google Pay / Fragment به‌صورت آنی کیف پول را شارژ کنند و موجودی خودکار واریز می‌شود."
        ),
    },
    "oxapay": {
        "title_fa": "💎 OxaPay (درگاه کریپتو USDT / TON / TRX)",
        "title_en": "💎 OxaPay Crypto",
        "title_de": "💎 OxaPay Krypto",
        "accent": (56, 189, 248),
        "steps_en": [
            "1. Open oxapay.com -> Merchant API -> Create Merchant Key",
            "2. Copy your Merchant API Key into Bot Admin Panel",
            "3. Webhook URL is sent automatically per invoice:",
            "   {base}/webhooks/oxapay",
        ],
        "guide_fa": (
            "💎 <b>راهنمای فعال‌سازی درگاه کریپتو OxaPay</b>\n\n"
            "پشتیبانی از USDT (TRC20/TON/BEP20)، TON، TRX، BTC و LTC با تایید خودکار و بدون نیاز به KYC سخت‌گیرانه:\n\n"
            "1️⃣ وارد سایت <code>oxapay.com</code> شوید و حساب بسازید.\n"
            "2️⃣ از منوی <b>Merchant API</b> یک کلید جدید (<code>Merchant API Key</code>) بسازید و کپی کنید.\n"
            "3️⃣ در همین صفحه روی <b>«🔑 تنظیم کلید Merchant»</b> بزنید و کلید را ارسال کنید.\n"
            "4️⃣ آدرس Webhook زیر به‌طور خودکار هنگام ساخت فاکتور به OxaPay ارسال می‌شود:\n"
            "<code>{base}/webhooks/oxapay</code>\n"
            "5️⃣ درگاه را <b>🟢 فعال</b> کنید (تبدیل مبلغ بر اساس نرخ دلار تنظیم‌شده در ربات انجام می‌شود)."
        ),
    },
    "nowpayments": {
        "title_fa": "🪙 NOWPayments (درگاه کریپتو بین‌المللی)",
        "title_en": "🪙 NOWPayments Crypto",
        "title_de": "🪙 NOWPayments Krypto",
        "accent": (99, 102, 241),
        "steps_en": [
            "1. Open account.nowpayments.io -> Settings -> API Keys",
            "2. Create API Key & IPN Secret Key in Store Settings",
            "3. Set IPN Callback URL:",
            "   {base}/webhooks/nowpayments",
        ],
        "guide_fa": (
            "🪙 <b>راهنمای فعال‌سازی درگاه NOWPayments</b>\n\n"
            "1️⃣ در سایت <code>nowpayments.io</code> ثبت‌نام و آدرس کیف پول مقصد خود را در Store Settings ثبت کنید.\n"
            "2️⃣ از بخش <b>Settings → API Keys</b> یک <code>API Key</code> بسازید و اینجا وارد کنید.\n"
            "3️⃣ از بخش <b>Store Settings → IPN Secret Key</b> کلید IPN را بسازید و اینجا وارد کنید.\n"
            "4️⃣ آدرس IPN Callback را روی مقدار زیر تنظیم کنید:\n"
            "<code>{base}/webhooks/nowpayments</code>\n"
            "5️⃣ درگاه را <b>🟢 فعال</b> کنید."
        ),
    },
    "crypto_direct": {
        "title_fa": "🔐 واریز مستقیم TON / USDT (کارمزد صفر)",
        "title_en": "🔐 Direct TON / USDT",
        "title_de": "🔐 Direkt TON / USDT",
        "accent": (16, 185, 129),
        "steps_en": [
            "1. Enter your personal TON Wallet address (Tonkeeper/MyTonWallet)",
            "2. Optional: enter USDT TRC20 address for manual/auto tracking",
            "3. Set TON to Toman rate (e.g. 250,000 Toman)",
            "4. Customers pay with unique Memo Tag -> instant verification",
        ],
        "guide_fa": (
            "🔐 <b>راهنمای فعال‌سازی واریز مستقیم TON / USDT</b>\n\n"
            "بدون هیچ درگاه واسط، بدون کارمزد اضافه و بدون ریسک مسدودی:\n\n"
            "1️⃣ آدرس کیف پول <b>TON</b> خود (مثلاً از Tonkeeper) را در بخش «💎 آدرس کیف پول TON» وارد کنید.\n"
            "2️⃣ (اختیاری) آدرس کیف پول <b>USDT TRC20</b> خود را ثبت کنید.\n"
            "3️⃣ نرخ تومانی هر ۱ TON را تنظیم نمایید.\n"
            "4️⃣ هنگام پرداخت، ربات برای هر فاکتور یک <b>تگ یکتا (Memo/Comment)</b> می‌سازد و با زدن دکمه بررسی تراکنش توسط کاربر، واریز روی بلاک‌چین TON به‌صورت خودکار چک و تایید می‌شود."
        ),
    },
    "zibal": {
        "title_fa": "🇮🇷 درگاه ریالی زیبال (Zibal)",
        "title_en": "🇮🇷 Zibal Gateway (IRR)",
        "title_de": "🇮🇷 Zibal Gateway (IRR)",
        "accent": (59, 130, 246),
        "steps_en": [
            "1. Register at panel.zibal.ir & get your Merchant ID",
            "2. Enter Merchant ID in Bot Admin Panel (or 'zibal' for sandbox)",
            "3. Callback URL is handled automatically:",
            "   {base}/webhooks/zibal",
        ],
        "guide_fa": (
            "🇮🇷 <b>راهنمای فعال‌سازی درگاه ریالی زیبال (Zibal)</b>\n\n"
            "1️⃣ وارد پنل <code>panel.zibal.ir</code> شوید و کد مرچنت (<code>Merchant ID</code>) خود را کپی کنید.\n"
            "   <i>(برای تست سندباکس می‌توانید مقدار <code>zibal</code> را وارد کنید.)</i>\n"
            "2️⃣ در همین بخش روی <b>«🔑 تنظیم Merchant»</b> بزنید و کد را ارسال کنید.\n"
            "3️⃣ آدرس بازگشت زیر به‌طور خودکار تنظیم شده است:\n"
            "<code>{base}/webhooks/zibal</code>\n"
            "4️⃣ درگاه را <b>🟢 فعال</b> کنید. مبالغ تومانی خودکار ×۱۰ به ریال تبدیل و پس از تایید، کیف پول شارژ می‌شود."
        ),
    },
    "zarinpal": {
        "title_fa": "🟡 درگاه ریالی زرین‌پال (ZarinPal)",
        "title_en": "🟡 ZarinPal Gateway (IRR)",
        "title_de": "🟡 ZarinPal Gateway (IRR)",
        "accent": (234, 179, 8),
        "steps_en": [
            "1. Open next.zarinpal.com -> Terminals -> Copy 36-char Merchant ID",
            "2. Paste your Merchant ID in Bot Admin Panel",
            "3. Callback URL is handled automatically:",
            "   {base}/webhooks/zarinpal",
        ],
        "guide_fa": (
            "🟡 <b>راهنمای فعال‌سازی درگاه ریالی زرین‌پال (ZarinPal)</b>\n\n"
            "1️⃣ وارد پنل <code>next.zarinpal.com</code> شوید و کد ۳۶ کاراکتری درگاه (<code>Merchant ID</code>) را کپی کنید.\n"
            "2️⃣ روی <b>«🔑 تنظیم Merchant»</b> بزنید و کد را ارسال نمایید.\n"
            "3️⃣ آدرس بازگشت خودکار:\n"
            "<code>{base}/webhooks/zarinpal</code>\n"
            "4️⃣ درگاه را <b>🟢 فعال</b> کنید."
        ),
    },
    "sms_card": {
        "title_fa": "🤖 کارت‌به‌کارت خودکار پیامکی (۲۴ ساعته)",
        "title_en": "🤖 Auto-SMS Card-to-Card",
        "title_de": "🤖 Auto-SMS Überweisung",
        "accent": (236, 72, 153),
        "steps_en": [
            "1. Install 'SMS Forwarder' on Android phone receiving Bank SMS",
            "2. Create Rule: Filter Bank Sender -> HTTP POST JSON to:",
            "   {base}/webhooks/sms-card",
            "3. Header: X-SMS-Secret: {secret} | Body: text=%msg%",
        ],
        "guide_fa": (
            "🤖 <b>راهنمای فعال‌سازی کارت‌به‌کارت خودکار با پیامک بانکی</b>\n\n"
            "این روش <b>بدون نیاز به شاپرک و اینماد</b>، کارت‌به‌کارت را ۲۴ ساعته کاملاً خودکار می‌کند:\n\n"
            "1️⃣ ابتدا شماره کارت بانکی خود را در تنظیمات فروشگاه ثبت کنید.\n"
            "2️⃣ روی گوشی اندرویدی که پیامک واریز بانک می‌آید، برنامه رایگان <b>SMS Forwarder</b> (یا MacroDroid) نصب کنید.\n"
            "3️⃣ یک قانون فوروارد HTTP POST با مشخصات زیر بسازید:\n"
            "• <b>URL:</b> <code>{base}/webhooks/sms-card</code>\n"
            "• <b>Header:</b> <code>X-SMS-Secret: {secret}</code>\n"
            '• <b>Body (JSON):</b> <code>{{"text": "%msg%"}}</code>\n'
            "4️⃣ وقتی کاربر این روش را می‌زند، ربات مبلغ یکتایی (مثلاً <code>150,037 تومان</code>) می‌دهد؛ به‌محض واریز و دریافت پیامک بانک، ربات مبلغ دقیق را تشخیص داده و کیف پول را <b>آنی شارژ</b> می‌کند!"
        ),
    },
}


def _load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def render_gateway_guide_png(
    gateway_key: str, webapp_base: str = "https://your-domain.com", sms_secret: str = "SECRET"
) -> bytes:
    meta = GATEWAY_META.get(gateway_key, GATEWAY_META["stars"])
    accent = meta["accent"]
    w, h = 920, 540
    img = Image.new("RGB", (w, h), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    for y in range(h):
        ratio = y / h
        r = int(15 + 12 * ratio)
        g = int(23 + 18 * ratio)
        b = int(42 + 28 * ratio)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    draw.rounded_rectangle(
        [(28, 24), (w - 28, h - 24)], radius=24, fill=(22, 33, 56), outline=accent, width=3
    )
    draw.rounded_rectangle([(28, 24), (w - 28, 114)], radius=24, fill=accent)
    draw.rectangle([(28, 86), (w - 28, 114)], fill=accent)

    f_title = _load_font(28)
    f_sub = _load_font(18)
    f_step = _load_font(20)
    f_small = _load_font(16)

    clean_title = "".join(c for c in meta["title_en"] if ord(c) < 128).strip()
    draw.text((56, 44), f"SETUP GUIDE  |  {clean_title.upper()}", fill=(15, 23, 42), font=f_title)
    draw.text(
        (56, 82), "xui-bot Modular Payment Gateway Configuration", fill=(30, 41, 59), font=f_sub
    )

    base = (webapp_base or "https://your-domain.com").rstrip("/")
    y_pos = 148
    for idx, raw_step in enumerate(meta["steps_en"], start=1):
        line = raw_step.format(base=base, secret=sms_secret or "AUTO_GENERATED")
        draw.rounded_rectangle(
            [(52, y_pos), (w - 52, y_pos + 68)],
            radius=14,
            fill=(30, 45, 74),
            outline=(51, 65, 85),
            width=2,
        )
        draw.ellipse([(68, y_pos + 16), (104, y_pos + 52)], fill=accent)
        draw.text((80, y_pos + 23), str(idx), fill=(15, 23, 42), font=f_sub)
        draw.text((122, y_pos + 22), line[:74], fill=(241, 245, 249), font=f_step)
        y_pos += 84

    draw.text(
        (56, h - 54),
        f"Server Endpoint: {base}   |   Toggle ON/OFF anytime in Admin Panel",
        fill=(148, 163, 184),
        font=f_small,
    )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
