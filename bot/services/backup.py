import asyncio
import logging
import secrets
import shutil
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from aiogram.types import BufferedInputFile
from sqlalchemy.engine.url import make_url

from bot.db.extra_repository import BackupRecordRepository
from bot.db.models import utc_now
from bot.db.repository import AuditLogRepository
from bot.db.session import DatabaseManager
from bot.db.store_repository import BotSettingsRepository, PanelServerRepository
from bot.panel.client import PanelClient
from bot.panel.manager import PanelManager
from bot.panel.regions import format_region_label
from bot.ui.formatters import format_bytes, format_date_localized, format_jalali_date

if TYPE_CHECKING:
    from aiogram import Bot

logger = logging.getLogger(__name__)


def resolve_sqlite_path(db_url: str) -> Path | None:
    try:
        parsed = make_url(db_url)
        if not parsed.drivername.startswith("sqlite"):
            return None
        db_name = parsed.database
        if not db_name or db_name == ":memory:":
            return None
        return Path(db_name)
    except Exception:
        return None


def validate_sqlite_bytes(data: bytes, required_tables: tuple[str, ...] = ()) -> tuple[bool, str]:
    if not data or len(data) < 100 or not data.startswith(b"SQLite format 3\x00"):
        return False, "فایل ارسال‌شده یک دیتابیس معتبر SQLite نیست."
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tf:
        tf.write(data)
        tmp_path = Path(tf.name)
    try:
        conn = sqlite3.connect(str(tmp_path))
        try:
            res = conn.execute("PRAGMA integrity_check").fetchone()
            if not res or str(res[0]).lower() != "ok":
                return False, "ساختار دیتابیس خراب است (integrity_check ناموفق)."
            if required_tables:
                cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                existing = {row[0] for row in cur}
                missing = [t for t in required_tables if t not in existing]
                if missing:
                    return (
                        False,
                        f"جداول ضروری دیتابیس یافت نشدند: {', '.join(missing)}",
                    )
            return True, ""
        finally:
            conn.close()
    except Exception as e:
        return False, f"خطا در بررسی فایل دیتابیس: {e}"
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def compute_backup_interval(unit: str, value: int) -> timedelta:
    v = max(1, int(value or 1))
    u = (unit or "days").lower()
    if u == "hours":
        return timedelta(hours=v)
    if u == "weeks":
        return timedelta(weeks=v)
    if u == "months":
        return timedelta(days=30 * v)
    return timedelta(days=v)


