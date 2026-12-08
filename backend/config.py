"""
Application settings and environment configuration for AI Smart Chem Lab.
Loads environment variables safely with Pydantic Settings and validates defaults.
"""

import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # Server settings
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # MySQL Database credentials
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""
    DB_NAME: str = "smart_chem_lab"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # Fallback SQLite path if MySQL is unavailable
    SQLITE_PATH: str = str(BASE_DIR / "smart_chem_lab.sqlite3")

    # JWT Authentication
    SECRET_KEY: str = "smartchem-lab-super-secret-jwt-key-2026-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Digital Twin Simulator
    SIMULATION_INTERVAL_SECONDS: float = 2.0

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def mysql_database_url(self) -> str:
        """Construct standard MySQL SQLAlchemy URL with URL-encoded password."""
        import urllib.parse
        pwd = f":{urllib.parse.quote_plus(self.DB_PASSWORD)}" if self.DB_PASSWORD else ""
        return f"mysql+pymysql://{self.DB_USER}{pwd}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"

    @property
    def sqlite_database_url(self) -> str:
        """Construct fallback SQLite SQLAlchemy URL."""
        return f"sqlite:///{self.SQLITE_PATH}"


settings = Settings()
