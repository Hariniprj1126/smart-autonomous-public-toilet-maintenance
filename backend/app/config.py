"""Application configuration supporting SQLite and PostgreSQL."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    APP_NAME: str = "Smart Autonomous Public Toilet Maintenance System"
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/api/v1"

    # Database: defaults to local SQLite; override with postgresql+psycopg2://... for PostgreSQL
    DATABASE_URL: str = f"sqlite:///{BASE_DIR / 'smart_toilet.db'}"

    # Security / JWT
    JWT_SECRET_KEY: str = "change-this-secret-in-production-smart-toilet-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720
    DEFAULT_ADMIN_USERNAME: str = "admin"
    DEFAULT_ADMIN_PASSWORD: str = "admin123"

    # Default Device & Simulation
    DEFAULT_DEVICE_ID: str = "esp32-unit-01"
    INITIAL_MODE: str = "simulation"  # "simulation" or "hardware"
    SIMULATION_INTERVAL_SEC: float = 2.0

    # MQTT Broker settings (optional; works seamlessly even if broker is offline)
    MQTT_ENABLED: bool = True
    MQTT_BROKER_HOST: str = "localhost"
    MQTT_BROKER_PORT: int = 1883
    MQTT_USERNAME: str = ""
    MQTT_PASSWORD: str = ""
    MQTT_TOPIC_PREFIX: str = "smart_toilet"

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()

