import asyncio
import html
import json
import logging
from datetime import timedelta, timezone
from typing import TYPE_CHECKING

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select

from bot.db.extra_repository import SupportTicketRepository
from bot.db.models import (
    BotUser,
    Customer,
    SupportTicket,
    TicketStatus,
    UserStatus,
    WalletTransaction,
    utc_now,
)
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository, CustomerRepository
from bot.panel.regions import format_region_label
from bot.services.wallet import build_telegram_message_link
from bot.ui.formatters import format_bytes, format_jalali_date
from bot.ui.i18n import tr

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


def _build_topic_link(chat_id: int, thread_id: int, message_id: int | None = None) -> str | None:
    raw_id = str(chat_id)
    if not raw_id.startswith("-100") or len(raw_id) <= 4:
        return None
    short = raw_id[4:]
    if message_id:
        return f"https://t.me/c/{short}/{thread_id}/{message_id}"
    return f"https://t.me/c/{short}/{thread_id}"


def _format_customer_topic_name(cust: Customer) -> str:
    base = (cust.full_name or str(cust.telegram_id)).strip()
    if cust.username:
        candidate = f"{base} (@{cust.username})"
    else:
        candidate = f"{base} ({cust.telegram_id})"
    return candidate[:120]


class SupportCRMService:
    def __init__(self, db_manager: DatabaseManager, bot: "Bot | None" = None):
        self.db_manager = db_manager
        self.bot = bot
        self._dir_lock = asyncio.Lock()

    async def build_customer_profile_card_text(self, customer_tg_id: int) -> str | None:
        async with self.db_manager.session() as session:
            cust_repo = CustomerRepository(session)
            cust = await cust_repo.get_by_id(customer_tg_id)
            if not cust:
                return None
            reserved, _ = await cust_repo.get_reserved_balance(customer_tg_id)
            avail = max(0, cust.wallet_balance - reserved)

            subs_res = await session.execute(
                select(BotUser)
                .where(BotUser.customer_tg_id == customer_tg_id)
                .order_by(BotUser.created_at.desc())
            )
            subs = list(subs_res.scalars().all())

            tx_res = await session.execute(
                select(WalletTransaction)
                .where(WalletTransaction.customer_tg_id == customer_tg_id)
                .order_by(WalletTransaction.created_at.desc())
                .limit(8)
            )
            txs = list(tx_res.scalars().all())

            total_topup = sum(
                t.amount_toman for t in txs if t.amount_toman > 0 and t.tx_type == "topup"
            )
            u_tag = f"@{cust.username}" if cust.username else "بدون یوزرنیم"
            join_str = format_jalali_date(cust.joined_at, include_time=False)
            active_subs = [s for s in subs if s.status == UserStatus.ACTIVE.value]
            other_subs = [
                s
                for s in subs
                if s.status != UserStatus.ACTIVE.value and s.status != UserStatus.DELETED.value
            ]

            lines = [
                "📌 <b>پروندهٔ زندهٔ کاربر (به‌روزرسانی خودکار)</b>\n",
                f"👤 نام: <b>{html.escape(cust.full_name)}</b> ({u_tag})",
                f"🆔 آیدی عددی: <code>{cust.telegram_id}</code>",
                f"🌐 زبان: <code>{cust.language}</code> | 📅 عضویت: {join_str}",
                f"👛 موجودی کل: <b>{cust.wallet_balance:,} ت</b> | آزاد: <b>{avail:,} ت</b>"
                + (f" | بلوکه: <b>{reserved:,} ت</b>" if reserved > 0 else ""),
                f"📊 تعداد سرویس فعال: <b>{len(active_subs)}</b> | کل خریداری‌شده: <b>{len(subs)}</b>",
            ]

            if active_subs:
                lines.append("\n🟢 <b>کانفیگ‌های فعال:</b>")
                for s in active_subs[:12]:
                    ct_name = s.config_type.name if s.config_type else s.section
                    reg = ""
                    if s.panel:
                        r = format_region_label(
                            s.panel.region_code, s.panel.region_flag, s.panel.region_name
                        )
                        if r:
                            reg = f" {r}"
                    vol_str = (
                        "نامحدود"
                        if (s.total_bytes == 0 or s.is_fair_use_unlimited)
                        else f"{format_bytes(s.last_known_used_bytes)}/{format_bytes(s.total_bytes)}"
                    )
                    exp_str = (
                        "بدون محدودیت"
                        if s.no_expiry
                        else format_jalali_date(s.expiry_at, include_time=False)
                    )
                    tag = " [تست]" if s.is_test else ""
                    lines.append(
                        f"• <code>{html.escape(s.name)}</code> [{html.escape(ct_name)}{reg}]{tag} — {vol_str} | {exp_str}"
                    )

            if other_subs:
                lines.append("\n📁 <b>سابقهٔ کانفیگ‌های غیرفعال/منقضی:</b>")
                for s in other_subs[:10]:
                    ct_name = s.config_type.name if s.config_type else s.section
                    exp_str = (
                        "بدون محدودیت"
                        if s.no_expiry
                        else format_jalali_date(s.expiry_at, include_time=False)
                    )
                    lines.append(
                        f"• <code>{html.escape(s.name)}</code> [{html.escape(ct_name)}] — {s.status} ({exp_str})"
                    )

            if txs:
                lines.append("\n💳 <b>آخرین تراکنش‌ها و واریزی‌ها:</b>")
                if total_topup > 0:
                    lines.append(f"• مجموع واریزی اخیر: <b>{total_topup:,} تومان</b>")
                for t in txs[:6]:
                    sign = "+" if t.amount_toman >= 0 else ""
                    dt_s = format_jalali_date(t.created_at, include_time=False)
                    desc = html.escape((t.description or t.tx_type)[:60])
                    lines.append(f"• {dt_s}: <b>{sign}{t.amount_toman:,} ت</b> — {desc}")

            text = "\n".join(lines)
            return text[:4000]

    async def ensure_customer_topic(self, customer_tg_id: int) -> tuple[int | None, int | None]:
        if self.bot is None:
            return None, None
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            forum_id = s.support_forum_chat_id
            if not forum_id:
                return None, None
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            if not cust:
                return None, None
            if cust.support_topic_id:
                return int(forum_id), int(cust.support_topic_id)
            topic_name = _format_customer_topic_name(cust)

        created = await self.bot.create_forum_topic(chat_id=forum_id, name=topic_name)
        topic_id = int(created.message_thread_id)
        async with self.db_manager.session() as session:
            await CustomerRepository(session).set_support_topic(customer_tg_id, topic_id)
        await self.sync_customer_topic_card(customer_tg_id)
        return int(forum_id), topic_id

    async def sync_customer_topic_card(self, customer_tg_id: int) -> bool:
        if self.bot is None:
            return False
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            forum_id = s.support_forum_chat_id
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            if not forum_id or not cust or not cust.support_topic_id:
                return False
            topic_id = int(cust.support_topic_id)
            pin_msg_id = cust.support_pin_msg_id

        card_text = await self.build_customer_profile_card_text(customer_tg_id)
        if not card_text:
            return False

        if pin_msg_id:
            try:
                await self.bot.edit_message_text(
                    chat_id=forum_id,
                    message_id=pin_msg_id,
                    text=card_text,
                    parse_mode="HTML",
                )
                return True
            except Exception as e:
                if "message is not modified" in str(e).lower():
                    return True
                logger.debug("Re-creating pinned CRM card for %s: %s", customer_tg_id, e)

        try:
            sent = await self.bot.send_message(
                chat_id=forum_id,
                message_thread_id=topic_id,
                text=card_text,
                parse_mode="HTML",
            )
            new_mid = int(sent.message_id)
            try:
                await self.bot.pin_chat_message(
                    chat_id=forum_id, message_id=new_mid, disable_notification=True
                )
            except Exception:
                pass
            async with self.db_manager.session() as session:
                await CustomerRepository(session).set_support_pin_msg(customer_tg_id, new_mid)
            return True
        except Exception as e:
            logger.warning("Failed syncing CRM card for %s: %s", customer_tg_id, e)
            return False

    async def build_master_directory_chunks(self) -> list[str]:
        now = utc_now()
        cutoff = now - timedelta(days=3)
        async with self.db_manager.session() as session:
            customers = await CustomerRepository(session).list_all_customers()
            subs_res = await session.execute(
                select(BotUser).where(BotUser.status != UserStatus.DELETED.value)
            )
            all_subs = list(subs_res.scalars().all())

        subs_by_cust: dict[int, list[BotUser]] = {}
        for sub in all_subs:
            if sub.customer_tg_id is not None:
                subs_by_cust.setdefault(sub.customer_tg_id, []).append(sub)

        lines: list[str] = [
            f"📋 <b>فهرست کل کاربران ربات ({len(customers)} نفر)</b>",
            f"🕒 آخرین بروزرسانی: <code>{format_jalali_date(now)}</code>\n",
        ]
        for idx, c in enumerate(customers, start=1):
            c_subs = subs_by_cust.get(c.telegram_id, [])
            active_cnt = sum(1 for s in c_subs if s.status == UserStatus.ACTIVE.value)
            u_tag = f" (@{c.username})" if c.username else ""
            base_info = (
                f"{idx}. <b>{html.escape(c.full_name)}</b>{u_tag} [<code>{c.telegram_id}</code>]"
            )
            if active_cnt > 0:
                lines.append(f"{base_info} — 🟢 <b>{active_cnt} کانفیگ فعال</b>")
            else:
                recent_inactive = False
                for s in c_subs:
                    ref_dt = s.expired_or_depleted_at or s.expiry_at
                    if ref_dt is not None:
                        dt_utc = (
                            ref_dt.replace(tzinfo=timezone.utc) if ref_dt.tzinfo is None else ref_dt
                        )
                        if dt_utc >= cutoff:
                            recent_inactive = True
                            break
                if recent_inactive:
                    lines.append(f"{base_info} — 🟡 ۰ کانفیگ فعال")
                else:
                    lines.append(base_info)

        chunks: list[str] = []
        current = ""
        for ln in lines:
            if len(current) + len(ln) + 1 > 3800:
                chunks.append(current)
                current = ln
            else:
                current = f"{current}\n{ln}" if current else ln
        if current:
            chunks.append(current)
        return chunks

    async def sync_master_directory(self) -> bool:
        if self.bot is None:
            return False
        async with self._dir_lock:
            async with self.db_manager.session() as session:
                s = await BotSettingsRepository(session).get()
                forum_id = s.support_forum_chat_id
                raw_ids = s.support_directory_msg_ids
            if not forum_id:
                return False

            existing_ids: list[int] = []
            if raw_ids:
                try:
                    existing_ids = [int(x) for x in json.loads(raw_ids)]
                except Exception:
                    existing_ids = []

            chunks = await self.build_master_directory_chunks()
            new_ids: list[int] = []

            for i, chunk_text in enumerate(chunks):
                if i < len(existing_ids):
                    mid = existing_ids[i]
                    try:
                        await self.bot.edit_message_text(
                            chat_id=forum_id,
                            message_id=mid,
                            text=chunk_text,
                            parse_mode="HTML",
                        )
                        new_ids.append(mid)
                        continue
                    except Exception as e:
                        if "message is not modified" in str(e).lower():
                            new_ids.append(mid)
                            continue
                try:
                    sent = await self.bot.send_message(
                        chat_id=forum_id,
                        text=chunk_text,
                        parse_mode="HTML",
                    )
                    new_mid = int(sent.message_id)
                    new_ids.append(new_mid)
                    try:
                        await self.bot.pin_chat_message(
                            chat_id=forum_id, message_id=new_mid, disable_notification=True
                        )
                    except Exception:
                        pass
                except Exception as e:
                    logger.warning("Failed sending master directory chunk: %s", e)

            for extra_mid in existing_ids[len(chunks) :]:
                try:
                    await self.bot.delete_message(chat_id=forum_id, message_id=extra_mid)
                except Exception:
                    pass

            async with self.db_manager.session() as session:
                await BotSettingsRepository(session).update(
                    support_directory_msg_ids=json.dumps(new_ids)
                )
            return True

    async def on_customer_activity(self, customer_tg_id: int) -> None:
        try:
            await self.sync_customer_topic_card(customer_tg_id)
            await self.sync_master_directory()
        except Exception as e:
            logger.debug("CRM sync skipped for %s: %s", customer_tg_id, e)

    async def submit_customer_ticket_message(
        self,
        customer_tg_id: int,
        text: str | None = None,
        *,
        media_type: str | None = None,
        media_file_id: str | None = None,
        ticket_id: int | None = None,
    ) -> SupportTicket:
        clean_txt = (text or "").strip()
        preview = clean_txt[:140] if clean_txt else f"[{media_type or 'media'}]"

        forum_id, topic_id = await self.ensure_customer_topic(customer_tg_id)

        async with self.db_manager.session() as session:
            t_repo = SupportTicketRepository(session)
            cust = await CustomerRepository(session).get_by_id(customer_tg_id)
            cust_name = cust.full_name if cust else str(customer_tg_id)
            cust_user = f"@{cust.username}" if (cust and cust.username) else "بدون یوزرنیم"

            ticket: SupportTicket | None = None
            if ticket_id:
                cand = await t_repo.get_by_id(ticket_id)
                if cand and cand.customer_tg_id == customer_tg_id:
                    ticket = cand
            if ticket is None:
                ticket = await t_repo.get_latest_open_for_customer(customer_tg_id)
            if ticket is None:
                ticket = await t_repo.create_ticket(
                    customer_tg_id=customer_tg_id,
                    subject=preview,
                    forum_chat_id=forum_id,
                    topic_thread_id=topic_id,
                )
            else:
                await t_repo.update_ticket(
                    ticket.id,
                    status=TicketStatus.OPEN.value,
                    last_message_preview=preview,
                    last_customer_msg_at=utc_now(),
                    forum_chat_id=forum_id or ticket.forum_chat_id,
                    topic_thread_id=topic_id or ticket.topic_thread_id,
                )
            await t_repo.add_message(
                ticket_id=ticket.id,
                sender_role="customer",
                sender_tg_id=customer_tg_id,
                content_text=clean_txt or None,
                media_type=media_type,
                media_file_id=media_file_id,
            )
            tid = ticket.id
            old_gen_mid = ticket.general_queue_msg_id

        if self.bot and forum_id and topic_id:
            header = f"🎫 <b>تیکت #T-{tid}</b> — پیام جدید کاربر:\n\n"
            body = f"{header}{html.escape(clean_txt)}" if clean_txt else header.strip()
            topic_sent_mid: int | None = None
            try:
                if media_type == "photo" and media_file_id:
                    m = await self.bot.send_photo(
                        chat_id=forum_id,
                        message_thread_id=topic_id,
                        photo=media_file_id,
                        caption=body[:1024],
                        parse_mode="HTML",
                    )
                    topic_sent_mid = int(m.message_id)
                elif media_type == "video" and media_file_id:
                    m = await self.bot.send_video(
                        chat_id=forum_id,
                        message_thread_id=topic_id,
                        video=media_file_id,
                        caption=body[:1024],
                        parse_mode="HTML",
                    )
                    topic_sent_mid = int(m.message_id)
                elif media_type == "document" and media_file_id:
                    m = await self.bot.send_document(
                        chat_id=forum_id,
                        message_thread_id=topic_id,
                        document=media_file_id,
                        caption=body[:1024],
                        parse_mode="HTML",
                    )
                    topic_sent_mid = int(m.message_id)
                elif media_type == "voice" and media_file_id:
                    m = await self.bot.send_voice(
                        chat_id=forum_id,
                        message_thread_id=topic_id,
                        voice=media_file_id,
                        caption=body[:1024],
                        parse_mode="HTML",
                    )
                    topic_sent_mid = int(m.message_id)
                else:
                    m = await self.bot.send_message(
                        chat_id=forum_id,
                        message_thread_id=topic_id,
                        text=body[:4096],
                        parse_mode="HTML",
                    )
                    topic_sent_mid = int(m.message_id)
            except Exception as e:
                logger.warning("Failed sending ticket #%s to topic: %s", tid, e)

            if old_gen_mid:
                try:
                    await self.bot.delete_message(chat_id=forum_id, message_id=old_gen_mid)
                except Exception:
                    pass

            topic_link = _build_topic_link(
                forum_id, topic_id, topic_sent_mid
            ) or build_telegram_message_link(forum_id, topic_sent_mid)
            gen_text = (
                f"🔔 <b>تیکت بی‌پاسخ #T-{tid}</b>\n\n"
                f"👤 کاربر: <b>{html.escape(cust_name)}</b> ({cust_user}) [<code>{customer_tg_id}</code>]\n"
                f"💬 پیام: <i>{html.escape(preview)}</i>\n\n"
                "<i>💡 برای پاسخ، داخل تاپیک کاربر بنویسید یا روی همین پیام Reply کنید (پس از پاسخ خودکار از General پاک می‌شود).</i>"
            )
            gen_kb = (
                InlineKeyboardMarkup(
                    inline_keyboard=[
                        [InlineKeyboardButton(text="📂 رفتن به تاپیک کاربر", url=topic_link)]
                    ]
                )
                if topic_link
                else None
            )
            try:
                gen_msg = await self.bot.send_message(
                    chat_id=forum_id,
                    text=gen_text,
                    reply_markup=gen_kb,
                    parse_mode="HTML",
                )
                async with self.db_manager.session() as session:
                    await SupportTicketRepository(session).update_ticket(
                        tid, general_queue_msg_id=int(gen_msg.message_id)
                    )
            except Exception as e:
                logger.warning("Failed sending ticket #%s to General queue: %s", tid, e)

            await self.sync_customer_topic_card(customer_tg_id)
            await self.sync_master_directory()

        async with self.db_manager.session() as session:
            return await SupportTicketRepository(session).get_by_id(tid)

    async def handle_admin_forum_reply(
        self,
        *,
        forum_chat_id: int,
        admin_tg_id: int,
        message_thread_id: int | None,
        reply_to_message_id: int | None,
        admin_message_id: int,
        text: str | None = None,
        media_type: str | None = None,
        media_file_id: str | None = None,
    ) -> bool:
        clean_txt = (text or "").strip()
        if not clean_txt and not media_file_id:
            return False

        from_general = False
        customer_tg_id: int | None = None
        ticket_id: int | None = None
        topic_id: int | None = None
        general_queue_mid: int | None = None
        cust_lang = "fa"

        async with self.db_manager.session() as session:
            t_repo = SupportTicketRepository(session)
            cust_repo = CustomerRepository(session)

            if message_thread_id and message_thread_id != 1:
                cust = await cust_repo.get_by_support_topic(message_thread_id)
                if not cust:
                    return False
                customer_tg_id = cust.telegram_id
                cust_lang = cust.language or "fa"
                topic_id = message_thread_id
                ticket = await t_repo.get_latest_open_for_customer(customer_tg_id)
                if ticket is None:
                    ticket = await t_repo.create_ticket(
                        customer_tg_id=customer_tg_id,
                        subject="پیام ادمین",
                        forum_chat_id=forum_chat_id,
                        topic_thread_id=topic_id,
                    )
                ticket_id = ticket.id
                general_queue_mid = ticket.general_queue_msg_id
            elif reply_to_message_id:
                ticket = await t_repo.get_by_general_queue_msg(forum_chat_id, reply_to_message_id)
                if not ticket:
                    return False
                from_general = True
                customer_tg_id = ticket.customer_tg_id
                ticket_id = ticket.id
                topic_id = ticket.topic_thread_id
                general_queue_mid = ticket.general_queue_msg_id
                cust = await cust_repo.get_by_id(customer_tg_id)
                cust_lang = (cust.language if cust else "fa") or "fa"
                if not topic_id and cust and cust.support_topic_id:
                    topic_id = cust.support_topic_id
            else:
                return False

            await t_repo.add_message(
                ticket_id=ticket_id,
                sender_role="admin",
                sender_tg_id=admin_tg_id,
                content_text=clean_txt or None,
                media_type=media_type,
                media_file_id=media_file_id,
            )
            await t_repo.update_ticket(
                ticket_id,
                status=TicketStatus.ANSWERED.value,
                last_admin_reply_at=utc_now(),
                general_queue_msg_id=None,
            )

        if self.bot and customer_tg_id:
            reply_kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text=tr(cust_lang, "BTN_TICKET_REPLY"),
                            callback_data=f"ticket:reply:{ticket_id}",
                        )
                    ]
                ]
            )
            header = tr(cust_lang, "TICKET_ADMIN_REPLY_HEADER", ticket_id=ticket_id)
            full_body = f"{header}\n\n{html.escape(clean_txt)}" if clean_txt else header
            try:
                if media_type == "photo" and media_file_id:
                    await self.bot.send_photo(
                        chat_id=customer_tg_id,
                        photo=media_file_id,
                        caption=full_body[:1024],
                        reply_markup=reply_kb,
                        parse_mode="HTML",
                    )
                elif media_type == "video" and media_file_id:
                    await self.bot.send_video(
                        chat_id=customer_tg_id,
                        video=media_file_id,
                        caption=full_body[:1024],
                        reply_markup=reply_kb,
                        parse_mode="HTML",
                    )
                elif media_type == "document" and media_file_id:
                    await self.bot.send_document(
                        chat_id=customer_tg_id,
                        document=media_file_id,
                        caption=full_body[:1024],
                        reply_markup=reply_kb,
                        parse_mode="HTML",
                    )
                elif media_type == "voice" and media_file_id:
                    await self.bot.send_voice(
                        chat_id=customer_tg_id,
                        voice=media_file_id,
                        caption=full_body[:1024],
                        reply_markup=reply_kb,
                        parse_mode="HTML",
                    )
                else:
                    await self.bot.send_message(
                        chat_id=customer_tg_id,
                        text=full_body[:4096],
                        reply_markup=reply_kb,
                        parse_mode="HTML",
                    )
            except Exception as e:
                logger.warning("Failed delivering admin reply for ticket #%s: %s", ticket_id, e)

            if from_general and topic_id:
                mirror_txt = (
                    f"👨‍💼 <b>پاسخ ادمین به تیکت #T-{ticket_id} (از General):</b>\n\n"
                    f"{html.escape(clean_txt)}"
                    if clean_txt
                    else f"👨‍💼 <b>پاسخ ادمین به تیکت #T-{ticket_id} (فایل/رسانه از General)</b>"
                )
                try:
                    await self.bot.send_message(
                        chat_id=forum_chat_id,
                        message_thread_id=topic_id,
                        text=mirror_txt[:4096],
                        parse_mode="HTML",
                    )
                except Exception:
                    pass

            if general_queue_mid:
                try:
                    await self.bot.delete_message(
                        chat_id=forum_chat_id, message_id=general_queue_mid
                    )
                except Exception:
                    pass
            if from_general:
                try:
                    await self.bot.delete_message(
                        chat_id=forum_chat_id, message_id=admin_message_id
                    )
                except Exception:
                    pass

        return True
