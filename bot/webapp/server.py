import html
import logging
from datetime import timedelta, timezone
from pathlib import Path
from typing import Annotated, Any

import psutil
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func, select

from bot.db.extra_repository import SupportTicketRepository
from bot.db.models import (
    AdminRole,
    BotUser,
    Customer,
    PaymentReceipt,
    ReceiptStatus,
    UserStatus,
    WalletTransaction,
    WalletTxType,
    utc_now,
)
from bot.db.phase4_repository import ClientAppRepository, TutorialRepository
from bot.db.repository import AdminRepository
from bot.db.store_repository import (
    BotSettingsRepository,
    ConfigTypeRepository,
    CustomerRepository,
    PackageRepository,
    PanelServerRepository,
    StoreCategoryRepository,
)
from bot.panel.regions import format_region_label
from bot.services.apps_tutorials import build_app_deep_link
from bot.services.gateways import GatewayError
from bot.services.gifts import GiftError
from bot.services.store import StoreError
from bot.ui.qr import generate_qr_png_bytes
from bot.webapp.auth import verify_telegram_init_data

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"
TUTORIALS_MEDIA_DIR = Path(__file__).resolve().parents[2] / "assets" / "tutorials"


class LangReq(BaseModel):
    lang: str


class CheckoutPreviewReq(BaseModel):
    package_id: int | None = None
    config_type_id: int | None = None
    volume_gb: float | None = None
    discount_code: str | None = None
    disable_discount: bool = False


class CheckoutBuyReq(BaseModel):
    package_id: int | None = None
    config_type_id: int | None = None
    volume_gb: float | None = None
    discount_code: str | None = None
    skip_auto_discount: bool = False


class AutoRenewReq(BaseModel):
    enabled: bool


class ExtraTrafficReq(BaseModel):
    volume_gb: float


class GatewayInvoiceReq(BaseModel):
    gateway: str
    amount_toman: int


class GiftPurchaseReq(BaseModel):
    gift_type: str
    delivery_mode: str
    amount_toman: int = 0
    package_id: int | None = None
    recipient_identifier: str | None = None
    message_text: str | None = None


class GiftRedeemReq(BaseModel):
    code: str


class TicketCreateReq(BaseModel):
    text: str
    ticket_id: int | None = None


class ReceiptActionReq(BaseModel):
    action: str
    new_amount_toman: int | None = None
    reason: str | None = None


class ToggleUpdateReq(BaseModel):
    field: str
    value: bool


