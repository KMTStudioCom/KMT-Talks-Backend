from pydantic_settings import BaseSettings, SettingsConfigDict
from enum import Enum
from typing import Optional


class Settings(BaseSettings):
    ENVIRONMENT: str = "production"

    # class Config:
    #     env_file = ".env"
    #     env_file_encoding = "utf-8"

    JWT_SECRET: str
    JWT_EXPIRE_MINUTES: int = 10080

    SUPABASE_SERVICE_KEY: str
    SUPABASE_URL: str
    DATABASE_SCHEMA: str

    KMT_SUPABASE_ANOS_KEY: str
    KMT_SUPABASE_URL: str

    # cloudflare
    CLOUDFLARE_ACCOUNT_ID: str
    CLOUDFLARE_STREAM_API_KEY: str
    CLOUDFLARE_MAX_DURATION_SECONDS: int = 7200
    CLOUDFLARE_STREAM_SUB_DOMAIN: str
    CLOUDFLARE_STREAM_WEBHOOK_SECRET: str
    CLOUDFLARE_STREAM_VIDEO_EXPIRATION_SECONDS: int = 7200

    # cloudflare r2
    CLOUDFLARE_R2_ENDPOINT_URL: str
    CLOUDFLARE_R2_ACCESS_KEY_ID: str
    CLOUDFLARE_R2_ACCESS_KEY_SECRET: str
    CLOUDFLARE_R2_ACCESS_URL: str
    CLOUDFLARE_R2_BUCKET_NAME: str

    # Redis
    REDIS_HOST: str
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str
    REDIS_SSL: bool = True
    REDIS_CACHE_EXPIRE_MINUTES: int = 60

    # Database Retry Settings
    DB_RETRY_ATTEMPTS: int = 3
    DB_RETRY_DELAY: float = 1.0  # seconds
    DB_RETRY_BACKOFF_FACTOR: float = 2.0
    DB_RETRY_MAX_DELAY: float = 10.0  # seconds

    # Google service account
    # GOOGLE_SERVICE_ACCOUNT: str
    GOOGLE_DRIVE_FOLDER_ID: str
    GOOGLE_DRIVE_SHEET_ID: str
    GOOGLE_DRIVE_DOCS_ID: str
    GOOGLE_YOUTUBE_API_KEY: str

    # GCP
    GCP_PROJECT: Optional[str] = None
    GCP_QUEUE: Optional[str] = None
    GCP_LOCATION: Optional[str] = None
    DOWNLOAD_UPLOAD_ENDPOINT: Optional[str] = None
    GCP_API_KEY: Optional[str] = None
    GOOGLE_SERVICE_ACCOUNT_CREDENTIALS: Optional[str] = None
    GCP_SERVICE_ACCOUNT_EMAIL: Optional[str] = None

    # resend
    RESEND_API_KEY: str

    # Slack
    SLACK_CHANNEL_EMAIL: str

    GLOBAL_ADMIN_UID: str
    PASSCODE: str
    FRONTEND_URL: str
    BACKEND_URL: Optional[str] = None

    # Contribution settings
    DEFAULT_CONTRIBUTION_GROUP_ID: int
    APPROVED_CONTRIBUTION_NOTIFICATION_EMAIL: str

    # OG Banner settings
    OG_SECRET_KEY: Optional[str] = None


config = Settings()

# print(config.model_dump())
