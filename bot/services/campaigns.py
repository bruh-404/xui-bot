import json
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

from bot.db.models import CampaignType, DiscountCode, RewardCampaign, utc_now
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    CampaignRepository,
    ConfigTypeRepository,
    CustomerRepository,
    DiscountRepository,
    PackageRepository,
)
from bot.services.discounts import DiscountService

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)

VALID_MEMBER_STATUSES = {"member", "administrator", "creator"}
BOT_ADMIN_STATUSES = {"administrator", "creator"}


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def parse_channels_json(raw: str | None) -> list[dict[str, Any]]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict) and "chat_id" in item]
    except Exception:
        pass
    return []


def parse_chat_identifier(raw: str) -> int | str | None:
    text = raw.strip()
    if not text:
        return None
    if text.startswith("https://t.me/") or text.startswith("http://t.me/"):
        slug = text.split("t.me/", 1)[1].strip("/").split("?")[0]
        if slug and not slug.startswith("+"):
            return f"@{slug}"
        return None
    if text.startswith("@"):
        return text
    if text.lstrip("-").isdigit():
        return int(text)
    if text.replace("_", "").isalnum():
        return f"@{text}"
    return None


async def verify_bot_in_chat(
    bot: "Bot", chat_identifier: int | str
) -> tuple[bool, dict[str, Any] | None, str]:
    try:
        chat = await bot.get_chat(chat_identifier)
    except Exception as e:
        logger.warning("verify_bot_in_chat get_chat failed for %s: %s", chat_identifier, e)
        return (
            False,
            None,
            "⚠️ ربات نتوانست به این کانال/گروه دسترسی پیدا کند! لطفاً ابتدا ربات را در کانال یا گروه عضو و ادمین کنید، سپس دوباره آیدی را بفرستید.",
        )

    try:
        me = await bot.get_me()
        member = await bot.get_chat_member(chat.id, me.id)
    except Exception as e:
        logger.warning("verify_bot_in_chat get_chat_member failed for %s: %s", chat.id, e)
        return (
            False,
            None,
            "⚠️ ربات عضو این کانال/گروه نیست! لطفاً ابتدا ربات را عضو و ادمین کنید و سپس مجدداً تلاش نمایید.",
        )

    status = str(getattr(member, "status", "")).lower()
    chat_type = str(getattr(chat, "type", "")).lower()
    if chat_type == "channel":
        if status not in BOT_ADMIN_STATUSES:
            return (
                False,
                None,
                "⚠️ ربات باید ابتدا در این کانال <b>ادمین</b> باشد تا بتواند عضویت کاربران را بررسی کند. لطفاً اول ربات را در کانال ادمین کنید و دوباره بفرستید.",
            )
    else:
        if status not in VALID_MEMBER_STATUSES:
            return (
                False,
                None,
                "⚠️ ربات هنوز عضو این گروه نیست! لطفاً ابتدا ربات را در گروه عضو (ترجیحاً ادمین) کنید و دوباره بفرستید.",
            )

    username = getattr(chat, "username", None)
    invite_link = f"https://t.me/{username}" if username else getattr(chat, "invite_link", None)
    if not invite_link and status in BOT_ADMIN_STATUSES:
        try:
            invite_link = await bot.export_chat_invite_link(chat.id)
        except Exception:
            invite_link = None

    title = getattr(chat, "title", None) or (f"@{username}" if username else str(chat.id))
    return (
        True,
        {
            "chat_id": int(chat.id),
            "title": str(title),
            "username": username,
            "invite_link": invite_link,
        },
        "",
    )


