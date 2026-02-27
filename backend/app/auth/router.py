"""
Auth router — registration, login, and user profile.
"""

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.utils.database import get_db
from app.auth.models import User
from app.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserInfo
from app.auth.dependencies import create_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new user account."""
    # Check username
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")

    # Check email
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Validate
    if len(data.password) < 4:
        raise HTTPException(status_code=400, detail="Password must be at least 4 characters")

    if len(data.username) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters")

    user = User(
        username=data.username,
        email=data.email,
        password_hash=_hash_password(data.password),
        role="user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_token(user)
    return TokenResponse(
        access_token=token,
        user=UserInfo(
            id=user.id,
            username=user.username,
            email=user.email,
            role=user.role,
            created_at=user.created_at,
        ),
    )


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    """Login with username and password."""
    user = db.query(User).filter(User.username == data.username).first()

    if not user or not _verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    token = create_token(user)

    # Get stats
    from app.sheets.models import SheetRegistry
    from app.documents.models import IngestionLog

    sheet_count = db.query(SheetRegistry).filter(SheetRegistry.owner_id == user.id).count()
    upload_count = db.query(IngestionLog).filter(IngestionLog.user_id == user.id).count()

    return TokenResponse(
        access_token=token,
        user=UserInfo(
            id=user.id,
            username=user.username,
            email=user.email,
            role=user.role,
            created_at=user.created_at,
            sheet_count=sheet_count,
            upload_count=upload_count,
        ),
    )


@router.get("/me", response_model=UserInfo)
def get_me(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get current user profile with stats."""
    from app.sheets.models import SheetRegistry
    from app.documents.models import IngestionLog

    sheet_count = db.query(SheetRegistry).filter(SheetRegistry.owner_id == user.id).count()
    upload_count = db.query(IngestionLog).filter(IngestionLog.user_id == user.id).count()

    return UserInfo(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        created_at=user.created_at,
        sheet_count=sheet_count,
        upload_count=upload_count,
    )
