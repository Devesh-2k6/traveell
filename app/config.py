"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings."""

    APP_NAME: str = "Personalized Travel Itinerary & Disruption Management System"
    APP_ENV: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "dev-secret-key-for-capstone-ooad-app-32chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite:///./travel_system.db"

    DISRUPTION_POLL_INTERVAL_SECONDS: int = 30
    HEARTBEAT_INTERVAL_SECONDS: int = 30
    NOTIFICATION_FAILURE_RATE: float = 0.05

    AIRLINE_PROVIDER: str = "mock_airline"
    HOTEL_PROVIDER: str = "mock_hotel"
    ACTIVITY_PROVIDER: str = "mock_activity"

    # Notification gateways: "simulated" (default) or "twilio" / "smtp"
    SMS_GATEWAY: str = "simulated"
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    EMAIL_GATEWAY: str = "simulated"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""

    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def base_dir(self) -> Path:
        return Path(__file__).resolve().parent.parent


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
