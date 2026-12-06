from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from bot.db.models import UserStatus, utc_now
from bot.db.repository import UserRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    PackageRepository,
    PanelServerRepository,
    StoreCategoryRepository,
)
from bot.panel.regions import format_region_label
from bot.panel.types import ClientStat, Inbound
from bot.services.discounts import DiscountService
from bot.services.enforcer import EnforcerService
from bot.services.store import StoreError, StoreService
from bot.services.users import UserService
from bot.ui.formatters import BYTES_PER_GB
from bot.ui.keyboards import buy_categories_keyboard, buy_config_types_keyboard


def _mock_panel_client(inbounds=None):
    adapter = MagicMock()
    adapter.version_name = "v3.10"
    adapter.list_inbounds = AsyncMock(
        return_value=inbounds
        if inbounds is not None
        else [Inbound(id=1, remark="main", protocol="vless", port=443)]
    )
    adapter.add_client = AsyncMock(return_value=True)
    adapter.update_client = AsyncMock(return_value=True)
    adapter.reset_client_traffic = AsyncMock(return_value=True)
    adapter.get_sub_links = AsyncMock(return_value=["vless://mock"])
    adapter.get_all_settings = AsyncMock(
        return_value=MagicMock(sub_uri="https://sub.example.com/s")
    )

    client = MagicMock()
    client.base_url = "https://panel.example.com:2053"
    client.adapter = adapter
    client.get_adapter = AsyncMock(return_value=adapter)
    client.detect_version_and_init_adapter = AsyncMock(return_value=adapter)
    client.fetch_subscription_links = AsyncMock(return_value=["vless://mock"])
    return client, adapter


@pytest.mark.asyncio
async def test_multipanel_regions_and_store_categories():
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_db(super_admin_id=1)

    assert format_region_label("DE", lang="fa") == "🇩🇪 آلمان"
    assert format_region_label("DE", lang="en") == "🇩🇪 Germany"
    assert format_region_label("DE", lang="de") == "🇩🇪 Deutschland"

    async with db.session() as session:
        prepo = PanelServerRepository(session)
        p_de = await prepo.create(
            "German Node",
            "https://de.example.com:2053",
            "admin",
            "pass",
            region_code="DE",
            region_flag="🇩🇪",
            region_name="Germany",
            is_default=True,
        )
        cat = await StoreCategoryRepository(session).create("پکیج VIP")
        ct1 = await ConfigTypeRepository(session).create(
            "تانل", "tunnel", panel_id=p_de.id, category_id=cat.id
        )
        ct2 = await ConfigTypeRepository(session).create("عادی", "normal", panel_id=p_de.id)
        cts_in_cat = await ConfigTypeRepository(session).list_by_category(cat.id)
        assert [c.id for c in cts_in_cat] == [ct1.id]

        kb_cat = buy_categories_keyboard([cat], has_unassigned=True, lang="fa")
        cbs_cat = [b.callback_data for row in kb_cat.inline_keyboard for b in row]
        assert f"buy_cat:{cat.id}" in cbs_cat
        assert "buy_cat:0" in cbs_cat

        kb_reg_on = buy_config_types_keyboard([ct1, ct2], lang="fa", show_region=True)
        assert "🇩🇪 آلمان" in kb_reg_on.inline_keyboard[0][0].text

        kb_reg_off = buy_config_types_keyboard([ct1, ct2], lang="fa", show_region=False)
        assert "🇩🇪" not in kb_reg_off.inline_keyboard[0][0].text

    await db.close()


