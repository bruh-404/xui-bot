import base64
import logging
from datetime import timedelta, timezone
from urllib.parse import quote

import httpx

from bot.db.models import ClientApp, TutorialItem, utc_now
from bot.db.phase4_repository import ClientAppRepository, TutorialRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository

logger = logging.getLogger(__name__)

DEFAULT_APPS: list[dict] = [
    {
        "slug": "v2rayng",
        "name": "v2rayNG",
        "platform": "android",
        "deep_link_template": "v2rayng://install-sub?url={sub_enc}#{name_enc}",
        "source_type": "github",
        "github_repo": "2dust/v2rayNG",
        "asset_keyword": "universal.apk",
        "download_url": "https://github.com/2dust/v2rayNG/releases/latest",
        "store_fallback_url": "https://play.google.com/store/apps/details?id=com.v2ray.ang",
        "sort_order": 1,
    },
    {
        "slug": "hiddify_android",
        "name": "Hiddify",
        "platform": "android",
        "deep_link_template": "hiddify://import/{sub}#{name_enc}",
        "source_type": "github",
        "github_repo": "hiddify/hiddify-app",
        "asset_keyword": "Android-universal.apk",
        "download_url": "https://play.google.com/store/apps/details?id=app.hiddify.com",
        "store_fallback_url": "https://github.com/hiddify/hiddify-app/releases/latest",
        "sort_order": 2,
    },
    {
        "slug": "happ_android",
        "name": "Happ",
        "platform": "android",
        "deep_link_template": "happ://add/{sub}",
        "source_type": "playstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://play.google.com/store/apps/details?id=com.happproxy",
        "store_fallback_url": "https://github.com/Happ-proxy/happ-android/releases/latest",
        "sort_order": 3,
    },
    {
        "slug": "karing_android",
        "name": "Karing",
        "platform": "android",
        "deep_link_template": "karing://install-config?url={sub_enc}&name={name_enc}",
        "source_type": "github",
        "github_repo": "KaringX/karing",
        "asset_keyword": "android_arm.apk",
        "download_url": "https://github.com/KaringX/karing/releases/latest",
        "store_fallback_url": "https://karing.app/en/download/",
        "sort_order": 4,
    },
    {
        "slug": "v2raytun_android",
        "name": "v2RayTun",
        "platform": "android",
        "deep_link_template": "v2raytun://import/{sub}",
        "source_type": "playstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://play.google.com/store/apps/details?id=com.v2raytun.android",
        "store_fallback_url": None,
        "sort_order": 5,
    },
    {
        "slug": "nekobox",
        "name": "NekoBox",
        "platform": "android",
        "deep_link_template": "sn://subscription?url={sub_enc}&name={name_enc}",
        "source_type": "github",
        "github_repo": "MatsuriDayo/NekoBoxForAndroid",
        "asset_keyword": "arm64-v8a.apk",
        "download_url": "https://github.com/MatsuriDayo/NekoBoxForAndroid/releases/latest",
        "store_fallback_url": None,
        "sort_order": 6,
    },
    {
        "slug": "flclash",
        "name": "FlClash",
        "platform": "android",
        "deep_link_template": "clash://install-config?url={sub_enc}&name={name_enc}",
        "source_type": "github",
        "github_repo": "chen08209/FlClash",
        "asset_keyword": "arm64-v8a.apk",
        "download_url": "https://github.com/chen08209/FlClash/releases/latest",
        "store_fallback_url": None,
        "sort_order": 7,
    },
    {
        "slug": "streisand",
        "name": "Streisand",
        "platform": "ios",
        "deep_link_template": "streisand://import/{sub}#{name_enc}",
        "source_type": "appstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://apps.apple.com/app/streisand/id6450534064",
        "store_fallback_url": None,
        "sort_order": 1,
    },
    {
        "slug": "happ_ios",
        "name": "Happ",
        "platform": "ios",
        "deep_link_template": "happ://add/{sub}",
        "source_type": "appstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://apps.apple.com/app/happ-proxy-utility/id6504287215",
        "store_fallback_url": None,
        "sort_order": 2,
    },
    {
        "slug": "v2box",
        "name": "V2Box",
        "platform": "ios",
        "deep_link_template": "v2box://install-sub?url={sub_enc}&name={name_enc}",
        "source_type": "appstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://apps.apple.com/app/v2box-v2ray-client/id6446814690",
        "store_fallback_url": None,
        "sort_order": 3,
    },
    {
        "slug": "shadowrocket",
        "name": "Shadowrocket",
        "platform": "ios",
        "deep_link_template": "sub://{sub_b64}?remark={name_enc}",
        "source_type": "appstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://apps.apple.com/app/shadowrocket/id932747118",
        "store_fallback_url": None,
        "sort_order": 4,
    },
    {
        "slug": "hiddify_ios",
        "name": "Hiddify",
        "platform": "ios",
        "deep_link_template": "hiddify://import/{sub}#{name_enc}",
        "source_type": "appstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://apps.apple.com/app/hiddify-proxy-vpn/id6596777532",
        "store_fallback_url": None,
        "sort_order": 5,
    },
    {
        "slug": "karing_ios",
        "name": "Karing",
        "platform": "ios",
        "deep_link_template": "karing://install-config?url={sub_enc}&name={name_enc}",
        "source_type": "appstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://apps.apple.com/app/karing/id6472431552",
        "store_fallback_url": None,
        "sort_order": 6,
    },
    {
        "slug": "v2raytun_ios",
        "name": "v2RayTun",
        "platform": "ios",
        "deep_link_template": "v2raytun://import/{sub}",
        "source_type": "appstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://apps.apple.com/app/v2raytun/id6476628951",
        "store_fallback_url": None,
        "sort_order": 7,
    },
    {
        "slug": "foxray",
        "name": "FoXray",
        "platform": "ios",
        "deep_link_template": "foxray://yiguo.dev/sub/add/?url={sub_b64}&name={name_enc}",
        "source_type": "appstore",
        "github_repo": None,
        "asset_keyword": None,
        "download_url": "https://apps.apple.com/app/foxray/id6448898396",
        "store_fallback_url": None,
        "sort_order": 8,
    },
    {
        "slug": "hiddify_desktop",
        "name": "Hiddify Desktop",
        "platform": "desktop",
        "deep_link_template": "hiddify://import/{sub}#{name_enc}",
        "source_type": "github",
        "github_repo": "hiddify/hiddify-app",
        "asset_keyword": "Windows-Setup",
        "download_url": "https://github.com/hiddify/hiddify-app/releases/latest",
        "store_fallback_url": None,
        "sort_order": 1,
    },
    {
        "slug": "v2rayn",
        "name": "v2rayN (Windows)",
        "platform": "desktop",
        "deep_link_template": "v2rayng://install-sub?url={sub_enc}#{name_enc}",
        "source_type": "github",
        "github_repo": "2dust/v2rayN",
        "asset_keyword": "windows-64-SelfContained.zip",
        "download_url": "https://github.com/2dust/v2rayN/releases/latest",
        "store_fallback_url": None,
        "sort_order": 2,
    },
    {
        "slug": "happ_desktop",
        "name": "Happ Desktop",
        "platform": "desktop",
        "deep_link_template": "happ://add/{sub}",
        "source_type": "github",
        "github_repo": "Happ-proxy/happ-desktop",
        "asset_keyword": "setup",
        "download_url": "https://github.com/Happ-proxy/happ-desktop/releases/latest",
        "store_fallback_url": None,
        "sort_order": 3,
    },
    {
        "slug": "clash_verge",
        "name": "Clash Verge Rev",
        "platform": "desktop",
        "deep_link_template": "clash://install-config?url={sub_enc}&name={name_enc}",
        "source_type": "github",
        "github_repo": "clash-verge-rev/clash-verge-rev",
        "asset_keyword": "x64-setup.exe",
        "download_url": "https://github.com/clash-verge-rev/clash-verge-rev/releases/latest",
        "store_fallback_url": None,
        "sort_order": 4,
    },
    {
        "slug": "karing_desktop",
        "name": "Karing Desktop",
        "platform": "desktop",
        "deep_link_template": "karing://install-config?url={sub_enc}&name={name_enc}",
        "source_type": "github",
        "github_repo": "KaringX/karing",
        "asset_keyword": "windows_x64",
        "download_url": "https://github.com/KaringX/karing/releases/latest",
        "store_fallback_url": None,
        "sort_order": 5,
    },
]

