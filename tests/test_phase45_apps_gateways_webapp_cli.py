import hashlib
import hmac
import json
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import urlencode

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient

from bot.db.phase4_repository import ClientAppRepository, TutorialRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository, CustomerRepository
from bot.services.apps_tutorials import (
    AppsTutorialsService,
    build_app_deep_link,
    build_one_click_url,
)
from bot.services.backup import BackupService
from bot.services.discounts import DiscountService
from bot.services.gateways import PaymentGatewayService, parse_bank_sms_amount_toman
from bot.services.gifts import GiftService
from bot.services.store import StoreService
from bot.services.support_crm import SupportCRMService
from bot.services.users import UserService
from bot.services.wallet import WalletService
from bot.ui.gateway_guides import GATEWAY_META, render_gateway_guide_png
from bot.webapp.auth import verify_telegram_init_data
from bot.webapp.server import create_webapp
from scripts.cli import read_env_map, update_env_values


def _make_signed_init_data(bot_token: str, user_id: int, username: str = "tester") -> str:
    user_json = json.dumps(
        {"id": user_id, "first_name": "Test", "last_name": "User", "username": username},
        separators=(",", ":"),
    )
    pairs = {"auth_date": str(int(time.time())), "query_id": "AAHdF6IQ", "user": user_json}
    data_check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    h = hmac.new(secret, data_check.encode("utf-8"), hashlib.sha256).hexdigest()
    pairs["hash"] = h
    return urlencode(pairs)


@pytest_asyncio.fixture
async def phase45_env(tmp_path):
    db_path = tmp_path / "phase45_test.db"
    db = DatabaseManager(f"sqlite:///{db_path}")
    await db.init_db(super_admin_id=999)

    bot = AsyncMock()
    bot.send_message = AsyncMock(return_value=SimpleNamespace(message_id=101))
    panel_client = MagicMock()
    panel_client.base_url = "https://panel.example.com"
    panel_client.adapter = AsyncMock()
    panel_client.get_adapter = AsyncMock(return_value=panel_client.adapter)

    user_service = UserService(db_manager=db, panel_client=panel_client)
    discount_service = DiscountService(db_manager=db, bot=bot)
    store_service = StoreService(
        db_manager=db,
        user_service=user_service,
        discount_service=discount_service,
        super_admin_id=999,
        bot=bot,
    )
    gift_service = GiftService(db_manager=db, store_service=store_service, bot=bot)
    apps_service = AppsTutorialsService(
        db_manager=db, default_webapp_url="https://workingserverpro.my.id:2083"
    )
    await apps_service.ensure_defaults()
    crm_service = SupportCRMService(db_manager=db, bot=bot)
    wallet_service = WalletService(db_manager=db, bot=bot, support_crm_service=crm_service)
    gateway_service = PaymentGatewayService(
        db_manager=db,
        bot=bot,
        support_crm_service=crm_service,
        default_webapp_url="https://workingserverpro.my.id:2083",
    )
    backup_service = BackupService(db_manager=db, panel_client=panel_client, bot=bot)

    settings = SimpleNamespace(
        bot_token="123456:TEST_BOT_TOKEN_FOR_WEBAPP_HMAC",
        super_admin_id=999,
        webapp_url="https://workingserverpro.my.id:2083",
    )
    web_app = create_webapp(
        {
            "settings": settings,
            "bot": bot,
            "db_manager": db,
            "panel_client": panel_client,
            "user_service": user_service,
            "discount_service": discount_service,
            "wallet_service": wallet_service,
            "store_service": store_service,
            "gift_service": gift_service,
            "apps_service": apps_service,
            "gateway_service": gateway_service,
            "backup_service": backup_service,
            "support_crm_service": crm_service,
        }
    )
    yield {
        "db": db,
        "bot": bot,
        "apps": apps_service,
        "gateways": gateway_service,
        "settings": settings,
        "web_app": web_app,
    }
    await db.close()


@pytest.mark.asyncio
async def test_apps_catalog_deep_links_and_tutorial_videos(phase45_env):
    db = phase45_env["db"]
    async with db.session() as session:
        apps = await ClientAppRepository(session).list_all(active_only=True)
        tuts = await TutorialRepository(session).list_all(active_only=True)
    assert len(apps) >= 18
    assert len(tuts) >= 5

    by_slug = {a.slug: a for a in apps}
    sub = "https://sub.example.com/abc123"
    assert build_app_deep_link(by_slug["v2rayng"], sub, "MyVPN").startswith("v2rayng://install-sub")
    assert build_app_deep_link(by_slug["hiddify_android"], sub, "MyVPN").startswith(
        "hiddify://import/"
    )
    assert build_app_deep_link(by_slug["streisand"], sub, "MyVPN").startswith("streisand://import/")
    assert build_app_deep_link(by_slug["happ_ios"], sub, "MyVPN") == f"happ://add/{sub}"
    assert build_app_deep_link(by_slug["shadowrocket"], sub, "MyVPN").startswith("sub://")

    redir = build_one_click_url("https://workingserverpro.my.id:2083", "v2rayng", sub, "MyVPN")
    assert redir.startswith("https://workingserverpro.my.id:2083/open/v2rayng?u=")

    root = Path(__file__).resolve().parents[1]
    for slug in ("v2rayng", "hiddify", "streisand", "happ", "v2rayn"):
        mp4 = root / "assets" / "tutorials" / f"{slug}.mp4"
        assert mp4.exists()
        assert b"ftyp" in mp4.read_bytes()[:32]


