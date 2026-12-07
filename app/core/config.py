from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")
    database_url: str
    secret_key: str
    access_token_expire_minutes: int = 60
    redis_url: str | None = None
    admin_email: str | None = None
    admin_password: str | None = None
    admin_full_name: str = "Администратор"
    login_max_attempts: int = 5
    login_window_seconds: int = 60


settings = Settings()