DEFAULT_TUTORIALS: list[dict] = [
    {
        "slug": "v2rayng",
        "platform": "android",
        "app_slug": "v2rayng",
        "title_fa": "📱 آموزش اتصال با v2rayNG (اندروید)",
        "title_en": "📱 v2rayNG Setup Guide (Android)",
        "title_de": "📱 v2rayNG Einrichtung (Android)",
        "body_fa": (
            "1️⃣ اپلیکیشن <b>v2rayNG</b> را نصب کنید.\n"
            "2️⃣ در ربات یا وب‌اپ روی <b>⚡ اتصال یک‌کلیکی به v2rayNG</b> بزنید (یا لینک اشتراک را کپی کنید و در برنامه از منو ← تنظیمات اشتراک ← + اضافه کنید).\n"
            "3️⃣ از منوی بالا سمت راست گزینه <b>بروزرسانی اشتراک</b> را بزنید.\n"
            "4️⃣ یکی از سرورها را انتخاب کرده و دکمه <b>اتصال (V)</b> پایین صفحه را لمس کنید."
        ),
        "body_en": (
            "1️⃣ Install <b>v2rayNG</b> on Android.\n"
            "2️⃣ Tap <b>⚡ 1-Click Import to v2rayNG</b> in the Bot or Web App (or copy your Subscription URL and add it under Subscription Group Setting).\n"
            "3️⃣ Tap the top-right menu → <b>Update Subscription</b>.\n"
            "4️⃣ Select a server and press the circular <b>Connect</b> button."
        ),
        "body_de": (
            "1️⃣ Installieren Sie <b>v2rayNG</b> auf Android.\n"
            "2️⃣ Tippen Sie auf <b>⚡ 1-Klick-Import in v2rayNG</b> (oder kopieren Sie den Abo-Link in die Abo-Einstellungen).\n"
            "3️⃣ Oben rechts auf <b>Abonnement aktualisieren</b> tippen.\n"
            "4️⃣ Server wählen und unten auf <b>Verbinden</b> tippen."
        ),
        "media_type": "video",
        "local_media_path": "assets/tutorials/v2rayng.mp4",
        "sort_order": 1,
    },
    {
        "slug": "hiddify",
        "platform": "android",
        "app_slug": "hiddify_android",
        "title_fa": "🚀 آموزش اتصال با Hiddify (اندروید / آیفون / ویندوز)",
        "title_en": "🚀 Hiddify Setup Guide (All Platforms)",
        "title_de": "🚀 Hiddify Anleitung (Alle Geräte)",
        "body_fa": (
            "1️⃣ برنامه <b>Hiddify</b> را نصب و اجرا کنید.\n"
            "2️⃣ روی <b>⚡ اتصال یک‌کلیکی به Hiddify</b> بزنید تا پروفایل خودکار اضافه شود (یا دکمه + ← افزودن از کلیپ‌بورد را بزنید).\n"
            "3️⃣ دکمه بزرگ <b>اتصال (Tap to Connect)</b> وسط صفحه را لمس کنید."
        ),
        "body_en": (
            "1️⃣ Install and open <b>Hiddify</b>.\n"
            "2️⃣ Tap <b>⚡ 1-Click Import to Hiddify</b> (or press + → Add from Clipboard).\n"
            "3️⃣ Tap the large central <b>Connect</b> button."
        ),
        "body_de": (
            "1️⃣ Installieren und öffnen Sie <b>Hiddify</b>.\n"
            "2️⃣ Tippen Sie auf <b>⚡ 1-Klick-Import in Hiddify</b> (oder + → Aus Zwischenablage).\n"
            "3️⃣ Tippen Sie auf den großen <b>Verbinden</b>-Button."
        ),
        "media_type": "video",
        "local_media_path": "assets/tutorials/hiddify.mp4",
        "sort_order": 2,
    },
    {
        "slug": "streisand",
        "platform": "ios",
        "app_slug": "streisand",
        "title_fa": "🍏 آموزش اتصال با Streisand (آیفون / آیپد)",
        "title_en": "🍏 Streisand Setup Guide (iOS)",
        "title_de": "🍏 Streisand Anleitung (iOS)",
        "body_fa": (
            "1️⃣ برنامه <b>Streisand</b> را از App Store نصب کنید.\n"
            "2️⃣ روی دکمه <b>⚡ اتصال یک‌کلیکی به Streisand</b> بزنید (یا لینک اشتراک را کپی کرده و در برنامه + ← Import from Clipboard بزنید).\n"
            "3️⃣ دسترسی VPN آیفون را Allow کنید و کلید اتصال را روشن نمایید."
        ),
        "body_en": (
            "1️⃣ Install <b>Streisand</b> from the App Store.\n"
            "2️⃣ Tap <b>⚡ 1-Click Import to Streisand</b> (or tap + → Import from Clipboard).\n"
            "3️⃣ Allow the iOS VPN permission and toggle Connect ON."
        ),
        "body_de": (
            "1️⃣ Installieren Sie <b>Streisand</b> aus dem App Store.\n"
            "2️⃣ Tippen Sie auf <b>⚡ 1-Klick-Import in Streisand</b> (oder + → Import from Clipboard).\n"
            "3️⃣ VPN-Berechtigung erlauben und verbinden."
        ),
        "media_type": "video",
        "local_media_path": "assets/tutorials/streisand.mp4",
        "sort_order": 3,
    },
    {
        "slug": "happ",
        "platform": "ios",
        "app_slug": "happ_ios",
        "title_fa": "⚡ آموزش اتصال با Happ (آیفون و اندروید)",
        "title_en": "⚡ Happ Proxy Setup Guide (iOS & Android)",
        "title_de": "⚡ Happ Proxy Anleitung (iOS & Android)",
        "body_fa": (
            "1️⃣ اپلیکیشن <b>Happ</b> را از App Store یا Google Play نصب کنید.\n"
            "2️⃣ روی <b>⚡ اتصال یک‌کلیکی به Happ</b> بزنید تا اشتراک شما به‌صورت خودکار وارد برنامه شود.\n"
            "3️⃣ یکی از سرورهای لیست را انتخاب کرده و دکمه اتصال را بزنید."
        ),
        "body_en": (
            "1️⃣ Install <b>Happ</b> from App Store or Google Play.\n"
            "2️⃣ Tap <b>⚡ 1-Click Import to Happ</b> to import automatically.\n"
            "3️⃣ Pick a server and press Connect."
        ),
        "body_de": (
            "1️⃣ Installieren Sie <b>Happ</b> aus App Store oder Google Play.\n"
            "2️⃣ Tippen Sie auf <b>⚡ 1-Klick-Import in Happ</b>.\n"
            "3️⃣ Server auswählen und verbinden."
        ),
        "media_type": "video",
        "local_media_path": "assets/tutorials/happ.mp4",
        "sort_order": 4,
    },
    {
        "slug": "v2rayn",
        "platform": "desktop",
        "app_slug": "v2rayn",
        "title_fa": "💻 آموزش اتصال با v2rayN (ویندوز)",
        "title_en": "💻 v2rayN Setup Guide (Windows)",
        "title_de": "💻 v2rayN Anleitung (Windows)",
        "body_fa": (
            "1️⃣ آخرین نسخه <b>v2rayN</b> را دانلود و از حالت فشرده خارج کنید و فایل <code>v2rayN.exe</code> را اجرا نمایید.\n"
            "2️⃣ لینک اشتراک خود را کپی کنید، در برنامه کلید <code>Ctrl+V</code> را بزنید (یا از منو Subscriptions ← Subscription Group Setting اضافه کنید).\n"
            "3️⃣ گزینه <b>Update subscription without proxy</b> را بزنید و پایین صفحه حالت را روی <b>Set system proxy</b> بگذارید."
        ),
        "body_en": (
            "1️⃣ Download and extract <b>v2rayN</b>, then launch <code>v2rayN.exe</code>.\n"
            "2️⃣ Copy your Subscription URL and press <code>Ctrl+V</code> in v2rayN (or add via Subscription Group Setting).\n"
            "3️⃣ Update subscription and set bottom mode to <b>Set system proxy</b>."
        ),
        "body_de": (
            "1️⃣ Laden und entpacken Sie <b>v2rayN</b> und starten Sie <code>v2rayN.exe</code>.\n"
            "2️⃣ Abo-Link kopieren und mit <code>Ctrl+V</code> einfügen.\n"
            "3️⃣ Abo aktualisieren und unten <b>Set system proxy</b> aktivieren."
        ),
        "media_type": "video",
        "local_media_path": "assets/tutorials/v2rayn.mp4",
        "sort_order": 5,
    },
]


