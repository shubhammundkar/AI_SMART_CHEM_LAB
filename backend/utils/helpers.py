"""
Helper utilities for authentication, JWT token handling, and ID generation.
"""

from datetime import datetime, timedelta
import random
from typing import Any, Dict, Optional
import bcrypt
import jwt

from backend.config import settings


def hash_password(password: str) -> str:
    """Hash password using bcrypt directly."""
    pwd_bytes = password.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against bcrypt hash."""
    try:
        pwd_bytes = plain_password.encode("utf-8")[:72]
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pwd_bytes, hash_bytes)
    except Exception:
        return False


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Generate signed JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate JWT access token."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except jwt.PyJWTError:
        return None


def generate_experiment_id(db: Optional[Any] = None) -> str:
    """Generate collision-free human-readable experiment ID (e.g. EXP-2026-1425)."""
    for _ in range(50):
        cand = f"EXP-{datetime.utcnow().year}-{random.randint(1000, 99999)}"
        if db is not None:
            try:
                from backend.database.models import Experiment
                if db.query(Experiment.id).filter(Experiment.id == cand).first():
                    continue
            except Exception:
                pass
        return cand
    return f"EXP-{datetime.utcnow().year}-{random.randint(100000, 999999)}"


def generate_alert_id(db: Optional[Any] = None) -> str:
    """Generate collision-free human-readable alert ID (e.g. ALT-2026-8914)."""
    for _ in range(50):
        cand = f"ALT-{datetime.utcnow().year}-{random.randint(1000, 99999)}"
        if db is not None:
            try:
                from backend.database.models import Alert
                if db.query(Alert.id).filter(Alert.id == cand).first():
                    continue
            except Exception:
                pass
        return cand
    return f"ALT-{datetime.utcnow().year}-{random.randint(100000, 999999)}"


def generate_report_id(db: Optional[Any] = None) -> str:
    """Generate collision-free human-readable report ID (e.g. RPT-2026-5128)."""
    for _ in range(50):
        cand = f"RPT-{datetime.utcnow().year}-{random.randint(1000, 99999)}"
        if db is not None:
            try:
                from backend.database.models import Report
                if db.query(Report.id).filter(Report.id == cand).first():
                    continue
            except Exception:
                pass
        return cand
    return f"RPT-{datetime.utcnow().year}-{random.randint(100000, 999999)}"
