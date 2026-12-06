from datetime import datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import (
    BackupRecord,
    GiftStatus,
    GiftVoucher,
    SupportMessage,
    SupportTicket,
    TicketStatus,
    utc_now,
)


class GiftVoucherRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        sender_tg_id: int,
        gift_type: str,
        delivery_mode: str,
        amount_toman: int,
        *,
        package_id: int | None = None,
        config_type_id: int | None = None,
        recipient_tg_id: int | None = None,
        recipient_username: str | None = None,
        message_text: str | None = None,
        code: str | None = None,
        code_expires_at: datetime | None = None,
        status: str = GiftStatus.ACTIVE.value,
        redeemed_by_tg_id: int | None = None,
        redeemed_at: datetime | None = None,
        created_bot_user_id: int | None = None,
    ) -> GiftVoucher:
        voucher = GiftVoucher(
            sender_tg_id=sender_tg_id,
            gift_type=gift_type,
            delivery_mode=delivery_mode,
            amount_toman=amount_toman,
            package_id=package_id,
            config_type_id=config_type_id,
            recipient_tg_id=recipient_tg_id,
            recipient_username=recipient_username.lstrip("@").lower()
            if recipient_username
            else None,
            message_text=message_text,
            code=code.upper() if code else None,
            code_expires_at=code_expires_at,
            status=status,
            redeemed_by_tg_id=redeemed_by_tg_id,
            redeemed_at=redeemed_at,
            created_bot_user_id=created_bot_user_id,
        )
        self.session.add(voucher)
        await self.session.flush()
        return voucher

    async def get_by_id(self, voucher_id: int) -> GiftVoucher | None:
        return await self.session.get(GiftVoucher, voucher_id)

    async def get_by_code(self, code: str) -> GiftVoucher | None:
        clean = (code or "").strip().upper()
        stmt = select(GiftVoucher).where(func.upper(GiftVoucher.code) == clean)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_sent_by(self, sender_tg_id: int, limit: int = 30) -> list[GiftVoucher]:
        stmt = (
            select(GiftVoucher)
            .where(GiftVoucher.sender_tg_id == sender_tg_id)
            .order_by(GiftVoucher.created_at.desc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_pending_for_recipient(
        self, telegram_id: int, username: str | None
    ) -> list[GiftVoucher]:
        conds = [GiftVoucher.recipient_tg_id == telegram_id]
        if username:
            conds.append(func.lower(GiftVoucher.recipient_username) == username.lstrip("@").lower())
        stmt = (
            select(GiftVoucher)
            .where(
                GiftVoucher.status == GiftStatus.PENDING_CLAIM.value,
                or_(*conds),
            )
            .order_by(GiftVoucher.created_at.asc())
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def mark_redeemed_atomic(
        self,
        voucher_id: int,
        allowed_statuses: tuple[str, ...],
        redeemed_by_tg_id: int,
        created_bot_user_id: int | None = None,
    ) -> bool:
        values: dict = {
            "status": GiftStatus.REDEEMED.value,
            "redeemed_by_tg_id": redeemed_by_tg_id,
            "recipient_tg_id": redeemed_by_tg_id,
            "redeemed_at": utc_now(),
        }
        if created_bot_user_id is not None:
            values["created_bot_user_id"] = created_bot_user_id
        stmt = (
            update(GiftVoucher)
            .where(GiftVoucher.id == voucher_id, GiftVoucher.status.in_(allowed_statuses))
            .values(**values)
        )
        res = await self.session.execute(stmt)
        return res.rowcount > 0

    async def regenerate_code_atomic(
        self,
        voucher_id: int,
        sender_tg_id: int,
        new_code: str,
        new_expires_at: datetime,
    ) -> bool:
        stmt = (
            update(GiftVoucher)
            .where(
                GiftVoucher.id == voucher_id,
                GiftVoucher.sender_tg_id == sender_tg_id,
                GiftVoucher.status == GiftStatus.ACTIVE.value,
            )
            .values(
                code=new_code.upper(),
                code_expires_at=new_expires_at,
                regen_count=GiftVoucher.regen_count + 1,
            )
        )
        res = await self.session.execute(stmt)
        return res.rowcount > 0


class BackupRecordRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add(
        self,
        period_key: str,
        source_type: str,
        chat_id: int,
        message_id: int,
        file_size_bytes: int,
        *,
        panel_id: int | None = None,
        panel_name: str | None = None,
        thread_id: int | None = None,
    ) -> BackupRecord:
        rec = BackupRecord(
            period_key=period_key,
            source_type=source_type,
            panel_id=panel_id,
            panel_name=panel_name,
            chat_id=chat_id,
            thread_id=thread_id,
            message_id=message_id,
            file_size_bytes=file_size_bytes,
        )
        self.session.add(rec)
        await self.session.flush()
        return rec

    async def list_expired_records(self, chat_id: int, keep_periods: int) -> list[BackupRecord]:
        keep = max(1, int(keep_periods))
        period_stmt = (
            select(BackupRecord.period_key, func.max(BackupRecord.created_at).label("ts"))
            .where(BackupRecord.chat_id == chat_id)
            .group_by(BackupRecord.period_key)
            .order_by(func.max(BackupRecord.created_at).desc())
        )
        res = await self.session.execute(period_stmt)
        period_keys = [row[0] for row in res.all()]
        if len(period_keys) <= keep:
            return []
        old_keys = period_keys[keep:]
        rec_stmt = select(BackupRecord).where(
            BackupRecord.chat_id == chat_id,
            BackupRecord.period_key.in_(old_keys),
        )
        rec_res = await self.session.execute(rec_stmt)
        return list(rec_res.scalars().all())

    async def delete_by_ids(self, ids: list[int]) -> None:
        if not ids:
            return
        await self.session.execute(delete(BackupRecord).where(BackupRecord.id.in_(ids)))

    async def count_distinct_periods(self, chat_id: int) -> int:
        stmt = select(func.count(func.distinct(BackupRecord.period_key))).where(
            BackupRecord.chat_id == chat_id
        )
        res = await self.session.execute(stmt)
        return int(res.scalar_one() or 0)


class SupportTicketRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, ticket_id: int) -> SupportTicket | None:
        return await self.session.get(SupportTicket, ticket_id)

    async def get_latest_open_for_customer(self, customer_tg_id: int) -> SupportTicket | None:
        stmt = (
            select(SupportTicket)
            .where(
                SupportTicket.customer_tg_id == customer_tg_id,
                SupportTicket.status != TicketStatus.CLOSED.value,
            )
            .order_by(SupportTicket.created_at.desc())
            .limit(1)
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_general_queue_msg(
        self, forum_chat_id: int, general_msg_id: int
    ) -> SupportTicket | None:
        stmt = select(SupportTicket).where(
            SupportTicket.forum_chat_id == forum_chat_id,
            SupportTicket.general_queue_msg_id == general_msg_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_for_customer(self, customer_tg_id: int, limit: int = 10) -> list[SupportTicket]:
        stmt = (
            select(SupportTicket)
            .where(SupportTicket.customer_tg_id == customer_tg_id)
            .order_by(SupportTicket.created_at.desc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def create_ticket(
        self,
        customer_tg_id: int,
        subject: str | None = None,
        forum_chat_id: int | None = None,
        topic_thread_id: int | None = None,
    ) -> SupportTicket:
        now = utc_now()
        t = SupportTicket(
            customer_tg_id=customer_tg_id,
            status=TicketStatus.OPEN.value,
            subject=subject[:160] if subject else None,
            last_message_preview=subject[:300] if subject else None,
            forum_chat_id=forum_chat_id,
            topic_thread_id=topic_thread_id,
            last_customer_msg_at=now,
        )
        self.session.add(t)
        await self.session.flush()
        return t

    async def add_message(
        self,
        ticket_id: int,
        sender_role: str,
        sender_tg_id: int,
        content_text: str | None = None,
        media_type: str | None = None,
        media_file_id: str | None = None,
    ) -> SupportMessage:
        msg = SupportMessage(
            ticket_id=ticket_id,
            sender_role=sender_role,
            sender_tg_id=sender_tg_id,
            content_text=content_text,
            media_type=media_type,
            media_file_id=media_file_id,
        )
        self.session.add(msg)
        await self.session.flush()
        return msg

    async def update_ticket(self, ticket_id: int, **kwargs) -> None:
        if not kwargs:
            return
        await self.session.execute(
            update(SupportTicket).where(SupportTicket.id == ticket_id).values(**kwargs)
        )
