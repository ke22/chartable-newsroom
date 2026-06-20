from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://chartable:chartable@localhost:5432/chartable_newsroom"
    secret_key: str = "dev-secret-change-in-production"
    access_token_expire_minutes: int = 480
    environment: str = "development"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000"]

    ai_provider: str = "anthropic"
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    groq_api_key: str = ""

    storage_backend: str = "local"
    storage_local_path: str = "./storage"

    # Comma-separated RSS feed URLs — CNA FeedBurner + BBC
    cna_rss_url: str = (
        "https://feeds.feedburner.com/rsscna/finance,"
        "https://feeds.feedburner.com/rsscna/politics,"
        "https://feeds.feedburner.com/rsscna/social,"
        "https://feeds.bbci.co.uk/news/business/rss.xml,"
        "https://feeds.bbci.co.uk/news/technology/rss.xml"
    )


settings = Settings()