def build_app_deep_link(app: ClientApp, sub_url: str, profile_name: str = "VPN") -> str | None:
    tpl = (app.deep_link_template or "").strip()
    if not tpl or not sub_url:
        return None
    sub_enc = quote(sub_url, safe="")
    name_enc = quote(profile_name, safe="")
    sub_b64 = base64.urlsafe_b64encode(sub_url.encode("utf-8")).decode("ascii").rstrip("=")
    return tpl.format(
        sub=sub_url,
        sub_enc=sub_enc,
        name=profile_name,
        name_enc=name_enc,
        sub_b64=sub_b64,
    )


def build_one_click_url(
    webapp_base_url: str | None, app_slug: str, sub_url: str, profile_name: str = "VPN"
) -> str | None:
    base = (webapp_base_url or "").strip().rstrip("/")
    if not base:
        return None
    return f"{base}/open/{quote(app_slug)}?u={quote(sub_url, safe='')}&n={quote(profile_name, safe='')}"


class AppsTutorialsService:
    def __init__(self, db_manager: DatabaseManager, default_webapp_url: str = ""):
        self.db_manager = db_manager
        self.default_webapp_url = default_webapp_url.rstrip("/")

    async def get_effective_webapp_url(self) -> str:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            custom = (s.webapp_public_url or "").strip().rstrip("/")
        return custom or self.default_webapp_url

    async def ensure_defaults(self) -> None:
        async with self.db_manager.session() as session:
            app_repo = ClientAppRepository(session)
            for item in DEFAULT_APPS:
                existing = await app_repo.get_by_slug(item["slug"])
                if existing is None:
                    await app_repo.create(**item)
            tut_repo = TutorialRepository(session)
            for item in DEFAULT_TUTORIALS:
                existing = await tut_repo.get_by_slug(item["slug"])
                if existing is None:
                    await tut_repo.create(**item)

    async def refresh_links(self, force: bool = False) -> dict:
        now = utc_now()
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            if not force:
                if not s.apps_auto_update_enabled:
                    return {"skipped": True, "updated": 0, "checked": 0}
                interval = timedelta(hours=max(1, int(s.apps_auto_update_hours or 24)))
                if s.apps_last_checked_at is not None:
                    last = (
                        s.apps_last_checked_at.replace(tzinfo=timezone.utc)
                        if s.apps_last_checked_at.tzinfo is None
                        else s.apps_last_checked_at
                    )
                    if (now - last) < interval:
                        return {"skipped": True, "updated": 0, "checked": 0}
            apps = await ClientAppRepository(session).list_all(active_only=False)

        updated = 0
        checked = 0
        failed: list[str] = []

        async with httpx.AsyncClient(
            timeout=12.0,
            follow_redirects=True,
            headers={"User-Agent": "xui-bot-updater/1.0"},
        ) as client:
            for app in apps:
                checked += 1
                new_url = app.download_url
                new_ver = app.latest_version
                ok = True
                try:
                    if app.source_type == "github" and app.github_repo:
                        api_url = f"https://api.github.com/repos/{app.github_repo}/releases/latest"
                        resp = await client.get(api_url)
                        if resp.status_code == 200:
                            payload = resp.json()
                            tag = str(payload.get("tag_name") or "").strip()
                            if tag:
                                new_ver = tag
                            assets = payload.get("assets") or []
                            kw = (app.asset_keyword or "").lower()
                            matched_url = None
                            if kw:
                                for asset in assets:
                                    aname = str(asset.get("name") or "").lower()
                                    if kw in aname:
                                        matched_url = str(asset.get("browser_download_url") or "")
                                        break
                            if not matched_url and assets:
                                for asset in assets:
                                    aname = str(asset.get("name") or "").lower()
                                    if aname.endswith((".apk", ".exe", ".zip", ".dmg")):
                                        matched_url = str(asset.get("browser_download_url") or "")
                                        break
                            if matched_url:
                                new_url = matched_url
                            elif payload.get("html_url"):
                                new_url = str(payload["html_url"])
                        else:
                            ok = False
                    else:
                        head = await client.head(app.download_url)
                        if head.status_code >= 400:
                            get_r = await client.get(app.download_url)
                            ok = get_r.status_code < 400
                        else:
                            ok = True
                except Exception as e:
                    logger.debug("App link check failed for %s: %s", app.slug, e)
                    ok = False

                if not ok:
                    failed.append(app.name)
                if new_url != app.download_url or new_ver != app.latest_version:
                    updated += 1
                async with self.db_manager.session() as session:
                    await ClientAppRepository(session).update(
                        app.id,
                        download_url=new_url,
                        latest_version=new_ver,
                        last_status_ok=ok,
                        last_checked_at=now,
                    )

        async with self.db_manager.session() as session:
            await BotSettingsRepository(session).update(apps_last_checked_at=now)

        return {"skipped": False, "updated": updated, "checked": checked, "failed": failed}

    async def get_tutorial_localized(self, item: TutorialItem, lang: str = "fa") -> tuple[str, str]:
        if lang == "en":
            return item.title_en or item.title_fa, item.body_en or item.body_fa
        if lang == "de":
            return item.title_de or item.title_en or item.title_fa, (
                item.body_de or item.body_en or item.body_fa
            )
        return item.title_fa, item.body_fa
