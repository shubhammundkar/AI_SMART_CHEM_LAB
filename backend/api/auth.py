"""
Authentication and User Management API Endpoints for AI Smart Chem Lab.
Handles user registration, secure login with bcrypt hashing, JWT token issuance,
profile retrieval, and session termination.
"""

from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, HTTPException, Header, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import User
from backend.utils.helpers import create_access_token, decode_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    full_name: str
    role: Optional[str] = "Chemist"


def get_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> User:
    """FastAPI Dependency for token-authenticated endpoints."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing or invalid scheme.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token = authorization.split(" ")[1]
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is invalid or expired.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    username = payload["sub"]
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    return user


@router.post("/login")
def login(request: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate credentials and generate JWT token."""
    user = db.query(User).filter(
        (User.username == request.username) | (User.email == request.username)
    ).first()

    if not user or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password."
        )

    token = create_access_token({"sub": user.username, "role": user.role, "id": user.id})

    return {
        "success": True,
        "token": token,
        "access_token": token,
        "token_type": "bearer",
        "user": user.to_dict()
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new laboratory staff account."""
    existing_user = db.query(User).filter(
        (User.username == request.username) | (User.email == request.email)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email address is already registered."
        )

    new_user = User(
        username=request.username,
        email=request.email,
        hashed_password=hash_password(request.password),
        full_name=request.full_name,
        role=request.role or "Chemist"
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token({"sub": new_user.username, "role": new_user.role, "id": new_user.id})

    return {
        "success": True,
        "token": token,
        "access_token": token,
        "token_type": "bearer",
        "user": new_user.to_dict()
    }


@router.post("/logout")
def logout():
    """Client logout confirmation."""
    return {"success": True, "message": "Successfully signed out."}


@router.get("/profile")
def profile(current_user: User = Depends(get_current_user)):
    """Retrieve authenticated user profile."""
    return current_user.to_dict()