def _snapshot_sqlite_file(src_path: Path) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tf:
        tmp_path = Path(tf.name)
    try:
        src = sqlite3.connect(str(src_path))
        dst = sqlite3.connect(str(tmp_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return tmp_path.read_bytes()
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def _write_sqlite_snapshot(target_path: Path, db_bytes: bytes) -> None:
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tf:
        tf.write(db_bytes)
        tmp_src = Path(tf.name)
    try:
        src = sqlite3.connect(str(tmp_src))
        dst = sqlite3.connect(str(target_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
    finally:
        try:
            tmp_src.unlink(missing_ok=True)
        except Exception:
            pass


class BackupService:
    def __init__(
        self,
        db_manager: DatabaseManager,
        panel_client: PanelClient,
        panel_manager: PanelManager | None = None,
        bot: "Bot | None" = None,
    ):
        self.db_manager = db_manager
        self.panel_client = panel_client
        self.panel_manager = panel_manager
        self.bot = bot
        self._lock = asyncio.Lock()

    async def extract_bot_db_bytes(self) -> bytes:
        path = resolve_sqlite_path(self.db_manager.db_url)
        if not path or not path.exists():
            raise FileNotFoundError("Bot SQLite database file not found")
        return await asyncio.to_thread(_snapshot_sqlite_file, path)

    def _build_caption(
        self,
        title: str,
        size_bytes: int,
        now: datetime,
        period_tag: str = "",
    ) -> str:
        jalali = format_jalali_date(now, include_time=True)
        greg = format_date_localized(now, lang="en", include_time=True)
        size_str = format_bytes(size_bytes, lang="en")
        extra = f"\n🔄 دوره: <code>{period_tag}</code>" if period_tag else ""
        return (
            f"💾 <b>{title}</b>\n\n"
            f"📅 تاریخ شمسی: <code>{jalali}</code>\n"
            f"🗓 تاریخ میلادی: <code>{greg}</code>\n"
            f"📦 حجم فایل: <code>{size_str}</code>"
            f"{extra}"
        )

    async def _send_backup_document(
        self,
        chat_id: int,
        thread_id: int | None,
        filename: str,
        data: bytes,
        caption: str,
    ) -> int:
        if self.bot is None:
            raise RuntimeError("Bot instance not available")
        doc = BufferedInputFile(data, filename=filename)
        kwargs: dict = {
            "chat_id": chat_id,
            "document": doc,
            "caption": caption,
            "parse_mode": "HTML",
        }
        if thread_id is not None:
            kwargs["message_thread_id"] = thread_id
        msg = await self.bot.send_document(**kwargs)
        return int(msg.message_id)

    async def run_backup(
        self,
        *,
        target_chat_id: int | None = None,
        target_thread_id: int | None = None,
        source_override: str | None = None,
        record_for_retention: bool = True,
        update_last_run: bool = False,
    ) -> dict:
        async with self._lock:
            now = utc_now()
            async with self.db_manager.session() as session:
                s = await BotSettingsRepository(session).get()
                chat_id = target_chat_id if target_chat_id is not None else s.backup_chat_id
                thread_id = target_thread_id if target_chat_id is not None else s.backup_thread_id
                source = (source_override or s.backup_source or "both").lower()
                retention = max(1, int(s.backup_retention_periods or 4))
                panels = await PanelServerRepository(session).list_all(active_only=True)

            if not chat_id:
                raise ValueError("backup_chat_not_configured")

            period_key = f"{now.strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"
            date_slug = now.strftime("%Y-%m-%d_%H-%M")
            sent_files = 0
            errors: list[str] = []
            recorded_items: list[dict] = []

            if source in ("bot", "both"):
                try:
                    bot_bytes = await self.extract_bot_db_bytes()
                    fname = f"bot_backup_{date_slug}.db"
                    cap = self._build_caption(
                        "بکاپ دیتابیس ربات (xui-bot)",
                        len(bot_bytes),
                        now,
                        period_tag=period_key if record_for_retention else "لحظه‌ای",
                    )
                    msg_id = await self._send_backup_document(
                        chat_id, thread_id, fname, bot_bytes, cap
                    )
                    sent_files += 1
                    recorded_items.append(
                        {
                            "source_type": "bot",
                            "panel_id": None,
                            "panel_name": "bot",
                            "message_id": msg_id,
                            "size": len(bot_bytes),
                        }
                    )
                except Exception as e:
                    logger.exception("Bot DB backup failed: %s", e)
                    errors.append(f"Bot DB: {e}")

            if source in ("panels", "both"):
                targets: list[tuple[int | None, str, str]] = []
                if panels:
                    for p in panels:
                        reg = format_region_label(p.region_code, p.region_flag, p.region_name)
                        lbl = f"{p.name} ({reg})" if reg else p.name
                        targets.append((p.id, p.name, lbl))
                else:
                    targets.append((None, "default", "پنل پیش‌فرض 3x-ui"))

                for pid, raw_name, disp_lbl in targets:
                    try:
                        adapter = (
                            await self.panel_manager.get_adapter(pid)
                            if self.panel_manager is not None
                            else await self.panel_client.get_adapter()
                        )
                        p_bytes = await adapter.download_db_backup()
                        safe_name = "".join(
                            c if (c.isalnum() or c in "-_") else "_" for c in raw_name
                        )
                        fname = f"panel_{safe_name}_{date_slug}.db"
                        cap = self._build_caption(
                            f"بکاپ پنل سنایی — {disp_lbl}",
                            len(p_bytes),
                            now,
                            period_tag=period_key if record_for_retention else "لحظه‌ای",
                        )
                        msg_id = await self._send_backup_document(
                            chat_id, thread_id, fname, p_bytes, cap
                        )
                        sent_files += 1
                        recorded_items.append(
                            {
                                "source_type": "panel",
                                "panel_id": pid,
                                "panel_name": raw_name,
                                "message_id": msg_id,
                                "size": len(p_bytes),
                            }
                        )
                    except Exception as e:
                        logger.exception("Panel backup failed for %s: %s", disp_lbl, e)
                        errors.append(f"{disp_lbl}: {e}")

            deleted_old = 0
            async with self.db_manager.session() as session:
                if record_for_retention and recorded_items:
                    brepo = BackupRecordRepository(session)
                    for item in recorded_items:
                        await brepo.add(
                            period_key=period_key,
                            source_type=item["source_type"],
                            panel_id=item["panel_id"],
                            panel_name=item["panel_name"],
                            chat_id=chat_id,
                            thread_id=thread_id,
                            message_id=item["message_id"],
                            file_size_bytes=item["size"],
                        )
                    old_recs = await brepo.list_expired_records(chat_id, retention)
                    if old_recs:
                        for r in old_recs:
                            if self.bot is not None:
                                try:
                                    await self.bot.delete_message(r.chat_id, r.message_id)
                                except Exception:
                                    pass
                        await brepo.delete_by_ids([r.id for r in old_recs])
                        deleted_old = len(old_recs)
                if update_last_run and sent_files > 0:
                    await BotSettingsRepository(session).update(backup_last_run_at=now)

            return {
                "period_key": period_key,
                "sent_files": sent_files,
                "deleted_old": deleted_old,
                "errors": errors,
            }

    async def run_scheduled_if_due(self) -> dict | None:
        async with self.db_manager.session() as session:
            s = await BotSettingsRepository(session).get()
            if not s.backup_enabled or not s.backup_chat_id:
                return None
            delta = compute_backup_interval(s.backup_interval_unit, s.backup_interval_value)
            last_run = s.backup_last_run_at
            now = utc_now()
            if last_run is not None:
                lr = last_run.replace(tzinfo=timezone.utc) if last_run.tzinfo is None else last_run
                if (now - lr) < delta:
                    return None
        return await self.run_backup(record_for_retention=True, update_last_run=True)

    async def restore_bot_db(self, db_bytes: bytes, actor_id: int) -> tuple[bool, str]:
        ok, err = validate_sqlite_bytes(db_bytes, required_tables=("bot_settings", "customers"))
        if not ok:
            return False, err

        target_path = resolve_sqlite_path(self.db_manager.db_url)
        if not target_path:
            return False, "مسیر فایل دیتابیس SQLite قابل تشخیص نیست."

        safety_dir = target_path.parent / "pre_restore_backups"
        safety_dir.mkdir(parents=True, exist_ok=True)
        safety_path = safety_dir / f"pre_restore_{utc_now().strftime('%Y%m%d_%H%M%S')}.db"

        async with self._lock:
            if target_path.exists():
                await asyncio.to_thread(shutil.copy2, target_path, safety_path)
            await self.db_manager.engine.dispose()
            await asyncio.to_thread(_write_sqlite_snapshot, target_path, db_bytes)
            async with self.db_manager.session() as session:
                await AuditLogRepository(session).log(
                    admin_id=actor_id,
                    action="RESTORE_BOT_DB",
                    target=str(target_path.name),
                    details=f"Restored {len(db_bytes)} bytes; safety backup at {safety_path.name}",
                )
        return True, (
            "✅ دیتابیس ربات با موفقیت بازیابی شد!\n"
            f"🛡 یک بکاپ ایمنی پیش از بازیابی در <code>{safety_path.name}</code> ذخیره گردید."
        )

    async def restore_panel_db(
        self, panel_id: int | None, db_bytes: bytes, actor_id: int
    ) -> tuple[bool, str]:
        ok, err = validate_sqlite_bytes(db_bytes)
        if not ok:
            return False, err
        try:
            adapter = (
                await self.panel_manager.get_adapter(panel_id)
                if self.panel_manager is not None
                else await self.panel_client.get_adapter()
            )
            imported = await adapter.import_db_backup(db_bytes)
        except Exception as e:
            return False, f"⚠️ خطا در ارسال فایل بکاپ به پنل سنایی: {e}"
        if not imported:
            return False, "⚠️ پنل سنایی فایل بکاپ را نپذیرفت."
        async with self.db_manager.session() as session:
            await AuditLogRepository(session).log(
                admin_id=actor_id,
                action="RESTORE_PANEL_DB",
                target=f"panel:{panel_id or 'default'}",
                details=f"Imported {len(db_bytes)} bytes into 3x-ui panel",
            )
        return True, "✅ فایل بکاپ با موفقیت روی پنل سنایی بازیابی (Import) شد!"
