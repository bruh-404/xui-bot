import hashlib
import hmac
import json
import logging
import math
import random
import re
import secrets
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx

from bot.db.models import PaymentInvoice, WalletTxType, utc_now
from bot.db.phase4_repository import PaymentInvoiceRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    BotSettingsRepository,
    CustomerRepository,
    WalletRepository,
)
from bot.ui.formatters import format_currency_amount
from bot.ui.i18n import tr

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


class GatewayError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def parse_bank_sms_amount_toman(sms_text: str) -> int | None:
    if not sms_text:
        return None
    norm = sms_text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    lower = norm.lower()
    if any(neg in lower for neg in ("برداشت", "خرید", "انتقال از", "کسر", "debit", "withdraw")):
        if not any(
            pos in lower
            for pos in ("واریز", "انتقال به", "بستانکار", "به حساب شما", "credit", "deposit")
        ):
            return None

    is_rial = ("ریال" in norm) or ("rial" in lower) or ("irr" in lower)
    is_toman = ("تومان" in norm) or ("تومن" in norm) or ("toman" in lower)

    patterns = [
        r"(?:واریز|مبلغ|انتقال|بستانکار|\+)\s*[:：]?\s*([0-9][0-9,،\.]{2,})",
        r"([0-9][0-9,،]{3,})\s*(?:ریال|تومان|تومن|rial|toman)",
    ]
    raw_num = None
    for pat in patterns:
        m = re.search(pat, norm, flags=re.IGNORECASE)
        if m:
            raw_num = m.group(1)
            break
    if not raw_num:
        return None
    digits = re.sub(r"[^0-9]", "", raw_num)
    if not digits:
        return None
    val = int(digits)
    if val <= 0:
        return None
    if is_rial and not is_toman:
        return val // 10
    return val


