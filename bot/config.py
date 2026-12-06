from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str = Field(alias="BOT_TOKEN")
    super_admin_id: int = Field(alias="SUPER_ADMIN_ID")

    panel_url: str = Field(alias="PANEL_URL")
    panel_username: str = Field(alias="PANEL_USERNAME")
    panel_password: str = Field(alias="PANEL_PASSWORD")
    panel_login_secret: str = Field(default="", alias="PANEL_LOGIN_SECRET")
    panel_api_token: str = Field(default="", alias="PANEL_API_TOKEN")
    panel_verify_ssl: bool = Field(default=False, alias="PANEL_VERIFY_SSL")
    panel_timeout: float = Field(default=15.0, alias="PANEL_TIMEOUT")

    database_url: str = Field(default="sqlite:///data/bot.db", alias="DATABASE_URL")
    excel_output_dir: str = Field(default="data/billing", alias="EXCEL_OUTPUT_DIR")
    archive_dir: str = Field(default="data/archive", alias="ARCHIVE_DIR")

    custom_sub_url: str = Field(default="", alias="CUSTOM_SUB_URL")

    webapp_enabled: bool = Field(default=True, alias="WEBAPP_ENABLED")
    webapp_host: str = Field(default="127.0.0.1", alias="WEBAPP_HOST")
    webapp_port: int = Field(default=8787, alias="WEBAPP_PORT")
    webapp_domain: str = Field(default="", alias="WEBAPP_DOMAIN")
    webapp_url: str = Field(default="", alias="WEBAPP_URL")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    enforcer_interval_seconds: int = Field(default=60, alias="ENFORCER_INTERVAL_SECONDS")
    notify_interval_minutes: int = Field(default=15, alias="NOTIFY_INTERVAL_MINUTES")
    cleanup_interval_minutes: int = Field(default=60, alias="CLEANUP_INTERVAL_MINUTES")


def get_settings() -> Settings:
    return Settings()
