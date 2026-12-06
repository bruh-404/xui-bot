import asyncio
import logging
import re
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo

from bot.config import Settings, get_settings
from bot.db.session import DatabaseManager
from bot.handlers import (
    admin,
    admin_backup,
    admin_discounts,
    admin_panels,
    admin_store,
    apps_tutorials,
    billing,
    create_user,
    gateways,
    gifts,
    start,
    store,
    support,
    users,
    wallet,
)
from bot.handlers.middlewares import AuthMiddleware
from bot.panel.client import PanelClient
from bot.panel.manager import PanelManager
from bot.services.apps_tutorials import AppsTutorialsService
from bot.services.backup import BackupService
from bot.services.billing import BillingService
from bot.services.campaigns import CampaignService
from bot.services.discounts import DiscountService
from bot.services.enforcer import EnforcerService
from bot.services.finance import FinanceService
from bot.services.gateways import PaymentGatewayService
from bot.services.gifts import GiftService
from bot.services.store import StoreService
from bot.services.support_crm import SupportCRMService
from bot.services.users import UserService
from bot.services.wallet import WalletService

logger = logging.getLogger(__name__)


class SensitiveDataFilter(logging.Filter):
    def __init__(self, secrets: list[str]):
        super().__init__()
        self.secrets = [s for s in secrets if s and len(s) >= 4]

    def _mask(self, val: str) -> str:
        for secret in self.secrets:
            val = val.replace(secret, "[REDACTED]")
        return re.sub(r"\d{8,10}:[a-zA-Z0-9_-]{35}", "[REDACTED_BOT_TOKEN]", val)

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._mask(record.msg)
        if record.args:
            masked_args = (
                tuple(self._mask(a) if isinstance(a, str) else a for a in record.args)
                if isinstance(record.args, tuple)
                else record.args
            )
            record.args = masked_args
        return True


def setup_logging(settings: Settings) -> None:

    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    secrets_to_redact = [
        settings.bot_token,
        settings.panel_password,
        settings.panel_login_secret,
        settings.panel_api_token,
    ]
    redactor = SensitiveDataFilter(secrets_to_redact)
    for handler in logging.root.handlers:
        handler.addFilter(redactor)


