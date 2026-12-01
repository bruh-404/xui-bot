import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from bot.db.models import CampaignType, DiscountType, utc_now
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    CampaignRepository,
    ConfigTypeRepository,
    CustomerRepository,
    DiscountRepository,
    PackageRepository,
)
from bot.services.campaigns import CampaignService
from bot.services.discounts import DiscountService
from bot.services.store import StoreService


@pytest.mark.asyncio
async def test_channel_referral_anti_leave_rejoin_lock_and_limits():
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_db(super_admin_id=1)

    members_in_channel: set[int] = set()

    bot = MagicMock()

    async def fake_get_chat_member(chat_id: int, user_id: int):
        st = "member" if user_id in members_in_channel else "left"
        return SimpleNamespace(status=st, is_member=(st == "member"))

    bot.get_chat_member = AsyncMock(side_effect=fake_get_chat_member)
    bot.send_message = AsyncMock()

    disc_svc = DiscountService(db, bot=bot)
    camp_svc = CampaignService(db, disc_svc, bot=bot)

    async with db.session() as session:
        cust_repo = CustomerRepository(session)
        await cust_repo.upsert_on_start(100, "referrer", "Ref Owner")
        await cust_repo.upsert_on_start(200, "other_user", "Other User")
        await cust_repo.upsert_on_start(300, "second_ref", "Second Referrer")

        camp = await CampaignRepository(session).create(
            name="Channel Growth",
            campaign_type=CampaignType.CHANNEL_REFERRAL.value,
            reward_discount_type=DiscountType.PERCENT.value,
            reward_value=30,
            threshold=2,
            channels_json=json.dumps([{"chat_id": -100777, "title": "Main Channel"}]),
            ends_at=utc_now() + timedelta(days=7),
            max_total_claims=2,
            max_claims_per_user=1,
            lock_until_used=True,
        )
        camp_id = camp.id

        await cust_repo.upsert_on_start(1001, "inv1", "Inv 1", referred_by_id=100)
        await cust_repo.upsert_on_start(1002, "inv2", "Inv 2", referred_by_id=100)

    members_in_channel.add(1001)
    cnt, thr, dc = await camp_svc.check_referrer_channel_invites(100, camp_id)
    assert (cnt, thr, dc) == (1, 2, None)

    members_in_channel.remove(1001)
    cnt, thr, dc = await camp_svc.check_referrer_channel_invites(100, camp_id)
    assert (cnt, thr, dc) == (0, 2, None)

    members_in_channel.add(1001)
    cnt, thr, dc = await camp_svc.check_referrer_channel_invites(100, camp_id)
    assert (cnt, thr, dc) == (1, 2, None)

    members_in_channel.add(1002)
    cnt, thr, dc1 = await camp_svc.check_referrer_channel_invites(100, camp_id)
    assert dc1 is not None
    assert dc1.owner_tg_id == 100
    assert cnt == 0

    ok_other, _, _, _ = await disc_svc.validate_code(dc1.code, 200, 100000)
    assert ok_other is False

    async with db.session() as session:
        cust_repo = CustomerRepository(session)
        await cust_repo.upsert_on_start(1003, "inv3", "Inv 3 While Locked", referred_by_id=100)
    members_in_channel.add(1003)

    cnt_locked, _, dc_locked = await camp_svc.check_referrer_channel_invites(100, camp_id)
    assert cnt_locked == 0
    assert dc_locked is None

    async with db.session() as session:
        cust100 = await CustomerRepository(session).get_by_id(100)
        dc_row = await DiscountRepository(session).get_by_id(dc1.id)
        await disc_svc.consume_discount_in_session(session, cust100, dc_row, 30000)

    async with db.session() as session:
        await CampaignRepository(session).update(camp_id, max_claims_per_user=2)

    cnt_after_unlock, _, dc_after = await camp_svc.check_referrer_channel_invites(100, camp_id)
    assert cnt_after_unlock == 0
    assert dc_after is None

    future_ts = datetime.now(timezone.utc) + timedelta(seconds=5)
    async with db.session() as session:
        cust_repo = CustomerRepository(session)
        c4, _ = await cust_repo.upsert_on_start(
            1004, "inv4", "Inv 4 Post Unlock", referred_by_id=100
        )
        c5, _ = await cust_repo.upsert_on_start(
            1005, "inv5", "Inv 5 Post Unlock", referred_by_id=100
        )
        c4.joined_at = future_ts
        c5.joined_at = future_ts
    members_in_channel.update({1004, 1005})

    _, _, dc2 = await camp_svc.check_referrer_channel_invites(100, camp_id)
    assert dc2 is not None

    async with db.session() as session:
        cust_repo = CustomerRepository(session)
        await cust_repo.upsert_on_start(2001, "b1", "B1", referred_by_id=300)
        await cust_repo.upsert_on_start(2002, "b2", "B2", referred_by_id=300)
    members_in_channel.update({2001, 2002})

    _, _, dc_over_global = await camp_svc.check_referrer_channel_invites(300, camp_id)
    assert dc_over_global is None

    await db.close()


