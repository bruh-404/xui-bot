import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from bot.db.models import BillingEventType, SectionType, UserStatus
from bot.db.repository import AuditLogRepository, BillingRepository, UserRepository
from bot.db.session import DatabaseManager
from bot.panel.client import PanelClient
from bot.services.excel import build_billing_excel, save_billing_excel
from bot.ui.formatters import format_remaining_time

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class BillingService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        panel_client: PanelClient,
        excel_output_dir: str = "data/billing",
        archive_dir: str = "data/archive",
    ):
        self.db_manager = db_manager
        self.panel_client = panel_client
        self.excel_output_dir = excel_output_dir
        self.archive_dir = archive_dir

    async def get_active_billing_summary(
        self,
        section: str,
        admin_id: int,
        is_super_admin: bool,
    ) -> dict:

        adapter = await self.panel_client.get_adapter()

        client_traffic_map: dict[str, int] = {}
        try:
            inbounds = await adapter.list_inbounds()
            for ib in inbounds:
                for cs in ib.client_stats:
                    client_traffic_map[cs.email] = cs.up + cs.down
        except Exception as e:
            logger.warning("Failed to fetch inbounds traffic for billing: %s", e)

        async with self.db_manager.session() as session:
            billing_repo = BillingRepository(session)
            user_repo = UserRepository(session)

            period = await billing_repo.get_active_period(section)
            events = await billing_repo.get_period_events(period.id)

            events_by_user: dict[int | str, list] = defaultdict(list)
            for ev in events:
                key = ev.bot_user_id if ev.bot_user_id is not None else ev.user_name
                events_by_user[key].append(ev)

            rows: list[dict] = []

            for key, user_events in events_by_user.items():
                has_billable = any(ev.billable_bytes > 0 for ev in user_events)
                if not has_billable:
                    continue

                user = None
                if isinstance(key, int):
                    user = await user_repo.get_by_id(key, include_clients=True)
                else:
                    user = await user_repo.get_by_name(key)

                if not is_super_admin:
                    if user and user.owner_admin_id != admin_id:
                        continue
                    if not user:
                        if not any(ev.admin_id == admin_id for ev in user_events):
                            continue

                allocated_bytes = sum(ev.billable_bytes for ev in user_events)

                is_deleted = (user and user.status == UserStatus.DELETED.value) or any(
                    ev.type == BillingEventType.DELETE.value for ev in user_events
                )

                if is_deleted:
                    used_bytes = user.final_used_bytes if user else 0
                    remaining_time_str = "حذف شد"
                else:
                    if user and user.clients:
                        used_bytes = sum(client_traffic_map.get(c.email, 0) for c in user.clients)
                    else:
                        used_bytes = 0

                    if user:
                        remaining_time_str = format_remaining_time(user.expiry_at)
                    else:
                        remaining_time_str = "—"

                duration_days = user.duration_days if user else 0
                user_name = user.name if user else user_events[0].user_name

                reset_count = sum(
                    1 for ev in user_events if ev.type == BillingEventType.VOLUME_RESET.value
                )

                notes = [ev.note for ev in user_events if ev.note]
                notes_str = " | ".join(notes) if notes else "—"

                rows.append(
                    {
                        "user_id": user.id if user else None,
                        "user_name": user_name,
                        "allocated_bytes": allocated_bytes,
                        "used_bytes": used_bytes,
                        "duration_days": duration_days,
                        "remaining_time_str": remaining_time_str,
                        "reset_count": reset_count,
                        "notes": notes_str,
                    }
                )

            rows.sort(key=lambda r: r["user_name"].lower())

            total_allocated_bytes = sum(r["allocated_bytes"] for r in rows)
            total_used_bytes = sum(r["used_bytes"] for r in rows)

            return {
                "period": period,
                "users_count": len(rows),
                "total_allocated_bytes": total_allocated_bytes,
                "total_used_bytes": total_used_bytes,
                "started_at": period.started_at,
                "rows": rows,
            }

    async def generate_active_billing_excel(
        self,
        section: str,
        admin_id: int,
        is_super_admin: bool,
    ) -> tuple[bytes, str]:

        summary = await self.get_active_billing_summary(section, admin_id, is_super_admin)
        excel_bytes, filename = build_billing_excel(
            section=section,
            period_start=summary["started_at"],
            rows=summary["rows"],
            is_closed=False,
        )
        return excel_bytes, filename

    async def close_and_archive_period(
        self,
        section: str,
        closed_by: int,
    ) -> tuple[dict, bytes, str, str]:

        summary = await self.get_active_billing_summary(
            section=section,
            admin_id=closed_by,
            is_super_admin=True,
        )

        now = datetime.now(timezone.utc)
        excel_bytes, filename = build_billing_excel(
            section=section,
            period_start=summary["started_at"],
            rows=summary["rows"],
            is_closed=True,
            closed_at=now,
        )

        excel_path = save_billing_excel(excel_bytes, filename, self.archive_dir)

        async with self.db_manager.session() as session:
            billing_repo = BillingRepository(session)
            audit_repo = AuditLogRepository(session)

            period = summary["period"]
            await billing_repo.close_period(
                period_id=period.id,
                closed_by=closed_by,
                excel_path=excel_path,
            )

            await audit_repo.log(
                admin_id=closed_by,
                action="CLOSE_BILLING_PERIOD",
                target=section,
                details=(
                    f"Period #{period.id} closed. Users: {summary['users_count']}, "
                    f"Allocated: {summary['total_allocated_bytes']} B, File: {filename}"
                ),
            )

        logger.info(
            "Closed billing period #%d (%s) by %d. Saved archive to %s",
            period.id,
            section,
            closed_by,
            excel_path,
        )
        return summary, excel_bytes, filename, excel_path

    async def get_archived_periods(
        self,
        section: str | None = None,
        limit: int = 12,
    ) -> list:

        async with self.db_manager.session() as session:
            billing_repo = BillingRepository(session)
            if section:
                return await billing_repo.get_closed_periods(section, limit=limit)
            else:
                stmt_t = await billing_repo.get_closed_periods(
                    SectionType.TUNNEL.value, limit=limit
                )
                stmt_n = await billing_repo.get_closed_periods(
                    SectionType.NORMAL.value, limit=limit
                )
                combined = stmt_t + stmt_n
                combined.sort(key=lambda p: p.closed_at, reverse=True)
                return combined[:limit]