async def main() -> None:

    settings = get_settings()
    setup_logging(settings)
    logger.info("Starting 3x-ui VPN Store & Management Bot...")

    db_manager = DatabaseManager(settings.database_url)
    await db_manager.init_db(super_admin_id=settings.super_admin_id)
    logger.info("Database initialized successfully.")

    panel_client = PanelClient(
        base_url=settings.panel_url,
        username=settings.panel_username,
        password=settings.panel_password,
        two_factor_code=settings.panel_login_secret,
        api_token=settings.panel_api_token,
        verify_ssl=settings.panel_verify_ssl,
        timeout=settings.panel_timeout,
    )

    try:
        adapter = await panel_client.get_adapter()
        logger.info(
            "Connected to 3x-ui panel (adapter: %s, detected version: %s)",
            adapter.version_name,
            panel_client.detected_version,
        )
    except Exception as e:
        logger.warning(
            "Initial panel connection failed: %s. Bot will start and retry automatically.", e
        )

    panel_manager = PanelManager(
        db_manager=db_manager,
        default_client=panel_client,
        default_custom_sub_url=settings.custom_sub_url,
    )
    await panel_manager.ensure_default_panel(settings)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    user_service = UserService(
        db_manager=db_manager,
        panel_client=panel_client,
        custom_sub_url=settings.custom_sub_url,
        panel_manager=panel_manager,
    )
    billing_service = BillingService(
        db_manager=db_manager,
        panel_client=panel_client,
        excel_output_dir=settings.excel_output_dir,
        archive_dir=settings.archive_dir,
    )
    discount_service = DiscountService(db_manager=db_manager, bot=bot)
    campaign_service = CampaignService(
        db_manager=db_manager, discount_service=discount_service, bot=bot
    )
    support_crm_service = SupportCRMService(db_manager=db_manager, bot=bot)
    wallet_service = WalletService(
        db_manager=db_manager,
        bot=bot,
        campaign_service=campaign_service,
        support_crm_service=support_crm_service,
    )
    store_service = StoreService(
        db_manager=db_manager,
        user_service=user_service,
        discount_service=discount_service,
        super_admin_id=settings.super_admin_id,
        campaign_service=campaign_service,
        bot=bot,
    )
    gift_service = GiftService(db_manager=db_manager, store_service=store_service, bot=bot)
    apps_service = AppsTutorialsService(
        db_manager=db_manager, default_webapp_url=settings.webapp_url
    )
    await apps_service.ensure_defaults()
    gateway_service = PaymentGatewayService(
        db_manager=db_manager,
        bot=bot,
        campaign_service=campaign_service,
        support_crm_service=support_crm_service,
        default_webapp_url=settings.webapp_url,
    )
    backup_service = BackupService(
        db_manager=db_manager,
        panel_client=panel_client,
        panel_manager=panel_manager,
        bot=bot,
    )
    finance_service = FinanceService(
        db_manager=db_manager,
        panel_client=panel_client,
        super_admin_id=settings.super_admin_id,
        bot=bot,
    )

    enforcer = EnforcerService(
        db_manager=db_manager,
        panel_client=panel_client,
        super_admin_id=settings.super_admin_id,
        interval_seconds=settings.enforcer_interval_seconds,
        cleanup_interval_minutes=settings.cleanup_interval_minutes,
        bot=bot,
        panel_manager=panel_manager,
        store_service=store_service,
    )
    enforcer.scheduler.add_job(
        finance_service.check_server_renewals,
        "interval",
        minutes=max(15, settings.notify_interval_minutes),
        id="finance_server_renewals",
        replace_existing=True,
    )
    enforcer.scheduler.add_job(
        backup_service.run_scheduled_if_due,
        "interval",
        minutes=15,
        id="scheduled_backups_check",
        replace_existing=True,
    )
    enforcer.scheduler.add_job(
        apps_service.refresh_links,
        "interval",
        hours=1,
        id="apps_links_auto_check",
        replace_existing=True,
    )
    enforcer.start()

    dp["settings"] = settings
    dp["db_manager"] = db_manager
    dp["panel_client"] = panel_client
    dp["panel_manager"] = panel_manager
    dp["user_service"] = user_service
    dp["billing_service"] = billing_service
    dp["discount_service"] = discount_service
    dp["campaign_service"] = campaign_service
    dp["wallet_service"] = wallet_service
    dp["store_service"] = store_service
    dp["gift_service"] = gift_service
    dp["apps_service"] = apps_service
    dp["gateway_service"] = gateway_service
    dp["backup_service"] = backup_service
    dp["support_crm_service"] = support_crm_service
    dp["finance_service"] = finance_service
    dp["super_admin_id"] = settings.super_admin_id

    auth_middleware = AuthMiddleware(db_manager, super_admin_id=settings.super_admin_id)
    dp.message.middleware(auth_middleware)
    dp.callback_query.middleware(auth_middleware)

    dp.include_router(start.router)
    dp.include_router(gifts.router)
    dp.include_router(gateways.router)
    dp.include_router(apps_tutorials.router)
    dp.include_router(wallet.router)
    dp.include_router(store.router)
    dp.include_router(admin_backup.router)
    dp.include_router(admin_panels.router)
    dp.include_router(admin_discounts.router)
    dp.include_router(admin_store.router)
    dp.include_router(create_user.router)
    dp.include_router(users.router)
    dp.include_router(billing.router)
    dp.include_router(admin.router)
    dp.include_router(support.router)

    web_server = None
    web_task = None
    if settings.webapp_enabled:
        import uvicorn

        from bot.webapp.server import create_webapp

        web_ctx = {
            "settings": settings,
            "bot": bot,
            "db_manager": db_manager,
            "panel_client": panel_client,
            "panel_manager": panel_manager,
            "user_service": user_service,
            "discount_service": discount_service,
            "wallet_service": wallet_service,
            "store_service": store_service,
            "gift_service": gift_service,
            "apps_service": apps_service,
            "gateway_service": gateway_service,
            "backup_service": backup_service,
            "support_crm_service": support_crm_service,
        }
        web_app = create_webapp(web_ctx)
        uv_cfg = uvicorn.Config(
            web_app,
            host=settings.webapp_host,
            port=settings.webapp_port,
            log_level="warning",
            access_log=False,
        )
        web_server = uvicorn.Server(uv_cfg)
        web_task = asyncio.create_task(web_server.serve())
        logger.info("Mini App API listening on %s:%s", settings.webapp_host, settings.webapp_port)

    try:
        await bot.set_my_commands(
            [
                BotCommand(command="start", description="شروع و منوی فروشگاه | Start"),
                BotCommand(command="menu", description="منوی اصلی | Main menu"),
                BotCommand(command="lang", description="تغییر زبان | Language | Sprache"),
                BotCommand(command="admin", description="پنل مدیریت | Admin Panel"),
            ]
        )
        eff_url = await apps_service.get_effective_webapp_url()
        if eff_url and eff_url.startswith("https://"):
            try:
                await bot.set_chat_menu_button(
                    menu_button=MenuButtonWebApp(text="🚀 Web App", web_app=WebAppInfo(url=eff_url))
                )
            except Exception as mb_err:
                logger.warning("Could not set Web App menu button: %s", mb_err)
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("Bot is ready. Starting long polling...")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        logger.info("Shutting down bot subsystems...")
        if web_server is not None:
            web_server.should_exit = True
        if web_task is not None:
            try:
                await asyncio.wait_for(web_task, timeout=5)
            except Exception:
                web_task.cancel()
        enforcer.stop()
        await panel_manager.close_all()
        await db_manager.close()
        await bot.session.close()
        logger.info("All subsystems shut down gracefully.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped by user.")
