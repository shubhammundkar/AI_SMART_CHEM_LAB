"""
MySQL database connection and session management for AI Smart Chem Lab.
Provides robust connection pooling, automatic failover/fallback to SQLite if MySQL
is unavailable, thread-safe session generator, and database initialization.
"""

import logging
from pathlib import Path
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from backend.config import settings
from backend.database.models import Base

logger = logging.getLogger("smartchem.database")
logging.basicConfig(level=logging.INFO)

# Determine active engine with fallback support
engine = None
ACTIVE_DB_TYPE = "UNKNOWN"

try:
    # Attempt connecting to MySQL with pool configuration
    mysql_url = settings.mysql_database_url
    test_engine = create_engine(
        mysql_url,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_recycle=3600,
        pool_pre_ping=True,
        echo=False
    )
    with test_engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    engine = test_engine
    ACTIVE_DB_TYPE = "MySQL 8.0"
    logger.info(f"Connected to primary MySQL database at {settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}")
except Exception as e:
    logger.warning(f"Could not connect to MySQL ({e}). Initializing fallback SQLite engine.")
    sqlite_url = settings.sqlite_database_url
    engine = create_engine(
        sqlite_url,
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
        echo=False
    )
    ACTIVE_DB_TYPE = "SQLite (Fallback)"
    logger.info(f"Using fallback SQLite database at: {settings.SQLITE_PATH}")

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a database session per request
    with guaranteed closure upon request completion.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """
    Idempotently initializes all database tables defined in models.py
    and applies additive column migrations safely.
    """
    logger.info(f"Initializing database tables under {ACTIVE_DB_TYPE}...")
    Base.metadata.create_all(bind=engine)

    # Additive schema migration for experiments table
    try:
        from sqlalchemy import inspect
        inspector = inspect(engine)
        if "experiments" in inspector.get_table_names():
            existing_cols = {c["name"] for c in inspector.get_columns("experiments")}
            additive_cols = [
                ("reactant_concentration_M", "FLOAT"),
                ("catalyst_loading_pct", "FLOAT"),
                ("stirring_rpm", "FLOAT"),
                ("reactant_volume_mL", "FLOAT"),
                ("optimal_temperature_degC", "FLOAT"),
                ("target_pH", "FLOAT"),
                ("chamber_pressure_bar", "FLOAT"),
                ("gas_concentration_ppm", "FLOAT"),
                ("predicted_yield_pct", "FLOAT"),
                ("actual_yield_pct", "FLOAT"),
            ]
            with engine.begin() as conn:
                for col_name, col_type in additive_cols:
                    if col_name not in existing_cols:
                        logger.info(f"Adding column '{col_name}' to experiments table...")
                        conn.execute(text(f"ALTER TABLE experiments ADD COLUMN {col_name} {col_type}"))
    except Exception as e:
        logger.warning(f"Additive schema check/migration note: {e}")

    logger.info("Database tables initialized successfully.")
