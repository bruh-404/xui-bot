from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db.models import ClientApp, PaymentInvoice, TutorialItem, utc_now


class ClientAppRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_all(
        self, *, platform: str | None = None, active_only: bool = False
    ) -> list[ClientApp]:
        stmt = select(ClientApp)
        if platform:
            stmt = stmt.where(ClientApp.platform == platform)
        if active_only:
            stmt = stmt.where(ClientApp.is_active.is_(True))
        stmt = stmt.order_by(
            ClientApp.platform.asc(), ClientApp.sort_order.asc(), ClientApp.id.asc()
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_by_id(self, app_id: int) -> ClientApp | None:
        return await self.session.get(ClientApp, app_id)

    async def get_by_slug(self, slug: str) -> ClientApp | None:
        res = await self.session.execute(select(ClientApp).where(ClientApp.slug == slug))
        return res.scalar_one_or_none()

    async def create(self, **kwargs) -> ClientApp:
        app = ClientApp(**kwargs)
        self.session.add(app)
        await self.session.flush()
        return app

    async def update(self, app_id: int, **kwargs) -> bool:
        if not kwargs:
            return False
        res = await self.session.execute(
            update(ClientApp).where(ClientApp.id == app_id).values(**kwargs)
        )
        return res.rowcount > 0

    async def delete(self, app_id: int) -> bool:
        res = await self.session.execute(delete(ClientApp).where(ClientApp.id == app_id))
        return res.rowcount > 0


class TutorialRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_all(
        self, *, platform: str | None = None, active_only: bool = False
    ) -> list[TutorialItem]:
        stmt = select(TutorialItem)
        if platform:
            stmt = stmt.where(TutorialItem.platform == platform)
        if active_only:
            stmt = stmt.where(TutorialItem.is_active.is_(True))
        stmt = stmt.order_by(TutorialItem.sort_order.asc(), TutorialItem.id.asc())
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_by_id(self, tut_id: int) -> TutorialItem | None:
        return await self.session.get(TutorialItem, tut_id)

    async def get_by_slug(self, slug: str) -> TutorialItem | None:
        res = await self.session.execute(select(TutorialItem).where(TutorialItem.slug == slug))
        return res.scalar_one_or_none()

    async def create(self, **kwargs) -> TutorialItem:
        item = TutorialItem(**kwargs)
        self.session.add(item)
        await self.session.flush()
        return item

    async def update(self, tut_id: int, **kwargs) -> bool:
        if not kwargs:
            return False
        kwargs["updated_at"] = utc_now()
        res = await self.session.execute(
            update(TutorialItem).where(TutorialItem.id == tut_id).values(**kwargs)
        )
        return res.rowcount > 0

    async def delete(self, tut_id: int) -> bool:
        res = await self.session.execute(delete(TutorialItem).where(TutorialItem.id == tut_id))
        return res.rowcount > 0


class PaymentInvoiceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        invoice_ref: str,
        customer_tg_id: int,
        gateway: str,
        amount_toman: int,
        payable_amount_toman: int,
        expires_at: datetime,
        *,
        external_id: str | None = None,
        pay_url: str | None = None,
        crypto_currency: str | None = None,
        crypto_amount: str | None = None,
        memo_tag: str | None = None,
    ) -> PaymentInvoice:
        inv = PaymentInvoice(
            invoice_ref=invoice_ref,
            customer_tg_id=customer_tg_id,
            gateway=gateway,
            amount_toman=amount_toman,
            payable_amount_toman=payable_amount_toman,
            external_id=external_id,
            pay_url=pay_url,
            crypto_currency=crypto_currency,
            crypto_amount=crypto_amount,
            memo_tag=memo_tag,
            status="pending",
            expires_at=expires_at,
        )
        self.session.add(inv)
        await self.session.flush()
        return inv

    async def get_by_ref(self, invoice_ref: str) -> PaymentInvoice | None:
        res = await self.session.execute(
            select(PaymentInvoice).where(PaymentInvoice.invoice_ref == invoice_ref)
        )
        return res.scalar_one_or_none()

    async def get_by_external_id(self, gateway: str, external_id: str) -> PaymentInvoice | None:
        res = await self.session.execute(
            select(PaymentInvoice).where(
                PaymentInvoice.gateway == gateway,
                PaymentInvoice.external_id == str(external_id),
            )
        )
        return res.scalar_one_or_none()

    async def get_pending_by_sms_amount(self, payable_amount_toman: int) -> PaymentInvoice | None:
        now = utc_now()
        res = await self.session.execute(
            select(PaymentInvoice)
            .where(
                PaymentInvoice.gateway == "sms_card",
                PaymentInvoice.status == "pending",
                PaymentInvoice.payable_amount_toman == payable_amount_toman,
                PaymentInvoice.expires_at >= now,
            )
            .order_by(PaymentInvoice.created_at.desc())
            .limit(1)
        )
        return res.scalar_one_or_none()

    async def list_pending_by_gateway(self, gateway: str) -> list[PaymentInvoice]:
        now = utc_now()
        res = await self.session.execute(
            select(PaymentInvoice).where(
                PaymentInvoice.gateway == gateway,
                PaymentInvoice.status == "pending",
                PaymentInvoice.expires_at >= now,
            )
        )
        return list(res.scalars().all())

    async def list_active_sms_amounts(self) -> set[int]:
        now = utc_now()
        res = await self.session.execute(
            select(PaymentInvoice.payable_amount_toman).where(
                PaymentInvoice.gateway == "sms_card",
                PaymentInvoice.status == "pending",
                PaymentInvoice.expires_at >= now,
            )
        )
        return {int(row[0]) for row in res.all()}

    async def mark_paid_atomic(self, invoice_id: int, external_id: str | None = None) -> bool:
        values: dict = {"status": "paid", "paid_at": utc_now()}
        if external_id:
            values["external_id"] = str(external_id)
        res = await self.session.execute(
            update(PaymentInvoice)
            .where(PaymentInvoice.id == invoice_id, PaymentInvoice.status == "pending")
            .values(**values)
        )
        return res.rowcount > 0

    async def update_external(
        self, invoice_id: int, *, external_id: str | None = None, pay_url: str | None = None
    ) -> None:
        values: dict = {}
        if external_id is not None:
            values["external_id"] = str(external_id)
        if pay_url is not None:
            values["pay_url"] = pay_url
        if values:
            await self.session.execute(
                update(PaymentInvoice).where(PaymentInvoice.id == invoice_id).values(**values)
            )
