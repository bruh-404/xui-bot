from datetime import datetime, timedelta, timezone

import pytest

from bot.db.models import CampaignType, DiscountType
from bot.db.session import DatabaseManager
from bot.db.store_repository import CampaignRepository, DiscountRepository
from bot.handlers.admin_discounts import (
    _default_campaign_draft,
    _default_discount_draft,
    _parse_duration_hours,
    build_campaign_draft_view,
    build_discount_draft_view,
)
from bot.handlers.middlewares import ADMIN_ONLY_PREFIXES


def _all_callback_data(kb) -> set[str]:
    return {
        btn.callback_data
        for row in kb.inline_keyboard
        for btn in row
        if getattr(btn, "callback_data", None)
    }


def test_parse_duration_hours_variants():
    assert _parse_duration_hours("0") == 0
    assert _parse_duration_hours("نامحدود") == 0
    assert _parse_duration_hours("6h") == 6
    assert _parse_duration_hours("۱۲ساعت") == 12
    assert _parse_duration_hours("7d") == 168
    assert _parse_duration_hours("۳روز") == 72
    assert _parse_duration_hours("5") == 120
    assert _parse_duration_hours("abc") is None


def test_discount_builder_live_preview_and_free_config_scope():
    ct_map = {1: "تانل", 2: "عادی"}
    pkg_map = {10: "۳۰ گیگ", 11: "۵۰ گیگ"}

    draft = _default_discount_draft()
    text, kb = build_discount_draft_view(draft, ct_map, pkg_map)
    cbs = _all_callback_data(kb)
    assert draft["code"] in text
    assert "۲۰" in text or "20٪" in text
    assert "dc_b:save" in cbs
    assert "dc_b:val" in cbs

    draft["discount_type"] = DiscountType.FREE_CONFIG.value
    draft["value"] = 100
    text_warn, kb_warn = build_discount_draft_view(draft, ct_map, pkg_map)
    assert "الزامی" in text_warn
    assert "dc_b:val" not in _all_callback_data(kb_warn)

    draft["config_type_id"] = 1
    draft["allowed_pkg_ids"] = [10]
    text_ok, _ = build_discount_draft_view(draft, ct_map, pkg_map)
    assert "الزامی" not in text_ok
    assert "تانل" in text_ok
    assert "۳۰ گیگ" in text_ok


def test_campaign_builder_conditional_controls_by_model():
    ct_map = {1: "تانل"}
    pkg_map = {10: "۳۰ گیگ"}

    ch_ref = _default_campaign_draft(CampaignType.CHANNEL_REFERRAL.value)
    text_ch, kb_ch = build_campaign_draft_view(ch_ref, ct_map, pkg_map)
    cbs_ch = _all_callback_data(kb_ch)
    assert "camp_b:channels" in cbs_ch
    assert "camp_b:threshold" in cbs_ch
    assert "camp_b:dur" in cbs_ch
    assert "camp_b:max_total" in cbs_ch
    assert "camp_b:max_user" in cbs_ch
    assert "camp_b:min_amt" not in cbs_ch
    assert "حداقل یک کانال" in text_ch

    rep = _default_campaign_draft(CampaignType.REPEAT_PURCHASE.value)
    _, kb_rep = build_campaign_draft_view(rep, ct_map, pkg_map)
    cbs_rep = _all_callback_data(kb_rep)
    assert "camp_b:threshold" in cbs_rep
    assert "camp_b:min_amt" in cbs_rep
    assert "camp_b:channels" not in cbs_rep

    topup = _default_campaign_draft(CampaignType.REFERRAL_FIRST_TOPUP.value)
    _, kb_top = build_campaign_draft_view(topup, ct_map, pkg_map)
    cbs_top = _all_callback_data(kb_top)
    assert "camp_b:min_amt" in cbs_top
    assert "camp_b:channels" not in cbs_top
    assert "camp_b:threshold" not in cbs_top

    ev = _default_campaign_draft(CampaignType.TIME_EVENT.value)
    _, kb_ev = build_campaign_draft_view(ev, ct_map, pkg_map)
    cbs_ev = _all_callback_data(kb_ev)
    assert "camp_b:dur" in cbs_ev
    assert "camp_b:channels" not in cbs_ev


def test_builder_prefixes_protected_by_auth_middleware():
    assert "dc_b:" in ADMIN_ONLY_PREFIXES
    assert "camp_b:" in ADMIN_ONLY_PREFIXES


@pytest.mark.asyncio
async def test_discount_and_campaign_repo_update_and_filters():
    db = DatabaseManager("sqlite+aiosqlite:///:memory:")
    await db.init_db(super_admin_id=1)

    now = datetime.now(timezone.utc)
    async with db.session() as session:
        repo = DiscountRepository(session)
        d_active = await repo.create(
            code="ACT20",
            discount_type=DiscountType.PERCENT.value,
            value=20,
            max_uses=5,
            valid_until=now + timedelta(days=5),
        )
        d_expired = await repo.create(
            code="OLD10",
            discount_type=DiscountType.PERCENT.value,
            value=10,
            max_uses=5,
            valid_until=now - timedelta(hours=1),
        )
        d_personal = await repo.create(
            code="VIP_USER",
            discount_type=DiscountType.FIXED.value,
            value=50000,
            max_uses=1,
            owner_tg_id=123456,
        )
        d_free = await repo.create(
            code="FREE_TUN",
            discount_type=DiscountType.FREE_CONFIG.value,
            value=100,
            max_uses=2,
            target_config_type_id=1,
            allowed_package_ids="10,11",
        )

        updated = await repo.update(
            d_active.id, max_uses=25, is_first_purchase_only=True, allowed_package_ids="10"
        )
        assert updated is not None
        assert updated.max_uses == 25
        assert updated.is_first_purchase_only is True
        assert updated.allowed_package_ids == "10"

        all_codes = {d.code for d in await repo.list_filtered("all")}
        active_codes = {d.code for d in await repo.list_filtered("active")}
        personal_codes = {d.code for d in await repo.list_filtered("personal")}
        free_codes = {d.code for d in await repo.list_filtered("free")}

        assert all_codes == {"ACT20", "OLD10", "VIP_USER", "FREE_TUN"}
        assert "OLD10" not in active_codes
        assert {"ACT20", "VIP_USER", "FREE_TUN"} == active_codes
        assert personal_codes == {"VIP_USER"}
        assert free_codes == {"FREE_TUN"}
        assert d_expired.id > 0 and d_personal.id > 0 and d_free.id > 0

        crepo = CampaignRepository(session)
        camp = await crepo.create(
            name="Test Camp",
            campaign_type=CampaignType.REPEAT_PURCHASE.value,
            reward_discount_type=DiscountType.PERCENT.value,
            reward_value=15,
            threshold=4,
            lock_until_used=True,
        )
        c_upd = await crepo.update(camp.id, lock_until_used=False)
        assert c_upd is not None
        assert c_upd.lock_until_used is False

    await db.close()
