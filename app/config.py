from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:meetingpass@localhost:5432/meeting_rooms"
    calendar_base_url: str = "http://localhost:9000"
    expiration_interval: int = 10

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