async def check_user_missing_chats(
    bot: "Bot", user_tg_id: int, chats: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    missing: list[dict[str, Any]] = []
    for ch in chats:
        chat_id = int(ch["chat_id"])
        try:
            member = await bot.get_chat_member(chat_id, user_tg_id)
            status = str(getattr(member, "status", "")).lower()
            is_member = status in VALID_MEMBER_STATUSES or (
                status == "restricted" and bool(getattr(member, "is_member", False))
            )
            if not is_member:
                missing.append(ch)
        except Exception as e:
            logger.debug(
                "check_user_missing_chats failed for chat %s user %s: %s", chat_id, user_tg_id, e
            )
            missing.append(ch)
    return missing


def is_campaign_within_schedule(camp: RewardCampaign, now: datetime | None = None) -> bool:
    if not camp.is_active:
        return False
    if camp.max_total_claims > 0 and camp.total_claims_count >= camp.max_total_claims:
        return False
    cur = now or utc_now()
    st = _ensure_utc(camp.starts_at)
    en = _ensure_utc(camp.ends_at)
    if st and cur < st:
        return False
    if en and cur > en:
        return False
    return True


class CampaignService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        discount_service: DiscountService,
        bot: "Bot | None" = None,
    ):
        self.db_manager = db_manager
        self.discount_service = discount_service
        self.bot = bot

    async def _is_locked_on_unused_code(self, session, camp: RewardCampaign, prog) -> bool:
        if not camp.lock_until_used or not prog.active_discount_id:
            return False
        held = await DiscountRepository(session).get_by_id(prog.active_discount_id)
        now = utc_now()
        vu = _ensure_utc(held.valid_until) if held else None
        still_usable = (
            held is not None
            and held.is_active
            and held.used_count < held.max_uses
            and (vu is None or now <= vu)
        )
        if still_usable:
            return True
        prog.active_discount_id = None
        prog.unlocked_at = now
        await session.flush()
        return False

    async def _issue_reward_in_session(
        self, session, camp: RewardCampaign, beneficiary_tg_id: int, prog
    ) -> tuple[DiscountCode, str | None, list[str]]:
        now = utc_now()
        valid_until = (
            now + timedelta(hours=camp.reward_valid_hours) if camp.reward_valid_hours > 0 else None
        )
        prefix = camp.campaign_type[:3].upper()
        code_str = f"{prefix}{beneficiary_tg_id % 10000}_{secrets.token_hex(3).upper()}"
        dc = await DiscountRepository(session).create(
            code=code_str,
            discount_type=camp.reward_discount_type,
            value=camp.reward_value,
            valid_from=now if valid_until else None,
            valid_until=valid_until,
            max_uses=1,
            owner_tg_id=beneficiary_tg_id,
            target_config_type_id=camp.reward_config_type_id,
            allowed_package_ids=camp.reward_allowed_package_ids,
            campaign_id=camp.id,
            is_referral_reward=camp.campaign_type
            in (
                CampaignType.BOT_REFERRAL.value,
                CampaignType.CHANNEL_REFERRAL.value,
                CampaignType.REFERRAL_FIRST_TOPUP.value,
            ),
        )
        prog.active_discount_id = dc.id
        prog.claims_count += 1
        await session.flush()

        ct_name = None
        if camp.reward_config_type_id:
            ct = await ConfigTypeRepository(session).get_by_id(camp.reward_config_type_id)
            ct_name = ct.name if ct else None
        pkg_names: list[str] = []
        if camp.reward_allowed_package_ids:
            p_ids = [
                int(x) for x in camp.reward_allowed_package_ids.split(",") if x.strip().isdigit()
            ]
            pkgs = await PackageRepository(session).get_by_ids(p_ids)
            pkg_names = [p.name for p in pkgs]
        return dc, ct_name, pkg_names

    async def _apply_credit_and_maybe_reward(
        self, camp_id: int, beneficiary_tg_id: int, source_key: str
    ) -> DiscountCode | None:
        issued: DiscountCode | None = None
        ct_name: str | None = None
        pkg_names: list[str] = []
        camp_name = ""

        async with self.db_manager.session() as session:
            camp_repo = CampaignRepository(session)
            camp = await camp_repo.get_by_id(camp_id)
            if not camp or not is_campaign_within_schedule(camp):
                return None

            cust = await CustomerRepository(session).get_by_id(beneficiary_tg_id)
            if not cust:
                return None

            prog = await camp_repo.get_or_create_progress(camp.id, beneficiary_tg_id)
            if camp.max_claims_per_user > 0 and prog.claims_count >= camp.max_claims_per_user:
                return None
            if await self._is_locked_on_unused_code(session, camp, prog):
                return None

            recorded = await camp_repo.try_record_credit(camp.id, beneficiary_tg_id, source_key)
            if not recorded:
                return None

            prog.progress_count += 1
            threshold = max(1, camp.threshold)
            if prog.progress_count >= threshold:
                if not await camp_repo.try_increment_total_claims(camp.id):
                    prog.progress_count = min(prog.progress_count, threshold)
                    await session.flush()
                    return None
                prog.progress_count = (
                    0 if camp.lock_until_used else (prog.progress_count - threshold)
                )
                issued, ct_name, pkg_names = await self._issue_reward_in_session(
                    session, camp, beneficiary_tg_id, prog
                )
                camp_name = camp.name
            await session.flush()

        if issued and self.bot:
            await self.discount_service.notify_user_new_discount(
                beneficiary_tg_id,
                issued,
                is_referral=bool(issued.is_referral_reward),
                target_ct_name=ct_name,
                allowed_pkg_names=pkg_names,
                campaign_name=camp_name,
            )
        return issued

    async def claim_channel_join_or_event(
        self, campaign_id: int, customer_tg_id: int
    ) -> tuple[bool, str, DiscountCode | None, list[dict[str, Any]]]:
        async with self.db_manager.session() as session:
            camp = await CampaignRepository(session).get_by_id(campaign_id)
        if not camp or not is_campaign_within_schedule(camp):
            return False, "⚠️ این کمپین/ایونت فعال نیست یا مهلت آن به پایان رسیده است.", None, []

        if camp.campaign_type not in (
            CampaignType.CHANNEL_JOIN.value,
            CampaignType.TIME_EVENT.value,
        ):
            return False, "⚠️ این کمپین به‌صورت خودکار محاسبه می‌شود.", None, []

        if camp.campaign_type == CampaignType.CHANNEL_JOIN.value:
            chats = parse_channels_json(camp.channels_json)
            if chats and self.bot:
                missing = await check_user_missing_chats(self.bot, customer_tg_id, chats)
                if missing:
                    return (
                        False,
                        "⚠️ برای دریافت کد تخفیف ابتدا باید در تمام کانال‌های زیر عضو شوید:",
                        None,
                        missing,
                    )
            source_key = f"join:{customer_tg_id}"
        else:
            source_key = f"event:{customer_tg_id}"

        issued = await self._apply_credit_and_maybe_reward(camp.id, customer_tg_id, source_key)
        if not issued:
            return (
                False,
                "⚠️ شما قبلاً هدیه این کمپین را دریافت کرده‌اید یا کد قبلی شما هنوز مصرف نشده است.",
                None,
                [],
            )
        return True, f"🎉 کد تخفیف شما صادر شد: <code>{issued.code}</code>", issued, []

    async def trigger_bot_referral(self, invitee_tg_id: int) -> list[DiscountCode]:
        async with self.db_manager.session() as session:
            invitee = await CustomerRepository(session).get_by_id(invitee_tg_id)
            if not invitee or not invitee.referred_by_id or invitee.referred_by_id == invitee_tg_id:
                return []
            referrer_id = invitee.referred_by_id
            camps = await CampaignRepository(session).list_all(
                active_only=True, campaign_type=CampaignType.BOT_REFERRAL.value
            )
            camp_ids = [c.id for c in camps if is_campaign_within_schedule(c)]

        rewards: list[DiscountCode] = []
        for cid in camp_ids:
            dc = await self._apply_credit_and_maybe_reward(cid, referrer_id, f"ref:{invitee_tg_id}")
            if dc:
                rewards.append(dc)
        return rewards

    async def trigger_referral_first_topup(
        self, invitee_tg_id: int, approved_amount_toman: int
    ) -> list[DiscountCode]:
        if approved_amount_toman <= 0:
            return []
        async with self.db_manager.session() as session:
            invitee = await CustomerRepository(session).get_by_id(invitee_tg_id)
            if not invitee or not invitee.referred_by_id or invitee.referred_by_id == invitee_tg_id:
                return []
            referrer_id = invitee.referred_by_id
            camps = await CampaignRepository(session).list_all(
                active_only=True, campaign_type=CampaignType.REFERRAL_FIRST_TOPUP.value
            )
            eligible_ids = [
                c.id
                for c in camps
                if is_campaign_within_schedule(c) and approved_amount_toman >= c.min_amount_toman
            ]

        rewards: list[DiscountCode] = []
        for cid in eligible_ids:
            dc = await self._apply_credit_and_maybe_reward(
                cid, referrer_id, f"topup:{invitee_tg_id}"
            )
            if dc:
                rewards.append(dc)
        return rewards

    async def trigger_repeat_purchase(
        self, customer_tg_id: int, wallet_tx_id: int, paid_amount_toman: int
    ) -> list[DiscountCode]:
        if paid_amount_toman <= 0:
            return []
        async with self.db_manager.session() as session:
            camps = await CampaignRepository(session).list_all(
                active_only=True, campaign_type=CampaignType.REPEAT_PURCHASE.value
            )
            eligible_ids = [
                c.id
                for c in camps
                if is_campaign_within_schedule(c) and paid_amount_toman >= c.min_amount_toman
            ]

        rewards: list[DiscountCode] = []
        for cid in eligible_ids:
            dc = await self._apply_credit_and_maybe_reward(
                cid, customer_tg_id, f"tx:{wallet_tx_id}"
            )
            if dc:
                rewards.append(dc)
        return rewards

    async def sync_channel_referral_for_invitee(self, invitee_tg_id: int) -> list[DiscountCode]:
        if not self.bot:
            return []
        async with self.db_manager.session() as session:
            invitee = await CustomerRepository(session).get_by_id(invitee_tg_id)
            if not invitee or not invitee.referred_by_id or invitee.referred_by_id == invitee_tg_id:
                return []
            referrer_id = invitee.referred_by_id
            camps = await CampaignRepository(session).list_all(
                active_only=True, campaign_type=CampaignType.CHANNEL_REFERRAL.value
            )
            active_camps = [
                (c.id, parse_channels_json(c.channels_json))
                for c in camps
                if is_campaign_within_schedule(c)
            ]

        rewards: list[DiscountCode] = []
        for cid, chats in active_camps:
            if not chats:
                continue
            _, _, dc = await self.check_referrer_channel_invites(referrer_id, cid)
            if dc:
                rewards.append(dc)
        return rewards

    async def check_referrer_channel_invites(
        self, referrer_tg_id: int, campaign_id: int
    ) -> tuple[int, int, DiscountCode | None]:
        async with self.db_manager.session() as session:
            camp_repo = CampaignRepository(session)
            camp = await camp_repo.get_by_id(campaign_id)
            if not camp or not is_campaign_within_schedule(camp):
                return 0, 1, None
            chats = parse_channels_json(camp.channels_json)
            threshold = max(1, camp.threshold)
            prog = await camp_repo.get_or_create_progress(campaign_id, referrer_tg_id)
            if camp.max_claims_per_user > 0 and prog.claims_count >= camp.max_claims_per_user:
                return prog.progress_count, threshold, None
            if await self._is_locked_on_unused_code(session, camp, prog):
                return prog.progress_count, threshold, None
            used_keys = await camp_repo.list_credit_keys(campaign_id)
            unlocked_at = _ensure_utc(prog.unlocked_at)
            invitees = await CustomerRepository(session).list_referrals_of(referrer_tg_id)
            candidates = []
            for inv in invitees:
                if inv.telegram_id == referrer_tg_id:
                    continue
                if f"chref:{inv.telegram_id}" in used_keys:
                    continue
                inv_joined = _ensure_utc(inv.joined_at)
                if unlocked_at and inv_joined and inv_joined < unlocked_at:
                    continue
                candidates.append(inv.telegram_id)

        if not chats or not self.bot:
            return 0, threshold, None

        live_valid: list[int] = []
        for inv_id in candidates:
            missing = await check_user_missing_chats(self.bot, inv_id, chats)
            if not missing:
                live_valid.append(inv_id)

        issued: DiscountCode | None = None
        ct_name: str | None = None
        pkg_names: list[str] = []
        camp_name = ""

        async with self.db_manager.session() as session:
            camp_repo = CampaignRepository(session)
            camp = await camp_repo.get_by_id(campaign_id)
            if not camp or not is_campaign_within_schedule(camp):
                return 0, threshold, None
            prog = await camp_repo.get_or_create_progress(campaign_id, referrer_tg_id)
            if camp.max_claims_per_user > 0 and prog.claims_count >= camp.max_claims_per_user:
                return prog.progress_count, threshold, None
            if await self._is_locked_on_unused_code(session, camp, prog):
                return prog.progress_count, threshold, None

            if len(live_valid) < threshold:
                prog.progress_count = len(live_valid)
                await session.flush()
                return prog.progress_count, threshold, None

            to_spend = live_valid[:threshold]
            recorded_ids: list[int] = []
            for inv_id in to_spend:
                ok = await camp_repo.try_record_credit(
                    campaign_id, referrer_tg_id, f"chref:{inv_id}"
                )
                if ok:
                    recorded_ids.append(inv_id)
            if len(recorded_ids) < threshold:
                prog.progress_count = len(recorded_ids)
                await session.flush()
                return prog.progress_count, threshold, None

            if not await camp_repo.try_increment_total_claims(campaign_id):
                await session.flush()
                return 0, threshold, None

            prog.progress_count = 0
            issued, ct_name, pkg_names = await self._issue_reward_in_session(
                session, camp, referrer_tg_id, prog
            )
            camp_name = camp.name
            await session.flush()

        if issued and self.bot:
            await self.discount_service.notify_user_new_discount(
                referrer_tg_id,
                issued,
                is_referral=True,
                target_ct_name=ct_name,
                allowed_pkg_names=pkg_names,
                campaign_name=camp_name,
            )
        return 0, threshold, issued
