from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    # App
    app_name: str = "小红书游戏测评Agent"
    app_version: str = "0.1.0"
    debug: bool = True
    secret_key: str = "change-me-in-production-use-a-real-secret"

    # Database
    database_url: str = "postgresql+asyncpg://xhs:xhs_secret_2024@localhost:5432/xiaohongshu_agent"
    database_url_sync: str = "postgresql://xhs:xhs_secret_2024@localhost:5432/xiaohongshu_agent"

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ChromaDB
    chroma_host: str = "localhost"
    chroma_port: int = 8001

    # LLM - Claude API
    anthropic_api_key: str = ""
    claude_default_model: str = "claude-sonnet-5"
    claude_max_tokens: int = 4096
    claude_temperature: float = 0.7

    # LLM - OpenAI (fallback)
    openai_api_key: str = ""

    # MinIO / OSS for asset storage
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "xhs-assets"
    minio_secure: bool = False

    # CORS
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Automation
    auto_publish_enabled: bool = False
    daily_post_limit: int = 2
    auto_reply_enabled: bool = False

    model_config = {"env_file": ".env", "case_sensitive": False}


@lru_cache
def get_settings() -> Settings:
    return Settings()
