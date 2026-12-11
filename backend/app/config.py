from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/reading_assistant"
    cors_origins: list[str] = ["http://localhost:5173"]
    jwt_secret: str = "change-me-in-production"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False
    max_upload_mb: int = 25
    max_pages: int = 100
    max_paragraphs: int = 400
    storage_root: str = "data/uploads"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
