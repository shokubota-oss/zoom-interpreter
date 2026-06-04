from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    zoom_webhook_secret_token: str
    anthropic_api_key: str
    slack_bot_token: str
    slack_channel_id: str

    anthropic_model: str = "claude-sonnet-4-6"
    translation_queue_size: int = 200
    port: int = 8000
    log_level: str = "INFO"
    admin_key: str = "change-me-in-production"


settings = Settings()
