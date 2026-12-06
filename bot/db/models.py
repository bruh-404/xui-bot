from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class AdminRole(StrEnum):
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"


class SectionType(StrEnum):
    TUNNEL = "tunnel"
    NORMAL = "normal"
    INTERNATIONAL = "international"


class UserStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
    DEPLETED = "depleted"
    EXPIRED = "expired"
    DELETED = "deleted"
    UNHEALTHY = "unhealthy"


class BillingEventType(StrEnum):
    CREATE = "create"
    VOLUME_RESET = "volume_reset"
    VOLUME_CHANGE = "volume_change"
    TIME_RESET = "time_reset"
    TIME_CHANGE = "time_change"
    DELETE = "delete"


class TestScope(StrEnum):
    __test__ = False
    PER_TYPE = "per_type"
    GLOBAL = "global"


class WalletTxType(StrEnum):
    TOPUP = "topup"
    PURCHASE = "purchase"
    RENEWAL = "renewal"
    ADMIN_ADJUST = "admin_adjust"
    REFUND = "refund"
    GIFT_PURCHASE = "gift_purchase"
    GIFT_RECEIVE = "gift_receive"


class GiftType(StrEnum):
    WALLET = "wallet"
    PACKAGE = "package"


class GiftDeliveryMode(StrEnum):
    DIRECT = "direct"
    CODE = "code"


class GiftStatus(StrEnum):
    ACTIVE = "active"
    PENDING_CLAIM = "pending_claim"
    REDEEMED = "redeemed"
    CANCELLED = "cancelled"


class TicketStatus(StrEnum):
    OPEN = "open"
    ANSWERED = "answered"
    CLOSED = "closed"


class ReceiptStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class DiscountType(StrEnum):
    PERCENT = "percent"
    FIXED = "fixed"
    FREE_CONFIG = "free_config"


class ReferralMode(StrEnum):
    SIGNUP = "signup"
    PURCHASE = "purchase"


class CampaignType(StrEnum):
    BOT_REFERRAL = "bot_referral"
    CHANNEL_JOIN = "channel_join"
    CHANNEL_REFERRAL = "channel_referral"
    TIME_EVENT = "time_event"
    REPEAT_PURCHASE = "repeat_purchase"
    REFERRAL_FIRST_TOPUP = "referral_first_topup"


class Admin(Base):
    __tablename__ = "admins"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    role: Mapped[str] = mapped_column(String(32), default=AdminRole.ADMIN.value, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    users: Mapped[list["BotUser"]] = relationship(
        back_populates="owner_admin",
        lazy="selectin",
        passive_deletes="all",
    )


class BotSettings(Base):
    __tablename__ = "bot_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)

    card_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    card_holder_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    receipt_channel_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    support_contacts: Mapped[str] = mapped_column(Text, default="", nullable=False)
    welcome_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    test_scope: Mapped[str] = mapped_column(
        String(32), default=TestScope.PER_TYPE.value, nullable=False
    )

    test_cooldown_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    referral_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    referral_mode: Mapped[str] = mapped_column(
        String(32), default=ReferralMode.SIGNUP.value, nullable=False
    )
    referral_threshold: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    referral_reward_type: Mapped[str] = mapped_column(
        String(16), default=DiscountType.FIXED.value, nullable=False
    )
    referral_reward_value: Mapped[int] = mapped_column(Integer, default=50000, nullable=False)
    referral_lock_until_used: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    first_purchase_discount_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    first_purchase_discount_type: Mapped[str] = mapped_column(
        String(16), default=DiscountType.PERCENT.value, nullable=False
    )
    first_purchase_discount_value: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    anti_spam_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    anti_spam_max_requests: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    anti_spam_window_seconds: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    anti_spam_ban_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    force_join_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    active_currency: Mapped[str] = mapped_column(String(8), default="IRT", nullable=False)
    eur_rate_toman: Mapped[int] = mapped_column(BigInteger, default=70000, nullable=False)
    usd_rate_toman: Mapped[int] = mapped_column(BigInteger, default=65000, nullable=False)

    show_region_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    extra_traffic_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_renew_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fair_use_auto_reset_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    expiry_reminders_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    traffic_alerts_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    force_join_scope: Mapped[str] = mapped_column(String(16), default="all", nullable=False)
    link_reset_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    link_reset_cooldown_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    gifts_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    gift_direct_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    gift_code_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    gift_code_ttl_hours: Mapped[int] = mapped_column(Integer, default=48, nullable=False)

    backup_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    backup_source: Mapped[str] = mapped_column(String(16), default="both", nullable=False)
    backup_interval_unit: Mapped[str] = mapped_column(String(16), default="days", nullable=False)
    backup_interval_value: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    backup_retention_periods: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    backup_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    backup_thread_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    backup_last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    receipt_thread_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tutorials_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    tutorials_thread_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    app_files_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    app_files_thread_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    support_forum_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    support_directory_msg_ids: Mapped[str | None] = mapped_column(Text, nullable=True)

    apps_auto_update_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    apps_auto_update_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    apps_last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    webapp_public_url: Mapped[str | None] = mapped_column(String(256), nullable=True)

    gw_stars_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gw_stars_rate_toman: Mapped[int] = mapped_column(BigInteger, default=1500, nullable=False)
    gw_oxapay_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gw_oxapay_merchant_key: Mapped[str | None] = mapped_column(String(256), nullable=True)
    gw_nowpayments_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gw_nowpayments_api_key: Mapped[str | None] = mapped_column(String(256), nullable=True)
    gw_nowpayments_ipn_secret: Mapped[str | None] = mapped_column(String(256), nullable=True)
    gw_crypto_direct_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gw_ton_wallet: Mapped[str | None] = mapped_column(String(128), nullable=True)
    gw_usdt_trc20_wallet: Mapped[str | None] = mapped_column(String(128), nullable=True)
    gw_ton_rate_toman: Mapped[int] = mapped_column(BigInteger, default=250000, nullable=False)
    gw_zibal_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gw_zibal_merchant: Mapped[str | None] = mapped_column(String(128), nullable=True)
    gw_zarinpal_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gw_zarinpal_merchant: Mapped[str | None] = mapped_column(String(128), nullable=True)
    gw_sms_card_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    gw_sms_secret: Mapped[str | None] = mapped_column(String(128), nullable=True)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class PanelServer(Base):
    __tablename__ = "panel_servers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    base_url: Mapped[str] = mapped_column(String(256), nullable=False)
    username: Mapped[str] = mapped_column(String(128), nullable=False)
    password: Mapped[str] = mapped_column(String(256), nullable=False)
    two_factor_code: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    api_token: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    verify_ssl: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timeout: Mapped[float] = mapped_column(Float, default=15.0, nullable=False)
    region_code: Mapped[str] = mapped_column(String(8), default="", nullable=False)
    region_flag: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    region_name: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    custom_sub_url: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class StoreCategory(Base):
    __tablename__ = "store_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    config_types: Mapped[list["ConfigType"]] = relationship(
        back_populates="category",
        lazy="selectin",
    )