@pytest.mark.asyncio
async def test_auto_renew_wallet_blocking_and_extra_traffic_and_no_expiry():
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_db(super_admin_id=1)
    client, adapter = _mock_panel_client()
    bot = MagicMock()
    bot.send_message = AsyncMock()

    user_svc = UserService(db, client)
    disc_svc = DiscountService(db, bot=bot)
    store_svc = StoreService(db, user_svc, disc_svc, super_admin_id=1, bot=bot)

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(500, "amir", "Amir")
        await CustomerRepository(session).credit_wallet(500, 320000)
        ct = await ConfigTypeRepository(session).create(
            "تانل", "tunnel", allow_extra_traffic=True, extra_traffic_price_per_gb=5000
        )
        await ConfigTypeRepository(session).toggle_inbound(ct.id, 1)
        pkg_130 = await PackageRepository(session).create(
            ct.id,
            "ماهانه ۱۳۰",
            30,
            30,
            1,
            130000,
            allow_extra_traffic=True,
            extra_traffic_price_per_gb=4000,
        )
        pkg_150 = await PackageRepository(session).create(ct.id, "ماهانه ۱۵۰", 50, 30, 2, 150000)
        pkg_no_exp = await PackageRepository(session).create(
            ct.id, "حجمی بدون زمان", 20, 0, 1, 50000
        )
        p130_id, p150_id, pno_id = pkg_130.id, pkg_150.id, pkg_no_exp.id

    bu1, _, _, info1 = await store_svc.purchase_package(500, p130_id, lang="fa")
    assert info1["new_balance"] == 190000

    ar_info = await store_svc.enable_auto_renew(500, bu1.id, lang="fa")
    assert ar_info["reserved_toman"] == 130000

    preview = await store_svc.preview_checkout_price(500, 150000, package_id=p150_id, lang="fa")
    assert preview["wallet_balance"] == 190000
    assert preview["reserved_balance"] == 130000
    assert preview["available_balance"] == 60000
    assert preview["can_afford"] is False

    with pytest.raises(StoreError) as exc_info:
        await store_svc.purchase_package(500, p150_id, lang="fa")
    assert "90,000" in exc_info.value.message or "۹۰,۰۰۰" in exc_info.value.message
    assert "130,000" in exc_info.value.message or "۱۳۰,۰۰۰" in exc_info.value.message
    assert bu1.name in exc_info.value.message

    xt_res = await store_svc.purchase_extra_traffic(500, bu1.id, 10.0, lang="fa")
    assert xt_res["cost_toman"] == 40000
    assert xt_res["new_total_bytes"] == int(40 * BYTES_PER_GB)
    assert xt_res["new_balance"] == 150000

    await store_svc.disable_auto_renew(500, bu1.id, lang="fa")
    bu_noexp, _, _, _ = await store_svc.purchase_package(500, pno_id, lang="fa")
    assert bu_noexp.no_expiry is True
    assert bu_noexp.duration_days == 0

    await db.close()


