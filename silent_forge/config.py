from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str = ""
    webapp_url: str = ""
    webhook_base_url: str = ""
    telegram_webhook_secret: str = ""
    database_url: str = "sqlite:///./silent_forge.db"
    otcharts_api_key: str = ""
    otc_diagnostics_token: str = ""
    pocket_option: str = ""
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