@pytest.mark.asyncio
async def test_gateways_sms_parser_hmac_webhooks_and_visual_guides(phase45_env):
    db = phase45_env["db"]
    gw = phase45_env["gateways"]

    assert parse_bank_sms_amount_toman("بانک ملت\nواریز: ۱,۵۰۰,۳۷۰ ریال\nمانده: 5000000") == 150037
    assert parse_bank_sms_amount_toman("واریز مبلغ 200,045 تومان به حساب شما") == 200045
    assert parse_bank_sms_amount_toman("برداشت: 500,000 ریال از حساب شما") is None

    for key in GATEWAY_META:
        png = render_gateway_guide_png(key, webapp_base="https://workingserverpro.my.id:2083")
        assert png.startswith(b"\x89PNG\r\n\x1a\n")
        assert len(png) > 3000

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(7001, "buyer7", "Buyer")
        await BotSettingsRepository(session).update(
            card_number="6037-9975-0000-1111",
            card_holder_name="Admin",
            gw_sms_card_enabled=True,
            gw_sms_secret="supersecret123",
            gw_stars_enabled=True,
            gw_stars_rate_toman=2000,
            gw_oxapay_enabled=True,
            gw_oxapay_merchant_key="OXA_KEY_TEST",
        )

    stars_res = await gw.create_invoice(7001, "stars", 50000)
    assert stars_res["stars_amount"] == 25

    sms_res = await gw.create_invoice(7001, "sms_card", 100000)
    payable = sms_res["payable_amount_toman"]
    assert 100013 <= payable <= 100987

    bad_ok, bad_st = await gw.handle_sms_card_webhook("wrong", f"واریز: {payable * 10:,} ریال")
    assert bad_ok is False and bad_st == "unauthorized"

    ok, _ = await gw.handle_sms_card_webhook("supersecret123", f"واریز: {payable * 10:,} ریال")
    assert ok is True
    async with db.session() as session:
        c = await CustomerRepository(session).get_by_id(7001)
        assert c.wallet_balance == 100000

    ok_dup, _ = await gw.handle_sms_card_webhook("supersecret123", f"واریز: {payable * 10:,} ریال")
    assert ok_dup is False


def test_webapp_endpoints_auth_redirector_and_cli_env(phase45_env, tmp_path):
    settings = phase45_env["settings"]
    client = TestClient(phase45_env["web_app"])

    assert client.get("/health").json()["ok"] is True
    assert client.get("/").status_code == 200
    assert client.get("/api/me").status_code == 401

    redir = client.get("/open/v2rayng?u=https://sub.example.com/xyz&n=Demo")
    assert redir.status_code == 200
    assert "v2rayng://install-sub" in redir.text

    user_hdr = {"X-Telegram-Init-Data": _make_signed_init_data(settings.bot_token, 8001, "ali")}
    admin_hdr = {"X-Telegram-Init-Data": _make_signed_init_data(settings.bot_token, 999, "boss")}

    assert (
        verify_telegram_init_data(user_hdr["X-Telegram-Init-Data"], settings.bot_token)[
            "telegram_id"
        ]
        == 8001
    )
    assert (
        verify_telegram_init_data(user_hdr["X-Telegram-Init-Data"] + "tamper", settings.bot_token)
        is None
    )

    me_r = client.get("/api/me", headers=user_hdr)
    assert me_r.status_code == 200
    assert me_r.json()["is_admin"] is False
    assert client.get("/api/admin/overview", headers=user_hdr).status_code == 403

    adm_me = client.get("/api/me", headers=admin_hdr)
    assert adm_me.status_code == 200
    assert adm_me.json()["is_admin"] is True
    ov = client.get("/api/admin/overview", headers=admin_hdr)
    assert ov.status_code == 200
    assert "daily_sales" in ov.json()

    apps_r = client.get("/api/apps", headers=user_hdr)
    assert apps_r.status_code == 200
    assert len(apps_r.json()["apps"]) >= 18
    assert len(apps_r.json()["tutorials"]) >= 5

    env_file = tmp_path / ".env"
    env_file.write_text("BOT_TOKEN=abc\nWEBAPP_DOMAIN=old.com\n", encoding="utf-8")
    update_env_values(
        {
            "WEBAPP_DOMAIN": "workingserverpro.my.id",
            "WEBAPP_URL": "https://workingserverpro.my.id:2083",
        },
        path=env_file,
    )
    parsed = read_env_map(env_file)
    assert parsed["BOT_TOKEN"] == "abc"
    assert parsed["WEBAPP_DOMAIN"] == "workingserverpro.my.id"
    assert parsed["WEBAPP_URL"] == "https://workingserverpro.my.id:2083"