@pytest.mark.asyncio
async def test_enforcer_traffic_10pct_1gb_rules_and_fair_use_unlimited_and_3d_alert():
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_db(super_admin_id=999)
    bot = MagicMock()
    bot.send_message = AsyncMock()

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(700, "u700", "User 700")
        ct = await ConfigTypeRepository(session).create(
            "عادی", "normal", allow_extra_traffic=True, extra_traffic_price_per_gb=3000
        )
        urepo = UserRepository(session)
        now = utc_now()

        u_big = await urepo.create_user(
            name="big50",
            section="normal",
            config_type_id=ct.id,
            customer_tg_id=700,
            owner_admin_id=999,
            sub_id="sub_big50",
            total_bytes=50 * BYTES_PER_GB,
            duration_days=30,
            expiry_at=now + timedelta(days=2, hours=12),
            client_instances=[{"inbound_id": 1, "email": "big50", "client_uuid": "uuid-1"}],
        )
        u_small = await urepo.create_user(
            name="small5",
            section="normal",
            config_type_id=ct.id,
            customer_tg_id=700,
            owner_admin_id=999,
            sub_id="sub_small5",
            total_bytes=5 * BYTES_PER_GB,
            duration_days=30,
            expiry_at=now + timedelta(days=20),
            client_instances=[{"inbound_id": 1, "email": "small5", "client_uuid": "uuid-2"}],
        )
        u_fu_early = await urepo.create_user(
            name="fu_early",
            section="normal",
            config_type_id=ct.id,
            customer_tg_id=700,
            owner_admin_id=999,
            sub_id="sub_fue",
            total_bytes=100 * BYTES_PER_GB,
            duration_days=30,
            expiry_at=now + timedelta(days=25),
            is_fair_use_unlimited=True,
            fair_use_reset_days=14,
            fair_use_cycle_started_at=now - timedelta(days=5),
            client_instances=[{"inbound_id": 1, "email": "fu_early", "client_uuid": "uuid-3"}],
        )
        u_fu_ok = await urepo.create_user(
            name="fu_ok",
            section="normal",
            config_type_id=ct.id,
            customer_tg_id=700,
            owner_admin_id=999,
            sub_id="sub_fuo",
            total_bytes=100 * BYTES_PER_GB,
            duration_days=30,
            expiry_at=now + timedelta(days=10),
            is_fair_use_unlimited=True,
            fair_use_reset_days=14,
            fair_use_cycle_started_at=now - timedelta(days=15),
            client_instances=[{"inbound_id": 1, "email": "fu_ok", "client_uuid": "uuid-4"}],
        )
        orig_fu_ok_exp = u_fu_ok.expiry_at
        ids = (u_big.id, u_small.id, u_fu_early.id, u_fu_ok.id)

    ib = Inbound(
        id=1,
        remark="main",
        protocol="vless",
        port=443,
        client_stats=[
            ClientStat(email="big50", enable=True, up=0, down=int(46 * BYTES_PER_GB)),
            ClientStat(email="small5", enable=True, up=0, down=int(4.6 * BYTES_PER_GB)),
            ClientStat(email="fu_early", enable=True, up=0, down=int(100 * BYTES_PER_GB)),
            ClientStat(email="fu_ok", enable=True, up=0, down=int(100 * BYTES_PER_GB)),
        ],
    )
    client, adapter = _mock_panel_client([ib])
    user_svc = UserService(db, client)
    disc_svc = DiscountService(db, bot=bot)
    store_svc = StoreService(db, user_svc, disc_svc, super_admin_id=999, bot=bot)
    enforcer = EnforcerService(db, client, super_admin_id=999, bot=bot, store_service=store_svc)

    await enforcer.check_all_users()

    async with db.session() as session:
        urepo = UserRepository(session)
        b_row = await urepo.get_by_id(ids[0])
        s_row = await urepo.get_by_id(ids[1])
        fe_row = await urepo.get_by_id(ids[2])
        fo_row = await urepo.get_by_id(ids[3])

        assert b_row.notified_3d is True
        assert b_row.notified_low_10pct is True
        assert b_row.low_vol_notified is False

        assert s_row.notified_low_10pct is True
        assert s_row.low_vol_notified is False

        assert fe_row.status == UserStatus.DEPLETED.value
        assert fe_row.notified_depleted is True

        assert fo_row.fair_use_pending_approval is True

    ok_reset, _ = await store_svc.approve_fair_use_reset(ids[3], admin_id=999)
    assert ok_reset is True
    adapter.reset_client_traffic.assert_awaited_with("fu_ok")

    async with db.session() as session:
        fo_after = await UserRepository(session).get_by_id(ids[3])
        assert fo_after.fair_use_pending_approval is False
        assert fo_after.expiry_at.replace(tzinfo=None) == orig_fu_ok_exp.replace(tzinfo=None)

    ib.client_stats[0].down = int(49.5 * BYTES_PER_GB)
    ib.client_stats[1].down = int(4.8 * BYTES_PER_GB)
    await enforcer.check_all_users()

    async with db.session() as session:
        b_row2 = await UserRepository(session).get_by_id(ids[0])
        s_row2 = await UserRepository(session).get_by_id(ids[1])
        assert b_row2.low_vol_notified is True
        assert s_row2.low_vol_notified is False

    async with db.session() as session:
        await BotSettingsRepository(session).update(fair_use_auto_reset_enabled=True)
        await UserRepository(session).update_tracking_fields(
            ids[3], fair_use_cycle_started_at=utc_now() - timedelta(days=15)
        )
    res2 = await enforcer.check_all_users()
    assert res2["fair_use_resets"] == 1

    await db.close()