def create_webapp(ctx: dict[str, Any]) -> FastAPI:
    app = FastAPI(title="xui-bot Telegram Mini App", docs_url=None, redoc_url=None)
    app.state.ctx = ctx

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    async def get_auth_user(
        x_telegram_init_data: Annotated[str, Header(alias="X-Telegram-Init-Data")] = "",
    ) -> dict[str, Any]:
        bot_token = ctx["settings"].bot_token
        verified = verify_telegram_init_data(x_telegram_init_data, bot_token)
        if not verified:
            raise HTTPException(status_code=401, detail="invalid_telegram_init_data")
        tg_id = int(verified["telegram_id"])
        db_manager = ctx["db_manager"]
        super_id = int(ctx["settings"].super_admin_id)
        async with db_manager.session() as session:
            cust_repo = CustomerRepository(session)
            full_name = f"{verified['first_name']} {verified['last_name']}".strip() or str(tg_id)
            cust, _ = await cust_repo.upsert_on_start(
                telegram_id=tg_id,
                username=verified.get("username"),
                full_name=full_name,
                language_code=verified.get("language_code"),
            )
            if cust.is_blocked:
                raise HTTPException(status_code=403, detail="user_blocked")
            adm = await AdminRepository(session).get_by_id(tg_id)
            is_super = tg_id == super_id or (
                adm is not None and adm.is_active and adm.role == AdminRole.SUPER_ADMIN.value
            )
            is_admin = is_super or (adm is not None and adm.is_active)
            return {
                "telegram_id": tg_id,
                "customer": cust,
                "lang": cust.language or "fa",
                "is_admin": is_admin,
                "is_super_admin": is_super,
            }

    AuthUser = Annotated[dict[str, Any], Depends(get_auth_user)]

    async def require_admin(user: AuthUser) -> dict[str, Any]:
        if not user["is_admin"]:
            raise HTTPException(status_code=403, detail="admin_only")
        return user

    AdminUser = Annotated[dict[str, Any], Depends(require_admin)]

    @app.get("/health")
    async def health():
        return {"ok": True, "service": "xui-bot-webapp"}

    @app.get("/", response_class=HTMLResponse)
    async def serve_index():
        idx = STATIC_DIR / "index.html"
        if not idx.exists():
            return HTMLResponse("<h3>Mini App not installed</h3>", status_code=404)
        return HTMLResponse(idx.read_text(encoding="utf-8"))

    @app.get("/media/tutorials/{filename}")
    async def serve_tutorial_media(filename: str):
        safe_name = Path(filename).name
        target = TUTORIALS_MEDIA_DIR / safe_name
        if not target.exists() or not target.is_file():
            raise HTTPException(status_code=404, detail="not_found")
        return FileResponse(str(target), media_type="video/mp4")

    @app.get("/open/{app_slug}", response_class=HTMLResponse)
    async def one_click_app_redirector(
        app_slug: str,
        u: Annotated[str, Query()] = "",
        n: Annotated[str, Query()] = "VPN",
    ):
        db_manager = ctx["db_manager"]
        async with db_manager.session() as session:
            app_row = await ClientAppRepository(session).get_by_slug(app_slug)
        if not app_row:
            return HTMLResponse("<h3>Application not found</h3>", status_code=404)
        deep_link = build_app_deep_link(app_row, u, n) if u else None
        safe_app_name = html.escape(app_row.name)
        safe_dl = html.escape(app_row.download_url)
        safe_ver = html.escape(app_row.latest_version or "Latest")
        safe_sub = html.escape(u)
        safe_deep = html.escape(deep_link or "")
        js_deep = (deep_link or "").replace("\\", "\\\\").replace("'", "\\'")
        auto_script = (
            f"setTimeout(function(){{window.location.href='{js_deep}';}},220);" if deep_link else ""
        )
        open_btn = (
            f'<a class="btn primary" href="{safe_deep}">⚡ Open {safe_app_name} &amp; Import</a>'
            if deep_link
            else ""
        )
        page = (
            "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'/>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'/>"
            f"<title>Open {safe_app_name}</title>"
            "<style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;"
            "background:#0f172a;color:#f8fafc;font-family:system-ui,-apple-system,sans-serif;padding:20px;}"
            ".card{max-width:420px;width:100%;background:#1e293b;border:1px solid #334155;border-radius:20px;"
            "padding:24px;text-align:center;box-shadow:0 20px 50px rgba(0,0,0,.4);}"
            "h2{margin:0 0 8px;font-size:22px;}p{color:#94a3b8;font-size:14px;line-height:1.6;}"
            ".btn{display:block;text-decoration:none;padding:13px 16px;border-radius:12px;font-weight:600;"
            "margin-top:12px;border:none;cursor:pointer;width:100%;box-sizing:border-box;font-size:15px;}"
            ".primary{background:#38bdf8;color:#0f172a;}.secondary{background:#334155;color:#f8fafc;}"
            ".ghost{background:transparent;border:1px solid #475569;color:#cbd5e1;}</style></head><body>"
            f"<div class='card'><h2>⚡ {safe_app_name}</h2>"
            "<p>Launching app automatically... If it is not installed yet, download the latest version below.</p>"
            f"{open_btn}"
            f"<a class='btn secondary' href='{safe_dl}' target='_blank'>⬇️ Download {safe_app_name} ({safe_ver})</a>"
            f"<button class='btn ghost' onclick=\"navigator.clipboard.writeText('{safe_sub}');this.innerText='✅ Copied!';\">"
            "📋 Copy Subscription Link</button></div>"
            f"<script>{auto_script}</script></body></html>"
        )
        return HTMLResponse(page)

    @app.post("/webhooks/oxapay")
    async def webhook_oxapay(request: Request):
        raw = await request.body()
        sig = request.headers.get("hmac", "")
        ok, status = await ctx["gateway_service"].handle_oxapay_webhook(raw, sig)
        if not ok and status == "invalid_signature":
            raise HTTPException(status_code=403, detail="invalid_signature")
        return {"ok": ok, "status": status}

    @app.post("/webhooks/nowpayments")
    async def webhook_nowpayments(request: Request):
        payload = await request.json()
        sig = request.headers.get("x-nowpayments-sig", "")
        ok, status = await ctx["gateway_service"].handle_nowpayments_webhook(payload, sig)
        if not ok and status == "invalid_signature":
            raise HTTPException(status_code=403, detail="invalid_signature")
        return {"ok": ok, "status": status}

    @app.get("/webhooks/zibal", response_class=HTMLResponse)
    async def webhook_zibal(trackId: str = "", success: str = "0"):
        ok, _ = await ctx["gateway_service"].handle_zibal_callback(trackId, success)
        msg = (
            "✅ پرداخت با موفقیت تایید و کیف پول شما شارژ شد! می‌توانید به ربات تلگرام برگردید."
            if ok
            else "❌ پرداخت ناموفق یا لغو شد. لطفاً به ربات تلگرام بازگردید."
        )
        return HTMLResponse(
            f"<html dir='rtl'><body style='background:#0f172a;color:#f8fafc;font-family:tahoma;display:flex;align-items:center;justify-content:center;height:100vh;text-align:center'><h2>{msg}</h2></body></html>"
        )

    @app.get("/webhooks/zarinpal", response_class=HTMLResponse)
    async def webhook_zarinpal(Authority: str = "", Status: str = "NOK"):
        ok, _ = await ctx["gateway_service"].handle_zarinpal_callback(Authority, Status)
        msg = (
            "✅ پرداخت با موفقیت تایید و کیف پول شما شارژ شد! می‌توانید به ربات تلگرام برگردید."
            if ok
            else "❌ پرداخت ناموفق یا لغو شد. لطفاً به ربات تلگرام بازگردید."
        )
        return HTMLResponse(
            f"<html dir='rtl'><body style='background:#0f172a;color:#f8fafc;font-family:tahoma;display:flex;align-items:center;justify-content:center;height:100vh;text-align:center'><h2>{msg}</h2></body></html>"
        )

    @app.post("/webhooks/sms-card")
    async def webhook_sms_card(
        request: Request,
        x_sms_secret: Annotated[str, Header(alias="X-SMS-Secret")] = "",
    ):
        try:
            body = await request.json()
        except Exception:
            raw = (await request.body()).decode("utf-8", errors="ignore")
            body = {"text": raw}
        sms_text = str(body.get("text") or body.get("message") or body.get("body") or "")
        explicit_amt = body.get("amount")
        ok, status = await ctx["gateway_service"].handle_sms_card_webhook(
            x_sms_secret,
            sms_text,
            explicit_amount_toman=int(explicit_amt) if str(explicit_amt or "").isdigit() else None,
        )
        if not ok and status == "unauthorized":
            raise HTTPException(status_code=403, detail="unauthorized")
        return {"ok": ok, "status": status}

    @app.get("/api/me")
    async def api_me(user: AuthUser):
        db_manager = ctx["db_manager"]
        tg_id = user["telegram_id"]
        async with db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            cust_repo = CustomerRepository(session)
            cust = await cust_repo.get_by_id(tg_id)
            reserved, res_items = await cust_repo.get_reserved_balance(tg_id)
        enabled_gws = await ctx["gateway_service"].list_enabled_gateways()
        return {
            "telegram_id": tg_id,
            "full_name": cust.full_name,
            "username": cust.username,
            "lang": cust.language or "fa",
            "currency": s.active_currency or "IRT",
            "eur_rate": s.eur_rate_toman,
            "usd_rate": s.usd_rate_toman,
            "wallet_balance": cust.wallet_balance,
            "reserved_balance": reserved,
            "available_balance": max(0, cust.wallet_balance - reserved),
            "reserved_items": [{"name": n, "amount": a} for n, a in res_items],
            "is_admin": user["is_admin"],
            "is_super_admin": user["is_super_admin"],
            "features": {
                "show_region": bool(s.show_region_enabled),
                "extra_traffic": bool(s.extra_traffic_enabled),
                "auto_renew": bool(s.auto_renew_enabled),
                "link_reset": bool(s.link_reset_enabled),
                "gifts": bool(s.gifts_enabled),
                "gift_direct": bool(s.gift_direct_enabled),
                "gift_code": bool(s.gift_code_enabled),
                "gift_ttl_hours": int(s.gift_code_ttl_hours or 48),
                "support_forum": bool(s.support_forum_chat_id),
                "card_number": s.card_number or "",
                "card_holder": s.card_holder_name or "",
            },
            "enabled_gateways": enabled_gws,
        }

    @app.post("/api/lang")
    async def api_set_lang(req: LangReq, user: AuthUser):
        async with ctx["db_manager"].session() as session:
            new_lang = await CustomerRepository(session).set_language(user["telegram_id"], req.lang)
        return {"ok": True, "lang": new_lang}

    @app.get("/api/services")
    async def api_services(user: AuthUser):
        tg_id = user["telegram_id"]
        lang = user["lang"]
        store_service = ctx["store_service"]
        subs = await store_service.list_customer_packages(tg_id)
        out = []
        now = utc_now()
        async with ctx["db_manager"].session() as session:
            s = await BotSettingsRepository(session).get()
            show_reg = bool(s.show_region_enabled)
            extra_on = bool(s.extra_traffic_enabled)
            ar_on = bool(s.auto_renew_enabled)
            lr_on = bool(s.link_reset_enabled)

        for u in subs:
            sub_url = await ctx["user_service"].get_sub_url(u.sub_id, panel_id=u.panel_id)
            exp = (
                u.expiry_at.replace(tzinfo=timezone.utc)
                if u.expiry_at.tzinfo is None
                else u.expiry_at
            )
            rem_sec = 0 if u.no_expiry else max(0, int((exp - now).total_seconds()))
            is_unlim = u.total_bytes == 0 or bool(u.is_fair_use_unlimited)
            used_b = int(u.last_known_used_bytes or 0)
            total_b = int(u.total_bytes or 0)
            pct_used = (
                0 if (is_unlim or total_b <= 0) else min(100, round((used_b / total_b) * 100, 1))
            )
            reg_lbl = ""
            if show_reg and u.panel:
                reg_lbl = format_region_label(
                    u.panel.region_code, u.panel.region_flag, u.panel.region_name, lang=lang
                )
            can_extra = False
            extra_price = 0
            if extra_on and not u.is_test:
                pkg, ct = u.package, u.config_type
                if pkg and pkg.allow_extra_traffic:
                    extra_price = pkg.extra_traffic_price_per_gb or (
                        ct.extra_traffic_price_per_gb if ct else 0
                    )
                    can_extra = extra_price > 0
                elif ct and ct.allow_extra_traffic and ct.extra_traffic_price_per_gb > 0:
                    extra_price = ct.extra_traffic_price_per_gb
                    can_extra = True
            out.append(
                {
                    "id": u.id,
                    "name": u.name,
                    "config_type": u.config_type.name if u.config_type else u.section,
                    "region": reg_lbl,
                    "status": u.status,
                    "is_test": bool(u.is_test),
                    "is_unlimited": is_unlim,
                    "no_expiry": bool(u.no_expiry),
                    "used_bytes": used_b,
                    "total_bytes": total_b,
                    "remaining_bytes": max(0, total_b - used_b) if not is_unlim else 0,
                    "percent_used": pct_used,
                    "remaining_seconds": rem_sec,
                    "expiry_iso": None if u.no_expiry else exp.isoformat(),
                    "limit_ip": u.limit_ip,
                    "sub_url": sub_url,
                    "auto_renew_enabled": bool(u.auto_renew_enabled),
                    "auto_renew_reserved_toman": int(u.auto_renew_reserved_toman or 0),
                    "can_renew": store_service.is_service_renewable(u),
                    "can_extra_traffic": can_extra,
                    "extra_traffic_price_per_gb": int(extra_price),
                    "can_auto_renew": bool(ar_on and not u.is_test and not u.no_expiry),
                    "can_reset_link": bool(
                        lr_on and not u.is_test and u.status == UserStatus.ACTIVE.value
                    ),
                }
            )
        return {"services": out}

    @app.get("/api/services/{service_id}/qr")
    async def api_service_qr(service_id: int, user: AuthUser):
        try:
            card = await ctx["store_service"].get_customer_package_details(
                user["telegram_id"], service_id
            )
        except Exception as e:
            raise HTTPException(status_code=404, detail="not_found") from e
        png = generate_qr_png_bytes(card["sub_url"])
        return Response(content=png, media_type="image/png")

    @app.post("/api/services/{service_id}/reset-link")
    async def api_reset_link(service_id: int, user: AuthUser):
        try:
            bot_user, _, sub_url = await ctx["store_service"].reset_customer_subscription_link(
                user["telegram_id"], service_id, lang=user["lang"]
            )
        except StoreError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        if ctx.get("support_crm_service"):
            await ctx["support_crm_service"].on_customer_activity(user["telegram_id"])
        return {"ok": True, "name": bot_user.name, "sub_url": sub_url}

    @app.post("/api/services/{service_id}/auto-renew")
    async def api_toggle_auto_renew(service_id: int, req: AutoRenewReq, user: AuthUser):
        try:
            if req.enabled:
                info = await ctx["store_service"].enable_auto_renew(
                    user["telegram_id"], service_id, lang=user["lang"]
                )
            else:
                info = await ctx["store_service"].disable_auto_renew(
                    user["telegram_id"], service_id, lang=user["lang"]
                )
        except StoreError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        return {"ok": True, "info": info}

    @app.post("/api/services/{service_id}/extra-traffic")
    async def api_buy_extra_traffic(service_id: int, req: ExtraTrafficReq, user: AuthUser):
        try:
            _, summary = await ctx["store_service"].purchase_extra_traffic(
                user["telegram_id"], service_id, req.volume_gb, lang=user["lang"]
            )
        except StoreError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        if ctx.get("support_crm_service"):
            await ctx["support_crm_service"].on_customer_activity(user["telegram_id"])
        return {"ok": True, "summary": summary}

    @app.post("/api/services/{service_id}/renew")
    async def api_renew_service(service_id: int, user: AuthUser):
        try:
            _, summary = await ctx["store_service"].renew_service(
                user["telegram_id"], service_id, lang=user["lang"]
            )
        except StoreError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        if ctx.get("support_crm_service"):
            await ctx["support_crm_service"].on_customer_activity(user["telegram_id"])
        return {"ok": True, "summary": summary}

    @app.get("/api/catalog")
    async def api_catalog(user: AuthUser):
        lang = user["lang"]
        async with ctx["db_manager"].session() as session:
            s = await BotSettingsRepository(session).get()
            cats = await StoreCategoryRepository(session).list_all(active_only=True)
            cts = await ConfigTypeRepository(session).list_all(active_only=True)
            pkgs_map: dict[int, list[dict]] = {}
            pkg_repo = PackageRepository(session)
            for ct in cts:
                pkgs = await pkg_repo.list_for_config_type(ct.id, active_only=True)
                pkgs_map[ct.id] = [
                    {
                        "id": p.id,
                        "name": p.name,
                        "volume_gb": p.volume_gb,
                        "is_fair_use_unlimited": bool(p.is_fair_use_unlimited),
                        "duration_days": p.duration_days,
                        "limit_ip": p.limit_ip,
                        "price_toman": p.price_toman,
                    }
                    for p in pkgs
                ]
        return {
            "show_region": bool(s.show_region_enabled),
            "categories": [
                {"id": c.id, "name": c.name, "description": c.description or ""} for c in cats
            ],
            "config_types": [
                {
                    "id": ct.id,
                    "name": ct.name,
                    "category_id": ct.category_id,
                    "region": format_region_label(
                        ct.panel.region_code, ct.panel.region_flag, ct.panel.region_name, lang=lang
                    )
                    if (s.show_region_enabled and ct.panel)
                    else "",
                    "allow_custom_gb": bool(ct.allow_custom_gb and ct.price_per_gb > 0),
                    "price_per_gb": ct.price_per_gb,
                    "custom_gb_min": ct.custom_gb_min,
                    "custom_gb_max": ct.custom_gb_max,
                    "custom_gb_default_days": ct.custom_gb_default_days,
                    "packages": pkgs_map.get(ct.id, []),
                }
                for ct in cts
            ],
        }

    @app.post("/api/checkout/preview")
    async def api_checkout_preview(req: CheckoutPreviewReq, user: AuthUser):
        tg_id = user["telegram_id"]
        async with ctx["db_manager"].session() as session:
            if req.package_id:
                pkg = await PackageRepository(session).get_by_id(req.package_id)
                if not pkg:
                    raise HTTPException(status_code=404, detail="package_not_found")
                gross = int(pkg.price_toman)
                ct_id = pkg.config_type_id
                pkg_id = pkg.id
            elif req.config_type_id and req.volume_gb:
                ct = await ConfigTypeRepository(session).get_by_id(req.config_type_id)
                if not ct:
                    raise HTTPException(status_code=404, detail="config_type_not_found")
                gross = int(round(req.volume_gb * ct.price_per_gb))
                ct_id = ct.id
                pkg_id = None
            else:
                raise HTTPException(status_code=400, detail="invalid_request")

        disc_svc = ctx["discount_service"]
        eligible = await disc_svc.list_eligible_codes_for_checkout(
            customer_tg_id=tg_id,
            gross_amount=gross,
            config_type_id=ct_id,
            package_id=pkg_id,
        )
        chosen = (
            None
            if req.disable_discount
            else (req.discount_code or (eligible[0]["code"] if eligible else None))
        )
        preview = await ctx["store_service"].preview_checkout_price(
            customer_tg_id=tg_id,
            gross_price=gross,
            config_type_id=ct_id,
            package_id=pkg_id,
            discount_code=chosen,
            skip_auto_discount=req.disable_discount,
        )
        return {
            "gross_price": gross,
            "discount_amount": preview["discount_amount"],
            "final_price": preview["final_price"],
            "applied_code": chosen if preview["discount_amount"] > 0 else None,
            "eligible_codes": eligible,
        }

    @app.post("/api/checkout/buy")
    async def api_checkout_buy(req: CheckoutBuyReq, user: AuthUser):
        tg_id = user["telegram_id"]
        try:
            if req.package_id:
                bot_user, links, sub_url, summary = await ctx["store_service"].purchase_package(
                    customer_tg_id=tg_id,
                    package_id=req.package_id,
                    discount_code=req.discount_code,
                    skip_auto_discount=req.skip_auto_discount,
                )
            elif req.config_type_id and req.volume_gb:
                bot_user, links, sub_url, summary = await ctx["store_service"].purchase_custom_gb(
                    customer_tg_id=tg_id,
                    config_type_id=req.config_type_id,
                    volume_gb=req.volume_gb,
                    discount_code=req.discount_code,
                    skip_auto_discount=req.skip_auto_discount,
                )
            else:
                raise HTTPException(status_code=400, detail="invalid_request")
        except StoreError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        if ctx.get("support_crm_service"):
            await ctx["support_crm_service"].on_customer_activity(tg_id)
        return {
            "ok": True,
            "service_id": bot_user.id,
            "name": bot_user.name,
            "sub_url": sub_url,
            "links": links,
            "summary": summary,
        }

    @app.post("/api/wallet/gateway")
    async def api_wallet_gateway(req: GatewayInvoiceReq, user: AuthUser):
        try:
            res = await ctx["gateway_service"].create_invoice(
                user["telegram_id"], req.gateway, req.amount_toman, lang=user["lang"]
            )
        except GatewayError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        inv = res["invoice"]
        return {
            "ok": True,
            "invoice_ref": inv.invoice_ref,
            "gateway": inv.gateway,
            "pay_url": res.get("pay_url"),
            "payable_amount_toman": inv.payable_amount_toman,
            "stars_amount": res.get("stars_amount"),
            "card_number": res.get("card_number"),
            "card_holder": res.get("card_holder"),
            "memo_tag": res.get("memo_tag"),
            "ton_wallet": res.get("ton_wallet"),
            "ton_amount": res.get("ton_amount"),
            "usdt_wallet": res.get("usdt_wallet"),
            "usdt_amount": res.get("usdt_amount"),
        }

    @app.get("/api/gifts")
    async def api_list_gifts(user: AuthUser):
        gifts = await ctx["gift_service"].list_my_sent_gifts(user["telegram_id"])
        now = utc_now()
        out = []
        for g in gifts:
            exp = (
                g.code_expires_at.replace(tzinfo=timezone.utc)
                if (g.code_expires_at and g.code_expires_at.tzinfo is None)
                else g.code_expires_at
            )
            out.append(
                {
                    "id": g.id,
                    "gift_type": g.gift_type,
                    "delivery_mode": g.delivery_mode,
                    "amount_toman": g.amount_toman,
                    "code": g.code,
                    "status": g.status,
                    "is_expired": bool(exp and now > exp),
                    "expires_iso": exp.isoformat() if exp else None,
                    "can_regenerate": bool(g.delivery_mode == "code" and g.status == "active"),
                }
            )
        return {"gifts": out}

    @app.post("/api/gifts/purchase")
    async def api_gift_purchase(req: GiftPurchaseReq, user: AuthUser):
        rec_tg_id = None
        rec_uname = None
        if req.delivery_mode == "direct":
            info = await ctx["gift_service"].resolve_recipient(req.recipient_identifier or "")
            if not info:
                raise HTTPException(status_code=400, detail="invalid_recipient")
            rec_tg_id = info["telegram_id"]
            rec_uname = info["username"]
        try:
            res = await ctx["gift_service"].purchase_gift(
                sender_tg_id=user["telegram_id"],
                gift_type=req.gift_type,
                delivery_mode=req.delivery_mode,
                amount_toman=req.amount_toman,
                package_id=req.package_id,
                recipient_tg_id=rec_tg_id,
                recipient_username=rec_uname,
                message_text=req.message_text,
                lang=user["lang"],
            )
        except GiftError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        v = res["voucher"]
        return {"ok": True, "id": v.id, "code": v.code, "status": v.status}

    @app.post("/api/gifts/redeem")
    async def api_gift_redeem(req: GiftRedeemReq, user: AuthUser):
        try:
            res = await ctx["gift_service"].redeem_gift_code(
                user["telegram_id"], req.code, lang=user["lang"]
            )
        except GiftError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        v = res["voucher"]
        return {
            "ok": True,
            "gift_type": v.gift_type,
            "amount_toman": v.amount_toman,
            "sub_url": res.get("sub_url"),
        }

    @app.post("/api/gifts/{voucher_id}/regenerate")
    async def api_gift_regen(voucher_id: int, user: AuthUser):
        try:
            v = await ctx["gift_service"].regenerate_gift_code(
                user["telegram_id"], voucher_id, lang=user["lang"]
            )
        except GiftError as e:
            raise HTTPException(status_code=400, detail=e.message) from e
        return {
            "ok": True,
            "code": v.code,
            "expires_iso": v.code_expires_at.isoformat() if v.code_expires_at else None,
        }

    @app.get("/api/apps")
    async def api_apps(user: AuthUser):
        lang = user["lang"]
        async with ctx["db_manager"].session() as session:
            apps = await ClientAppRepository(session).list_all(active_only=True)
            tuts = await TutorialRepository(session).list_all(active_only=True)
        tut_list = []
        for it in tuts:
            title, body = await ctx["apps_service"].get_tutorial_localized(it, lang=lang)
            video_url = (
                f"/media/tutorials/{Path(it.local_media_path).name}"
                if (it.local_media_path and Path(it.local_media_path).exists())
                else None
            )
            tut_list.append(
                {
                    "id": it.id,
                    "slug": it.slug,
                    "platform": it.platform,
                    "title": title,
                    "body": body,
                    "video_url": video_url,
                }
            )
        return {
            "apps": [
                {
                    "id": a.id,
                    "slug": a.slug,
                    "name": a.name,
                    "platform": a.platform,
                    "download_url": a.download_url,
                    "latest_version": a.latest_version or "",
                    "has_deep_link": bool(a.deep_link_template),
                }
                for a in apps
            ],
            "tutorials": tut_list,
        }

    @app.get("/api/tickets")
    async def api_list_tickets(user: AuthUser):
        async with ctx["db_manager"].session() as session:
            tickets = await SupportTicketRepository(session).list_for_customer(user["telegram_id"])
        return {
            "tickets": [
                {
                    "id": t.id,
                    "status": t.status,
                    "subject": t.subject or "",
                    "created_iso": t.created_at.isoformat(),
                    "messages": [
                        {
                            "role": m.sender_role,
                            "text": m.content_text or f"[{m.media_type or 'media'}]",
                            "created_iso": m.created_at.isoformat(),
                        }
                        for m in t.messages[-15:]
                    ],
                }
                for t in tickets
            ]
        }

    @app.post("/api/tickets")
    async def api_create_ticket(req: TicketCreateReq, user: AuthUser):
        if not req.text.strip():
            raise HTTPException(status_code=400, detail="empty_message")
        t = await ctx["support_crm_service"].submit_customer_ticket_message(
            customer_tg_id=user["telegram_id"],
            text=req.text.strip(),
            ticket_id=req.ticket_id,
        )
        return {"ok": True, "ticket_id": t.id}

    @app.get("/api/admin/overview")
    async def api_admin_overview(admin: AdminUser):
        db_manager = ctx["db_manager"]
        now = utc_now()
        week_ago = now - timedelta(days=7)
        async with db_manager.session() as session:
            total_cust = (
                await session.execute(select(func.count(Customer.telegram_id)))
            ).scalar_one()
            active_subs = (
                await session.execute(
                    select(func.count(BotUser.id)).where(BotUser.status == UserStatus.ACTIVE.value)
                )
            ).scalar_one()
            pending_rcpts = (
                await session.execute(
                    select(func.count(PaymentReceipt.id)).where(
                        PaymentReceipt.status == ReceiptStatus.PENDING.value
                    )
                )
            ).scalar_one()
            txs = list(
                (
                    await session.execute(
                        select(WalletTransaction).where(
                            WalletTransaction.created_at >= week_ago,
                            WalletTransaction.tx_type.in_(
                                [WalletTxType.PURCHASE.value, WalletTxType.RENEWAL.value]
                            ),
                        )
                    )
                )
                .scalars()
                .all()
            )
            panels = await PanelServerRepository(session).list_all(active_only=True)

        daily_sales: dict[str, int] = {}
        for i in range(6, -1, -1):
            d_key = (now - timedelta(days=i)).strftime("%m-%d")
            daily_sales[d_key] = 0
        for t in txs:
            dk = t.created_at.strftime("%m-%d")
            if dk in daily_sales:
                daily_sales[dk] += abs(int(t.amount_toman))

        vm = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        return {
            "customers_count": int(total_cust),
            "active_services_count": int(active_subs),
            "pending_receipts_count": int(pending_rcpts),
            "daily_sales": [{"day": k, "amount": v} for k, v in daily_sales.items()],
            "host": {
                "cpu_percent": psutil.cpu_percent(interval=None),
                "ram_percent": vm.percent,
                "disk_percent": disk.percent,
            },
            "panels": [
                {
                    "id": p.id,
                    "name": p.name,
                    "region": format_region_label(p.region_code, p.region_flag, p.region_name),
                    "is_active": p.is_active,
                }
                for p in panels
            ],
        }

    @app.get("/api/admin/receipts")
    async def api_admin_receipts(admin: AdminUser):
        async with ctx["db_manager"].session() as session:
            res = await session.execute(
                select(PaymentReceipt)
                .where(PaymentReceipt.status == ReceiptStatus.PENDING.value)
                .order_by(PaymentReceipt.created_at.desc())
                .limit(30)
            )
            rows = list(res.scalars().all())
            cust_repo = CustomerRepository(session)
            items = []
            for r in rows:
                c = await cust_repo.get_by_id(r.customer_tg_id)
                items.append(
                    {
                        "id": r.id,
                        "customer_tg_id": r.customer_tg_id,
                        "customer_name": c.full_name if c else str(r.customer_tg_id),
                        "username": c.username if c else None,
                        "amount_toman": r.amount_toman,
                        "order_label": r.order_label or "",
                        "receipt_text": r.receipt_text or "",
                        "created_iso": r.created_at.isoformat(),
                    }
                )
        return {"receipts": items}

    @app.post("/api/admin/receipts/{receipt_id}/action")
    async def api_admin_receipt_action(receipt_id: int, req: ReceiptActionReq, admin: AdminUser):
        ws = ctx["wallet_service"]
        adm_id = admin["telegram_id"]
        if req.action == "accept":
            ok, new_bal, _ = await ws.approve_receipt(
                receipt_id, adm_id, override_amount_toman=req.new_amount_toman
            )
            return {"ok": ok, "new_balance": new_bal}
        if req.action == "reject":
            ok, _ = await ws.reject_receipt(
                receipt_id, adm_id, reason=req.reason or "رد شده از وب‌اپ ادمین"
            )
            return {"ok": ok}
        raise HTTPException(status_code=400, detail="invalid_action")

    @app.get("/api/admin/users")
    async def api_admin_search_users(admin: AdminUser, q: Annotated[str, Query()] = ""):
        ql = q.strip().lower()
        async with ctx["db_manager"].session() as session:
            stmt = select(Customer).order_by(Customer.joined_at.desc()).limit(60)
            customers = list((await session.execute(stmt)).scalars().all())
        out = []
        for c in customers:
            hay = f"{c.telegram_id} {c.full_name} {c.username or ''}".lower()
            if ql and ql not in hay:
                continue
            out.append(
                {
                    "telegram_id": c.telegram_id,
                    "full_name": c.full_name,
                    "username": c.username,
                    "wallet_balance": c.wallet_balance,
                    "is_blocked": c.is_blocked,
                    "services_count": len(
                        [s for s in c.subscriptions if s.status == UserStatus.ACTIVE.value]
                    ),
                }
            )
        return {"users": out[:30]}

    @app.post("/api/admin/backup-now")
    async def api_admin_backup_now(admin: AdminUser):
        try:
            res = await ctx["backup_service"].run_backup(
                target_chat_id=admin["telegram_id"],
                record_for_retention=False,
                update_last_run=False,
            )
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        return {"ok": True, "result": res}

    @app.get("/api/admin/toggles")
    async def api_admin_get_toggles(admin: AdminUser):
        async with ctx["db_manager"].session() as session:
            s = await BotSettingsRepository(session).get()
        keys = [
            "show_region_enabled",
            "extra_traffic_enabled",
            "auto_renew_enabled",
            "fair_use_auto_reset_enabled",
            "expiry_reminders_enabled",
            "traffic_alerts_enabled",
            "link_reset_enabled",
            "gifts_enabled",
            "force_join_enabled",
            "backup_enabled",
            "apps_auto_update_enabled",
        ]
        return {"toggles": {k: bool(getattr(s, k, False)) for k in keys}}

    @app.post("/api/admin/toggles")
    async def api_admin_set_toggle(req: ToggleUpdateReq, admin: AdminUser):
        allowed = {
            "show_region_enabled",
            "extra_traffic_enabled",
            "auto_renew_enabled",
            "fair_use_auto_reset_enabled",
            "expiry_reminders_enabled",
            "traffic_alerts_enabled",
            "link_reset_enabled",
            "gifts_enabled",
            "force_join_enabled",
            "backup_enabled",
            "apps_auto_update_enabled",
        }
        if req.field not in allowed:
            raise HTTPException(status_code=400, detail="invalid_field")
        async with ctx["db_manager"].session() as session:
            await BotSettingsRepository(session).update(**{req.field: bool(req.value)})
        return {"ok": True}

    return app