class Customer(Base):
    __tablename__ = "customers"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(128), default="کاربر", nullable=False)
    wallet_balance: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    referral_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    referred_by_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("customers.telegram_id", ondelete="SET NULL"), nullable=True
    )
    has_purchased: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    referral_progress_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active_referral_discount_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="fa", nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="IRT", nullable=False)
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    support_topic_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    support_pin_msg_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    subscriptions: Mapped[list["BotUser"]] = relationship(
        back_populates="customer",
        lazy="selectin",
    )


class ConfigType(Base):
    __tablename__ = "config_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    panel_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("panel_servers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("store_categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    allow_custom_gb: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    price_per_gb: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    custom_gb_default_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    custom_gb_min: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    custom_gb_max: Mapped[float] = mapped_column(Float, default=500.0, nullable=False)
    custom_gb_limit_ip: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    allow_extra_traffic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extra_traffic_price_per_gb: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    cost_per_gb: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    auto_delete_days: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    test_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    test_volume_gb: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    test_duration_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    test_limit_ip: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    test_cleanup_days: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    inbounds: Mapped[list["ConfigTypeInbound"]] = relationship(
        back_populates="config_type",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    test_inbounds: Mapped[list["ConfigTypeTestInbound"]] = relationship(
        back_populates="config_type",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    packages: Mapped[list["Package"]] = relationship(
        back_populates="config_type",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    panel: Mapped[PanelServer | None] = relationship(lazy="selectin")
    category: Mapped[StoreCategory | None] = relationship(
        back_populates="config_types", lazy="selectin"
    )


class ConfigTypeInbound(Base):
    __tablename__ = "config_type_inbounds"
    __table_args__ = (UniqueConstraint("config_type_id", "inbound_id", name="uq_ct_inbound"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("config_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inbound_id: Mapped[int] = mapped_column(Integer, nullable=False)

    config_type: Mapped[ConfigType] = relationship(back_populates="inbounds")


class ConfigTypeTestInbound(Base):
    __tablename__ = "config_type_test_inbounds"
    __table_args__ = (UniqueConstraint("config_type_id", "inbound_id", name="uq_ct_test_inbound"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("config_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inbound_id: Mapped[int] = mapped_column(Integer, nullable=False)

    config_type: Mapped[ConfigType] = relationship(back_populates="test_inbounds")


class Package(Base):
    __tablename__ = "packages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("config_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)

    volume_gb: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    limit_ip: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    limit_hwid: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    price_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)

    inbound_ids_override: Mapped[str | None] = mapped_column(String(256), nullable=True)
    allow_extra_traffic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    extra_traffic_price_per_gb: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    is_fair_use_unlimited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fair_use_reset_days: Mapped[int] = mapped_column(Integer, default=14, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    config_type: Mapped[ConfigType] = relationship(back_populates="packages")


class InboundMap(Base):
    __tablename__ = "inbound_map"

    inbound_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    section: Mapped[str] = mapped_column(String(32), nullable=False)


class BotUser(Base):
    __tablename__ = "bot_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    section: Mapped[str] = mapped_column(String(64), default="tunnel", nullable=False, index=True)
    config_type_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("config_types.id", ondelete="SET NULL"), nullable=True, index=True
    )
    panel_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("panel_servers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    package_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("packages.id", ondelete="SET NULL"), nullable=True
    )
    customer_tg_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_admin_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("admins.telegram_id"), nullable=True
    )
    is_test: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    sub_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    total_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    limit_ip: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    limit_hwid: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    expiry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=UserStatus.ACTIVE.value, nullable=False)

    expired_or_depleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    no_expiry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_renew_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_renew_reserved_toman: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    is_fair_use_unlimited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fair_use_reset_days: Mapped[int] = mapped_column(Integer, default=14, nullable=False)
    fair_use_cycle_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    fair_use_pending_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notified_3d: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notified_2d: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    low_time_notified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notified_1h: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notified_low_10pct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    low_vol_notified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notified_depleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    reset_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_link_reset_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_known_used_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    final_used_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    owner_admin: Mapped[Admin | None] = relationship(back_populates="users", lazy="selectin")
    customer: Mapped[Customer | None] = relationship(
        back_populates="subscriptions", lazy="selectin"
    )
    config_type: Mapped[ConfigType | None] = relationship(lazy="selectin")
    package: Mapped[Package | None] = relationship(lazy="selectin")
    panel: Mapped[PanelServer | None] = relationship(lazy="selectin")
    clients: Mapped[list["UserClient"]] = relationship(
        back_populates="bot_user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class UserClient(Base):
    __tablename__ = "user_clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bot_user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("bot_users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    inbound_id: Mapped[int] = mapped_column(Integer, nullable=False)
    email: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    client_uuid: Mapped[str] = mapped_column(String(64), nullable=False)

    bot_user: Mapped[BotUser] = relationship(back_populates="clients")


class TestClaim(Base):
    __tablename__ = "test_claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    config_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("config_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bot_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("bot_users.id", ondelete="SET NULL"), nullable=True
    )
    claimed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class PaymentReceipt(Base):
    __tablename__ = "payment_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expected_amount_toman: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    receipt_type: Mapped[str] = mapped_column(String(16), nullable=False)
    receipt_file_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    receipt_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_mode: Mapped[str | None] = mapped_column(String(16), nullable=True)
    order_bot_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_package_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_config_type_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_volume_gb: Mapped[float | None] = mapped_column(Float, nullable=True)
    order_discount_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    order_label: Mapped[str | None] = mapped_column(String(128), nullable=True)
    user_can_reply: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reply_round: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reply_prompt_msg_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    channel_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    channel_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    channel_message_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=ReceiptStatus.PENDING.value, nullable=False, index=True
    )
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class DiscountCode(Base):
    __tablename__ = "discount_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    discount_type: Mapped[str] = mapped_column(String(16), nullable=False)
    value: Mapped[int] = mapped_column(Integer, nullable=False)
    max_discount_toman: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    min_purchase_toman: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_uses: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    used_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    owner_tg_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    target_config_type_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("config_types.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    allowed_package_ids: Mapped[str | None] = mapped_column(String(256), nullable=True)
    campaign_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    is_first_purchase_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_referral_reward: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class DiscountUsage(Base):
    __tablename__ = "discount_usages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    discount_code_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("discount_codes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    discount_amount_toman: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    used_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class WalletTransaction(Base):
    __tablename__ = "wallet_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tx_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)

    amount_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    gross_amount_toman: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    discount_toman: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    discount_code_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("discount_codes.id", ondelete="SET NULL"), nullable=True
    )
    receipt_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("payment_receipts.id", ondelete="SET NULL"), nullable=True
    )
    bot_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("bot_users.id", ondelete="SET NULL"), nullable=True
    )
    config_type_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class IranServer(Base):
    __tablename__ = "iran_servers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    monthly_price_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    purchase_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    next_renewal_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    last_reminded_for_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class BillingPeriod(Base):
    __tablename__ = "billing_periods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    section: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    excel_path: Mapped[str | None] = mapped_column(String(256), nullable=True)

    events: Mapped[list["BillingEvent"]] = relationship(back_populates="period", lazy="selectin")


class BillingEvent(Base):
    __tablename__ = "billing_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    period_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("billing_periods.id"),
        index=True,
        nullable=False,
    )
    bot_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    user_name: Mapped[str] = mapped_column(String(64), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    billable_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    from_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    to_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    admin_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    period: Mapped[BillingPeriod] = relationship(back_populates="events")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admin_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[str | None] = mapped_column(String(128), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class RequiredChannel(Base):
    __tablename__ = "required_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    invite_link: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class RewardCampaign(Base):
    __tablename__ = "reward_campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    campaign_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    reward_discount_type: Mapped[str] = mapped_column(
        String(16), default=DiscountType.PERCENT.value, nullable=False
    )
    reward_value: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reward_config_type_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("config_types.id", ondelete="SET NULL"), nullable=True
    )
    reward_allowed_package_ids: Mapped[str | None] = mapped_column(String(256), nullable=True)
    reward_valid_hours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    threshold: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    min_amount_toman: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    channels_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    max_total_claims: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_claims_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_claims_per_user: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lock_until_used: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class CampaignProgress(Base):
    __tablename__ = "campaign_progress"
    __table_args__ = (UniqueConstraint("campaign_id", "customer_tg_id", name="uq_camp_prog_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reward_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    progress_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active_discount_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    claims_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unlocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class CampaignCredit(Base):
    __tablename__ = "campaign_credits"
    __table_args__ = (UniqueConstraint("campaign_id", "source_key", name="uq_camp_credit_src"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("reward_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    beneficiary_tg_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    source_key: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class GiftVoucher(Base):
    __tablename__ = "gift_vouchers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sender_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gift_type: Mapped[str] = mapped_column(String(16), nullable=False)
    delivery_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    amount_toman: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    package_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("packages.id", ondelete="SET NULL"), nullable=True
    )
    config_type_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("config_types.id", ondelete="SET NULL"), nullable=True
    )
    recipient_tg_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, index=True)
    recipient_username: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    message_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    regen_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=GiftStatus.ACTIVE.value, nullable=False, index=True
    )
    redeemed_by_tg_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_bot_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    package: Mapped[Package | None] = relationship(lazy="selectin")
    config_type: Mapped[ConfigType | None] = relationship(lazy="selectin")


class BackupRecord(Base):
    __tablename__ = "backup_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    period_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    panel_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    panel_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    thread_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message_id: Mapped[int] = mapped_column(Integer, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(16), default=TicketStatus.OPEN.value, nullable=False, index=True
    )
    subject: Mapped[str | None] = mapped_column(String(160), nullable=True)
    last_message_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    forum_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    topic_thread_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    general_queue_msg_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    last_customer_msg_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    last_admin_reply_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    messages: Mapped[list["SupportMessage"]] = relationship(
        back_populates="ticket",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class SupportMessage(Base):
    __tablename__ = "support_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("support_tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender_role: Mapped[str] = mapped_column(String(16), nullable=False)
    sender_tg_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    media_file_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    ticket: Mapped[SupportTicket] = relationship(back_populates="messages")


class ClientApp(Base):
    __tablename__ = "client_apps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    platform: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    deep_link_template: Mapped[str | None] = mapped_column(String(256), nullable=True)
    source_type: Mapped[str] = mapped_column(String(16), default="direct", nullable=False)
    github_repo: Mapped[str | None] = mapped_column(String(128), nullable=True)
    asset_keyword: Mapped[str | None] = mapped_column(String(128), nullable=True)
    download_url: Mapped[str] = mapped_column(String(512), nullable=False)
    store_fallback_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    latest_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_status_ok: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    telegram_file_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    telegram_file_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class TutorialItem(Base):
    __tablename__ = "tutorial_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    platform: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    app_slug: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title_fa: Mapped[str] = mapped_column(String(128), nullable=False)
    title_en: Mapped[str] = mapped_column(String(128), nullable=False)
    title_de: Mapped[str] = mapped_column(String(128), nullable=False)
    body_fa: Mapped[str] = mapped_column(Text, nullable=False)
    body_en: Mapped[str] = mapped_column(Text, nullable=False)
    body_de: Mapped[str] = mapped_column(Text, nullable=False)
    media_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    media_file_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    local_media_path: Mapped[str | None] = mapped_column(String(256), nullable=True)
    source_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    source_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class PaymentInvoice(Base):
    __tablename__ = "payment_invoices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    invoice_ref: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    customer_tg_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("customers.telegram_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gateway: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    amount_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    payable_amount_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    pay_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    crypto_currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    crypto_amount: Mapped[str | None] = mapped_column(String(64), nullable=True)
    memo_tag: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