class PaymentGatewayService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        bot: "Bot | None" = None,
        campaign_service=None,
        support_crm_service=None,
        default_webapp_url: str = "",
    ):
        self.db_manager = db_manager
        self.bot = bot
        self.campaign_service = campaign_service
        self.support_crm_service = support_crm_service
        self.default_webapp_url = default_webapp_url.rstrip("/")

    async def get_webapp_base(self) -> str:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            custom = (s.webapp_public_url or "").strip().rstrip("/")
        return custom or self.default_webapp_url

    async def ensure_sms_secret(self) -> str:
        async with self.db_manager.session() as session:
            repo = BotSettingsRepository(session)
            s = await repo.get()
            if s.gw_sms_secret:
                return s.gw_sms_secret
            sec = secrets.token_hex(16)
            await repo.update(gw_sms_secret=sec)
            return sec

    async def list_enabled_gateways(self) -> list[str]:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
        enabled: list[str] = []
        if s.gw_sms_card_enabled and s.card_number:
            enabled.append("sms_card")
        if s.gw_stars_enabled:
            enabled.append("stars")
        if s.gw_oxapay_enabled and s.gw_oxapay_merchant_key:
            enabled.append("oxapay")
        if s.gw_nowpayments_enabled and s.gw_nowpayments_api_key:
            enabled.append("nowpayments")
        if s.gw_crypto_direct_enabled and (s.gw_ton_wallet or s.gw_usdt_trc20_wallet):
            enabled.append("crypto_direct")
        if s.gw_zibal_enabled and s.gw_zibal_merchant:
            enabled.append("zibal")
        if s.gw_zarinpal_enabled and s.gw_zarinpal_merchant:
            enabled.append("zarinpal")
        return enabled

    async def create_invoice(
        self,
        customer_tg_id: int,
        gateway: str,
        amount_toman: int,
        lang: str = "fa",
    ) -> dict:
        if amount_toman <= 0:
            raise GatewayError("invalid_amount", tr(lang, "INVALID_NUMBER_POSITIVE"))

        base_url = await self.get_webapp_base()
        invoice_ref = f"INV-{secrets.token_hex(5).upper()}"
        now = utc_now()

        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            inv_repo = PaymentInvoiceRepository(session)

            if gateway == "stars":
                if not s.gw_stars_enabled:
                    raise GatewayError("disabled", tr(lang, "GW_DISABLED"))
                rate = max(1, int(s.gw_stars_rate_toman or 1500))
                stars = max(1, math.ceil(amount_toman / rate))
                inv = await inv_repo.create(
                    invoice_ref=invoice_ref,
                    customer_tg_id=customer_tg_id,
                    gateway="stars",
                    amount_toman=amount_toman,
                    payable_amount_toman=amount_toman,
                    expires_at=now + timedelta(hours=1),
                    crypto_currency="XTR",
                    crypto_amount=str(stars),
                )
                return {"invoice": inv, "stars_amount": stars}

            if gateway == "sms_card":
                if not s.gw_sms_card_enabled or not s.card_number:
                    raise GatewayError("disabled", tr(lang, "GW_DISABLED"))
                active_amts = await inv_repo.list_active_sms_amounts()
                payable = amount_toman
                for _ in range(50):
                    cand = amount_toman + random.randint(13, 987)
                    if cand not in active_amts:
                        payable = cand
                        break
                inv = await inv_repo.create(
                    invoice_ref=invoice_ref,
                    customer_tg_id=customer_tg_id,
                    gateway="sms_card",
                    amount_toman=amount_toman,
                    payable_amount_toman=payable,
                    expires_at=now + timedelta(minutes=30),
                )
                return {
                    "invoice": inv,
                    "payable_amount_toman": payable,
                    "card_number": s.card_number,
                    "card_holder": s.card_holder_name or "—",
                }

            if gateway == "crypto_direct":
                if not s.gw_crypto_direct_enabled or not (
                    s.gw_ton_wallet or s.gw_usdt_trc20_wallet
                ):
                    raise GatewayError("disabled", tr(lang, "GW_DISABLED"))
                memo = f"XUI{secrets.token_hex(4).upper()}"
                ton_rate = max(1, int(s.gw_ton_rate_toman or 250000))
                usd_rate = max(1, int(s.usd_rate_toman or 65000))
                ton_amt = f"{amount_toman / ton_rate:.4f}"
                usdt_amt = f"{amount_toman / usd_rate:.2f}"
                inv = await inv_repo.create(
                    invoice_ref=invoice_ref,
                    customer_tg_id=customer_tg_id,
                    gateway="crypto_direct",
                    amount_toman=amount_toman,
                    payable_amount_toman=amount_toman,
                    expires_at=now + timedelta(hours=2),
                    crypto_currency="TON",
                    crypto_amount=ton_amt,
                    memo_tag=memo,
                )
                return {
                    "invoice": inv,
                    "memo_tag": memo,
                    "ton_wallet": s.gw_ton_wallet or "",
                    "ton_amount": ton_amt,
                    "usdt_wallet": s.gw_usdt_trc20_wallet or "",
                    "usdt_amount": usdt_amt,
                }

            usd_rate = max(1, int(s.usd_rate_toman or 65000))
            oxapay_key = s.gw_oxapay_merchant_key if s.gw_oxapay_enabled else None
            nowp_key = s.gw_nowpayments_api_key if s.gw_nowpayments_enabled else None
            zibal_m = s.gw_zibal_merchant if s.gw_zibal_enabled else None
            zp_m = s.gw_zarinpal_merchant if s.gw_zarinpal_enabled else None

        if gateway == "oxapay":
            if not oxapay_key:
                raise GatewayError("disabled", tr(lang, "GW_DISABLED"))
            usd_val = round(max(0.5, amount_toman / usd_rate), 2)
            payload = {
                "merchant": oxapay_key,
                "amount": usd_val,
                "currency": "USD",
                "orderId": invoice_ref,
                "description": f"Wallet Topup {invoice_ref}",
                "lifeTime": 60,
            }
            if base_url:
                payload["callbackUrl"] = f"{base_url}/webhooks/oxapay"
                payload["returnUrl"] = base_url
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post("https://api.oxapay.com/merchants/request", json=payload)
                data = resp.json()
            if int(data.get("result", 0)) != 100 or not data.get("payLink"):
                raise GatewayError("provider_error", str(data.get("message") or "OxaPay error"))
            ext_id = str(data.get("trackId") or "")
            pay_url = str(data["payLink"])
            async with self.db_manager.session() as session:
                inv = await PaymentInvoiceRepository(session).create(
                    invoice_ref=invoice_ref,
                    customer_tg_id=customer_tg_id,
                    gateway="oxapay",
                    amount_toman=amount_toman,
                    payable_amount_toman=amount_toman,
                    expires_at=now + timedelta(hours=1),
                    external_id=ext_id,
                    pay_url=pay_url,
                    crypto_currency="USD",
                    crypto_amount=str(usd_val),
                )
            return {"invoice": inv, "pay_url": pay_url}

        if gateway == "nowpayments":
            if not nowp_key:
                raise GatewayError("disabled", tr(lang, "GW_DISABLED"))
            usd_val = round(max(1.0, amount_toman / usd_rate), 2)
            payload = {
                "price_amount": usd_val,
                "price_currency": "usd",
                "order_id": invoice_ref,
                "order_description": f"Wallet Topup {invoice_ref}",
            }
            if base_url:
                payload["ipn_callback_url"] = f"{base_url}/webhooks/nowpayments"
                payload["success_url"] = base_url
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.nowpayments.io/v1/invoice",
                    json=payload,
                    headers={"x-api-key": nowp_key},
                )
                data = resp.json()
            if not data.get("invoice_url"):
                raise GatewayError(
                    "provider_error", str(data.get("message") or "NOWPayments error")
                )
            ext_id = str(data.get("id") or "")
            pay_url = str(data["invoice_url"])
            async with self.db_manager.session() as session:
                inv = await PaymentInvoiceRepository(session).create(
                    invoice_ref=invoice_ref,
                    customer_tg_id=customer_tg_id,
                    gateway="nowpayments",
                    amount_toman=amount_toman,
                    payable_amount_toman=amount_toman,
                    expires_at=now + timedelta(hours=1),
                    external_id=ext_id,
                    pay_url=pay_url,
                    crypto_currency="USD",
                    crypto_amount=str(usd_val),
                )
            return {"invoice": inv, "pay_url": pay_url}

        if gateway == "zibal":
            if not zibal_m:
                raise GatewayError("disabled", tr(lang, "GW_DISABLED"))
            cb_url = f"{base_url}/webhooks/zibal" if base_url else "https://example.com/zibal"
            payload = {
                "merchant": zibal_m,
                "amount": amount_toman * 10,
                "callbackUrl": cb_url,
                "orderId": invoice_ref,
                "description": f"Wallet Topup {invoice_ref}",
            }
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post("https://gateway.zibal.ir/v1/request", json=payload)
                data = resp.json()
            if int(data.get("result", 0)) != 100 or not data.get("trackId"):
                raise GatewayError("provider_error", str(data.get("message") or "Zibal error"))
            track_id = str(data["trackId"])
            pay_url = f"https://gateway.zibal.ir/start/{track_id}"
            async with self.db_manager.session() as session:
                inv = await PaymentInvoiceRepository(session).create(
                    invoice_ref=invoice_ref,
                    customer_tg_id=customer_tg_id,
                    gateway="zibal",
                    amount_toman=amount_toman,
                    payable_amount_toman=amount_toman,
                    expires_at=now + timedelta(minutes=30),
                    external_id=track_id,
                    pay_url=pay_url,
                )
            return {"invoice": inv, "pay_url": pay_url}

        if gateway == "zarinpal":
            if not zp_m:
                raise GatewayError("disabled", tr(lang, "GW_DISABLED"))
            cb_url = f"{base_url}/webhooks/zarinpal" if base_url else "https://example.com/zarinpal"
            payload = {
                "merchant_id": zp_m,
                "amount": amount_toman * 10,
                "callback_url": cb_url,
                "description": f"Wallet Topup {invoice_ref}",
            }
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://payment.zarinpal.com/pg/v4/payment/request.json", json=payload
                )
                data = resp.json()
            d_obj = data.get("data") or {}
            if int(d_obj.get("code", 0)) != 100 or not d_obj.get("authority"):
                raise GatewayError("provider_error", "ZarinPal error")
            authority = str(d_obj["authority"])
            pay_url = f"https://payment.zarinpal.com/pg/StartPay/{authority}"
            async with self.db_manager.session() as session:
                inv = await PaymentInvoiceRepository(session).create(
                    invoice_ref=invoice_ref,
                    customer_tg_id=customer_tg_id,
                    gateway="zarinpal",
                    amount_toman=amount_toman,
                    payable_amount_toman=amount_toman,
                    expires_at=now + timedelta(minutes=30),
                    external_id=authority,
                    pay_url=pay_url,
                )
            return {"invoice": inv, "pay_url": pay_url}

        raise GatewayError("unknown_gateway", tr(lang, "GW_DISABLED"))

    async def complete_invoice(
        self, invoice_ref: str, external_id: str | None = None
    ) -> tuple[bool, int, PaymentInvoice | None]:
        async with self.db_manager.session() as session:
            inv_repo = PaymentInvoiceRepository(session)
            inv = await inv_repo.get_by_ref(invoice_ref)
            if not inv:
                return False, 0, None
            marked = await inv_repo.mark_paid_atomic(inv.id, external_id=external_id)
            if not marked:
                return False, 0, inv
            cust_repo = CustomerRepository(session)
            new_bal = await cust_repo.credit_wallet(inv.customer_tg_id, inv.amount_toman)
            await WalletRepository(session).add_transaction(
                customer_tg_id=inv.customer_tg_id,
                tx_type=WalletTxType.TOPUP.value,
                amount_toman=inv.amount_toman,
                gross_amount_toman=inv.amount_toman,
                description=f"شارژ آنلاین ({inv.gateway} - {inv.invoice_ref})",
            )
            cust = await cust_repo.get_by_id(inv.customer_tg_id)
            cust_lang = (cust.language if cust else "fa") or "fa"
            s = await BotSettingsRepository(session).get()
            curr = s.active_currency or "IRT"
            eur_r, usd_r = s.eur_rate_toman, s.usd_rate_toman
            cust_id = inv.customer_tg_id
            amt = inv.amount_toman

        if self.bot:
            try:
                amt_disp = format_currency_amount(amt, curr, eur_r, usd_r, lang=cust_lang)
                bal_disp = format_currency_amount(new_bal, curr, eur_r, usd_r, lang=cust_lang)
                await self.bot.send_message(
                    chat_id=cust_id,
                    text=tr(
                        cust_lang,
                        "GW_PAYMENT_SUCCESS_USER",
                        ref=invoice_ref,
                        amount=amt_disp,
                        balance=bal_disp,
                    ),
                    parse_mode="HTML",
                )
            except Exception as e:
                logger.warning("Failed notifying gateway payment %s: %s", invoice_ref, e)

        if self.campaign_service:
            try:
                await self.campaign_service.trigger_referral_first_topup(cust_id, amt)
            except Exception:
                pass
        if self.support_crm_service:
            await self.support_crm_service.on_customer_activity(cust_id)

        return True, new_bal, inv

    async def handle_oxapay_webhook(self, raw_body: bytes, hmac_header: str) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            key = (s.gw_oxapay_merchant_key or "").strip()
        if not key:
            return False, "not_configured"
        expected = hmac.new(key.encode("utf-8"), raw_body, hashlib.sha512).hexdigest()
        if not hmac.compare_digest(expected.lower(), (hmac_header or "").strip().lower()):
            return False, "invalid_signature"
        data = json.loads(raw_body.decode("utf-8"))
        if str(data.get("status", "")).lower() != "paid":
            return True, "ignored_status"
        order_id = str(data.get("orderId") or "")
        track_id = str(data.get("trackId") or "")
        ok, _, _ = await self.complete_invoice(order_id, external_id=track_id)
        return ok, "paid" if ok else "already_processed"

    async def handle_nowpayments_webhook(self, payload: dict, sig_header: str) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            secret = (s.gw_nowpayments_ipn_secret or "").strip()
        if not secret:
            return False, "not_configured"
        sorted_json = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        expected = hmac.new(secret.encode("utf-8"), sorted_json, hashlib.sha512).hexdigest()
        if not hmac.compare_digest(expected.lower(), (sig_header or "").strip().lower()):
            return False, "invalid_signature"
        if str(payload.get("payment_status", "")).lower() not in ("finished", "confirmed"):
            return True, "ignored_status"
        order_id = str(payload.get("order_id") or "")
        pid = str(payload.get("payment_id") or "")
        ok, _, _ = await self.complete_invoice(order_id, external_id=pid)
        return ok, "paid" if ok else "already_processed"

    async def handle_zibal_callback(self, track_id: str, success_flag: str) -> tuple[bool, str]:
        if str(success_flag) != "1":
            return False, "cancelled"
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            merchant = (s.gw_zibal_merchant or "").strip()
            inv = await PaymentInvoiceRepository(session).get_by_external_id("zibal", track_id)
        if not merchant or not inv:
            return False, "not_found"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://gateway.zibal.ir/v1/verify",
                json={"merchant": merchant, "trackId": int(track_id)},
            )
            data = resp.json()
        if int(data.get("result", 0)) not in (100, 201):
            return False, "verify_failed"
        ok, _, _ = await self.complete_invoice(inv.invoice_ref, external_id=track_id)
        return ok, "paid"

    async def handle_zarinpal_callback(self, authority: str, status_flag: str) -> tuple[bool, str]:
        if str(status_flag).upper() != "OK":
            return False, "cancelled"
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            merchant = (s.gw_zarinpal_merchant or "").strip()
            inv = await PaymentInvoiceRepository(session).get_by_external_id("zarinpal", authority)
        if not merchant or not inv:
            return False, "not_found"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://payment.zarinpal.com/pg/v4/payment/verify.json",
                json={
                    "merchant_id": merchant,
                    "amount": inv.amount_toman * 10,
                    "authority": authority,
                },
            )
            data = resp.json()
        code = int((data.get("data") or {}).get("code", 0))
        if code not in (100, 101):
            return False, "verify_failed"
        ok, _, _ = await self.complete_invoice(inv.invoice_ref, external_id=authority)
        return ok, "paid"

    async def handle_sms_card_webhook(
        self, secret_header: str, sms_text: str, explicit_amount_toman: int | None = None
    ) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            if not s.gw_sms_card_enabled or not s.gw_sms_secret:
                return False, "disabled"
            if not hmac.compare_digest(s.gw_sms_secret, (secret_header or "").strip()):
                return False, "unauthorized"
            amt = (
                int(explicit_amount_toman)
                if explicit_amount_toman
                else parse_bank_sms_amount_toman(sms_text)
            )
            if not amt:
                return False, "amount_not_found"
            inv = await PaymentInvoiceRepository(session).get_pending_by_sms_amount(amt)
            if not inv:
                return False, "no_matching_invoice"
            ref = inv.invoice_ref
        ok, _, _ = await self.complete_invoice(ref, external_id=f"sms:{amt}")
        return ok, ref if ok else "already_paid"

    async def verify_direct_ton_invoice(self, invoice_ref: str) -> tuple[bool, str]:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            wallet_addr = (s.gw_ton_wallet or "").strip()
            inv = await PaymentInvoiceRepository(session).get_by_ref(invoice_ref)
        if not inv or inv.status != "pending" or not wallet_addr or not inv.memo_tag:
            return False, "not_pending"
        expected_nano = int(float(inv.crypto_amount or "0") * 1_000_000_000 * 0.97)
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.get(
                    "https://toncenter.com/api/v2/getTransactions",
                    params={"address": wallet_addr, "limit": 20},
                )
                data = resp.json()
            for tx in data.get("result") or []:
                in_msg = tx.get("in_msg") or {}
                msg_txt = str(in_msg.get("message") or "").strip()
                val_nano = int(in_msg.get("value") or 0)
                if inv.memo_tag in msg_txt and val_nano >= expected_nano:
                    tx_hash = str((tx.get("transaction_id") or {}).get("hash") or inv.memo_tag)
                    ok, _, _ = await self.complete_invoice(invoice_ref, external_id=tx_hash)
                    return ok, "paid"
        except Exception as e:
            logger.debug("TON check failed for %s: %s", invoice_ref, e)
        return False, "not_found_yet"
