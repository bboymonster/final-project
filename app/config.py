from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres@127.0.0.1:5432/meeting_rooms"
    calendar_base_url: str = "https://isdayoff.ru"
    expiration_interval: float = 10
    seed_demo_users: bool = False
