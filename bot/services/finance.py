import logging
from datetime import datetime, timedelta, timezone
from io import BytesIO
from typing import TYPE_CHECKING

import jdatetime
from aiogram.types import BufferedInputFile
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from bot.db.models import UserStatus, WalletTxType, utc_now
from bot.db.repository import UserRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import (
    ConfigTypeRepository,
    IranServerRepository,
    WalletRepository,
)
from bot.panel.client import PanelClient
from bot.ui.formatters import BYTES_PER_GB

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


def _to_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _fmt_jalali(dt: datetime | None) -> str:
    if not dt:
        return "—"
    j = jdatetime.datetime.fromgregorian(datetime=_to_utc(dt))
    return j.strftime("%Y/%m/%d %H:%M")


def build_monthly_financial_excel(summary: dict) -> tuple[bytes, str]:

    wb = Workbook()

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(name="Tahoma", size=11, bold=True, color="FFFFFF")
    summary_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    profit_fill = PatternFill(
        start_color="DCFCE7" if summary["net_profit_toman"] >= 0 else "FEE2E2",
        end_color="DCFCE7" if summary["net_profit_toman"] >= 0 else "FEE2E2",
        fill_type="solid",
    )
    bold_font = Font(name="Tahoma", size=11, bold=True, color="0F172A")
    body_font = Font(name="Tahoma", size=10, color="000000")
    thin = Side(style="thin", color="CBD5E1")
    border_thin = Border(left=thin, right=thin, top=thin, bottom=thin)
    align_center = Alignment(horizontal="center", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    ws1 = wb.active
    ws1.title = "تراکنش‌ها و سود ماهانه"
    ws1.views.sheetView[0].rightToLeft = True
    ws1.freeze_panes = "A2"

    headers1 = [
        "ردیف",
        "تاریخ (شمسی)",
        "آیدی کاربر",
        "نوع تراکنش",
        "شرح",
        "مبلغ کل (تومان)",
        "تخفیف (تومان)",
        "مبلغ نهایی (تومان)",
    ]
    ws1.append(headers1)
    ws1.row_dimensions[1].height = 28
    for c in range(1, len(headers1) + 1):
        cell = ws1.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = align_center
        cell.border = border_thin

    tx_labels = {
        WalletTxType.TOPUP.value: "شارژ کارت‌به‌کارت",
        WalletTxType.PURCHASE.value: "خرید سرویس",
        WalletTxType.RENEWAL.value: "تمدید سرویس",
        WalletTxType.REFUND.value: "بازگشت وجه",
        WalletTxType.ADMIN_ADJUST.value: "تنظیم دستی",
    }

    row_idx = 2
    for idx, tx in enumerate(summary["transactions"], start=1):
        net_val = abs(tx.amount_toman)
        gross_val = tx.gross_amount_toman or net_val
        ws1.append(
            [
                idx,
                _fmt_jalali(tx.created_at),
                tx.customer_tg_id,
                tx_labels.get(tx.tx_type, tx.tx_type),
                tx.description or "—",
                gross_val,
                tx.discount_toman,
                net_val,
            ]
        )
        ws1.row_dimensions[row_idx].height = 22
        for c in range(1, len(headers1) + 1):
            cell = ws1.cell(row=row_idx, column=c)
            cell.font = body_font
            cell.border = border_thin
            cell.alignment = align_right if c == 5 else align_center
            if c in (6, 7, 8):
                cell.number_format = "#,##0"
        row_idx += 1

    row_idx += 1

    summary_rows = [
        ("مجموع شارژهای موفق کارت‌به‌کارت (تومان)", summary["total_topups_toman"], summary_fill),
        ("مجموع درآمد فروش اشتراک‌ها (تومان)", summary["total_revenue_toman"], summary_fill),
        (
            "هزینه ثابت ماهانه سرورهای ایران (تومان)",
            summary["fixed_server_cost_toman"],
            summary_fill,
        ),
        ("هزینه دینامیک مصرفی تانل/باند (تومان)", summary["dynamic_gb_cost_toman"], summary_fill),
        ("جمع کل هزینه‌ها (تومان)", summary["total_cost_toman"], summary_fill),
        ("سود خالص باقیمانده (تومان)", summary["net_profit_toman"], profit_fill),
    ]
    for label, val, fill in summary_rows:
        ws1.cell(row=row_idx, column=1, value=label)
        ws1.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=5)
        ws1.cell(row=row_idx, column=6, value=val)
        ws1.merge_cells(start_row=row_idx, start_column=6, end_row=row_idx, end_column=8)
        ws1.row_dimensions[row_idx].height = 24
        for c in range(1, 9):
            cell = ws1.cell(row=row_idx, column=c)
            cell.fill = fill
            cell.font = bold_font
            cell.border = border_thin
            cell.alignment = align_center if c >= 6 else align_right
            if c == 6:
                cell.number_format = "#,##0"
        row_idx += 1

    for i, w in enumerate([8, 20, 16, 20, 36, 18, 16, 20], start=1):
        ws1.column_dimensions[get_column_letter(i)].width = w

    ws2 = wb.create_sheet("مصرف و هزینه دینامیک")
    ws2.views.sheetView[0].rightToLeft = True
    ws2.freeze_panes = "A2"

    headers2 = [
        "نام اشتراک",
        "نوع کانفیگ",
        "وضعیت",
        "مصرف واقعی (GB)",
        "تعرفه گیگ دیتاسنتر (تومان)",
        "هزینه محاسبه‌شده (تومان)",
    ]
    ws2.append(headers2)
    ws2.row_dimensions[1].height = 28
    for c in range(1, len(headers2) + 1):
        cell = ws2.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = align_center
        cell.border = border_thin

    r2 = 2
    for item in summary["usage_costs"]:
        ws2.append(
            [
                item["user_name"],
                item["config_type_name"],
                item["status"],
                round(item["used_gb"], 2),
                item["cost_per_gb"],
                item["cost_toman"],
            ]
        )
        for c in range(1, len(headers2) + 1):
            cell = ws2.cell(row=r2, column=c)
            cell.font = body_font
            cell.border = border_thin
            cell.alignment = align_center
            if c in (5, 6):
                cell.number_format = "#,##0"
        r2 += 1

    for i, w in enumerate([22, 20, 14, 18, 24, 24], start=1):
        ws2.column_dimensions[get_column_letter(i)].width = w

    ws3 = wb.create_sheet("سرورهای ثابت")
    ws3.views.sheetView[0].rightToLeft = True
    ws3.freeze_panes = "A2"
    headers3 = ["نام سرور", "هزینه ماهانه (تومان)", "تاریخ خرید", "سررسید تمدید بعدی"]
    ws3.append(headers3)
    ws3.row_dimensions[1].height = 28
    for c in range(1, len(headers3) + 1):
        cell = ws3.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = align_center
        cell.border = border_thin

    r3 = 2
    for srv in summary["servers"]:
        ws3.append(
            [
                srv.name,
                srv.monthly_price_toman,
                _fmt_jalali(srv.purchase_date),
                _fmt_jalali(srv.next_renewal_date),
            ]
        )
        for c in range(1, len(headers3) + 1):
            cell = ws3.cell(row=r3, column=c)
            cell.font = body_font
            cell.border = border_thin
            cell.alignment = align_center
            if c == 2:
                cell.number_format = "#,##0"
        r3 += 1

    for i, w in enumerate([24, 22, 22, 22], start=1):
        ws3.column_dimensions[get_column_letter(i)].width = w

    date_tag = jdatetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
    filename = f"financial_report_{date_tag}.xlsx"

    buf = BytesIO()
    wb.save(buf)
    data = buf.getvalue()
    buf.close()
    return data, filename