@pytest.mark.asyncio
async def test_checkout_auto_best_discount_picker_and_disable_toggle():
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_db(super_admin_id=1)

    disc_svc = DiscountService(db)
    store_svc = StoreService(
        db_manager=db,
        user_service=MagicMock(),
        discount_service=disc_svc,
        super_admin_id=1,
    )

    async with db.session() as session:
        await CustomerRepository(session).upsert_on_start(500, "buyer", "Buyer")
        await CustomerRepository(session).credit_wallet(500, 300000)
        ct1 = await ConfigTypeRepository(session).create("تانل", "tunnel")
        ct2 = await ConfigTypeRepository(session).create("عادی", "normal")
        p1 = await PackageRepository(session).create(ct1.id, "۳۰ گیگ", 30, 30, 1, 200000)
        p2 = await PackageRepository(session).create(ct1.id, "۵۰ گیگ", 50, 30, 2, 300000)

        drepo = DiscountRepository(session)
        await drepo.create(
            code="SMALL10",
            discount_type=DiscountType.PERCENT.value,
            value=10,
            max_uses=10,
            target_config_type_id=ct1.id,
        )
        await drepo.create(
            code="BEST80K",
            discount_type=DiscountType.FIXED.value,
            value=80000,
            max_uses=1,
            owner_tg_id=500,
            target_config_type_id=ct1.id,
            allowed_package_ids=str(p1.id),
        )
        await drepo.create(
            code="OTHER_CT",
            discount_type=DiscountType.PERCENT.value,
            value=90,
            max_uses=5,
            target_config_type_id=ct2.id,
        )
        await drepo.create(
            code="OTHER_USER",
            discount_type=DiscountType.PERCENT.value,
            value=95,
            max_uses=1,
            owner_tg_id=999,
        )
        ct1_id, p1_id, p2_id = ct1.id, p1.id, p2.id

    preview_auto = await store_svc.preview_checkout_price(
        customer_tg_id=500,
        gross_price_toman=200000,
        config_type_id=ct1_id,
        package_id=p1_id,
    )
    assert preview_auto["applied_code"] == "BEST80K"
    assert preview_auto["discount_amount"] == 80000
    assert preview_auto["final_price"] == 120000
    eligible_codes = [c["code"] for c in preview_auto["eligible_codes"]]
    assert eligible_codes == ["BEST80K", "SMALL10"]

    preview_p2 = await store_svc.preview_checkout_price(
        customer_tg_id=500,
        gross_price_toman=300000,
        config_type_id=ct1_id,
        package_id=p2_id,
    )
    assert preview_p2["applied_code"] == "SMALL10"
    assert [c["code"] for c in preview_p2["eligible_codes"]] == ["SMALL10"]

    preview_disabled = await store_svc.preview_checkout_price(
        customer_tg_id=500,
        gross_price_toman=200000,
        config_type_id=ct1_id,
        package_id=p1_id,
        skip_auto_discount=True,
    )
    assert preview_disabled["applied_code"] is None
    assert preview_disabled["discount_amount"] == 0
    assert preview_disabled["final_price"] == 200000

    await db.close()