class FinanceService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        panel_client: PanelClient,
        super_admin_id: int,
        bot: "Bot | None" = None,
    ):
        self.db_manager = db_manager
        self.panel_client = panel_client
        self.super_admin_id = super_admin_id
        self.bot = bot

    async def compute_monthly_financials(
        self,
        start_dt: datetime | None = None,
        end_dt: datetime | None = None,
    ) -> dict:

        now = utc_now()
        end_dt = _to_utc(end_dt) if end_dt else now
        start_dt = _to_utc(start_dt) if start_dt else (end_dt - timedelta(days=30))

        traffic_map: dict[str, int] = {}
        try:
            adapter = await self.panel_client.get_adapter()
            for ib in await adapter.list_inbounds():
                for cs in ib.client_stats:
                    traffic_map[cs.email] = cs.up + cs.down
        except Exception as e:
            logger.warning("FinanceService could not fetch live traffic from panel: %s", e)

        async with self.db_manager.session() as session:
            wal_repo = WalletRepository(session)
            srv_repo = IranServerRepository(session)
            ct_repo = ConfigTypeRepository(session)
            user_repo = UserRepository(session)

            txs = await wal_repo.list_transactions(start_dt=start_dt, end_dt=end_dt)
            servers = await srv_repo.list_active()
            config_types = {ct.id: ct for ct in await ct_repo.list_all()}
            all_users = await user_repo.list_by_config_type_non_deleted()

        successful_txs = [
            t
            for t in txs
            if t.tx_type
            in (
                WalletTxType.TOPUP.value,
                WalletTxType.PURCHASE.value,
                WalletTxType.RENEWAL.value,
            )
        ]
        total_topups = sum(t.amount_toman for t in txs if t.tx_type == WalletTxType.TOPUP.value)
        total_revenue = sum(
            abs(t.amount_toman)
            for t in txs
            if t.tx_type in (WalletTxType.PURCHASE.value, WalletTxType.RENEWAL.value)
        )

        fixed_server_cost = sum(s.monthly_price_toman for s in servers)

        dynamic_gb_cost = 0
        usage_costs: list[dict] = []

        for u in all_users:
            created = _to_utc(u.created_at)
            if created < start_dt or created > end_dt:
                continue

            ct = config_types.get(u.config_type_id) if u.config_type_id else None
            cost_per_gb = ct.cost_per_gb if ct else 0
            ct_name = ct.name if ct else u.section

            if u.status == UserStatus.DELETED.value:
                used_bytes = max(u.final_used_bytes, u.last_known_used_bytes)
            else:
                live_sum = sum(
                    traffic_map.get(em, 0) for em in dict.fromkeys(c.email for c in u.clients)
                )
                used_bytes = max(live_sum, u.last_known_used_bytes)

            used_gb = used_bytes / BYTES_PER_GB
            item_cost = int(round(used_gb * cost_per_gb)) if cost_per_gb > 0 else 0
            dynamic_gb_cost += item_cost

            usage_costs.append(
                {
                    "user_name": u.name,
                    "config_type_name": ct_name,
                    "status": u.status,
                    "used_gb": used_gb,
                    "cost_per_gb": cost_per_gb,
                    "cost_toman": item_cost,
                }
            )

        total_cost = fixed_server_cost + dynamic_gb_cost
        net_profit = total_revenue - total_cost

        return {
            "start_dt": start_dt,
            "end_dt": end_dt,
            "transactions": successful_txs,
            "servers": servers,
            "usage_costs": usage_costs,
            "total_topups_toman": total_topups,
            "total_revenue_toman": total_revenue,
            "fixed_server_cost_toman": fixed_server_cost,
            "dynamic_gb_cost_toman": dynamic_gb_cost,
            "total_cost_toman": total_cost,
            "net_profit_toman": net_profit,
        }

    async def generate_monthly_financial_excel(
        self,
        start_dt: datetime | None = None,
        end_dt: datetime | None = None,
    ) -> tuple[dict, bytes, str]:

        summary = await self.compute_monthly_financials(start_dt=start_dt, end_dt=end_dt)
        excel_bytes, filename = build_monthly_financial_excel(summary)
        return summary, excel_bytes, filename

    async def check_server_renewals(self) -> int:

        now = utc_now()
        reminded_count = 0

        async with self.db_manager.session() as session:
            srv_repo = IranServerRepository(session)
            servers = await srv_repo.list_active()

        for srv in servers:
            renew_dt = _to_utc(srv.next_renewal_date)
            rem_dt = _to_utc(srv.last_reminded_for_date) if srv.last_reminded_for_date else None

            if now >= (renew_dt - timedelta(days=2)) and (rem_dt is None or rem_dt < renew_dt):
                period_start = renew_dt - timedelta(days=30)
                summary, excel_bytes, filename = await self.generate_monthly_financial_excel(
                    start_dt=period_start, end_dt=now
                )

                if self.bot:
                    caption = (
                        f"🔔 <b>یادآوری سررسید سرور ایران (۲ روز مانده تا تمدید)!</b>\n\n"
                        f"🖥 سرور: <b>{srv.name}</b>\n"
                        f"💵 مبلغ این سرور: <b>{srv.monthly_price_toman:,} تومان</b>\n"
                        f"📅 تاریخ سررسید: <b>{_fmt_jalali(renew_dt)}</b>\n\n"
                        "📊 <b>خلاصه گزارش مالی دورهٔ ماهانه:</b>\n"
                        f"💰 درآمد فروش: <b>{summary['total_revenue_toman']:,} تومان</b>\n"
                        f"🖥 جمع هزینه ثابت سرورها: <b>{summary['fixed_server_cost_toman']:,} تومان</b>\n"
                        f"📈 هزینه دینامیک تانل/ترافیک: <b>{summary['dynamic_gb_cost_toman']:,} تومان</b>\n"
                        f"✅ <b>سود خالص باقیمانده: {summary['net_profit_toman']:,} تومان</b>"
                    )
                    try:
                        await self.bot.send_document(
                            chat_id=self.super_admin_id,
                            document=BufferedInputFile(excel_bytes, filename=filename),
                            caption=caption,
                            parse_mode="HTML",
                        )
                    except Exception as e:
                        logger.warning("Failed sending server renewal report to admin: %s", e)

                async with self.db_manager.session() as session:
                    await IranServerRepository(session).mark_reminded_and_advance(srv.id)
                reminded_count += 1

        return reminded_count
