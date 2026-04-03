"""User-related business logic: CRUD, password reset tokens."""

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User


# ---------------------------------------------------------------------------
# User CRUD
# ---------------------------------------------------------------------------

async def create_user(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    password: str,
) -> User:
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hash_password(password),
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def update_user(
    db: AsyncSession,
    user: User,
    *,
    full_name: str | None = None,
    password: str | None = None,
) -> User:
    if full_name is not None:
        user.full_name = full_name
    if password is not None:
        user.hashed_password = hash_password(password)
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def deactivate_user(db: AsyncSession, user: User) -> None:
    user.is_active = False
    db.add(user)
    await db.flush()


# ---------------------------------------------------------------------------
# Password-reset tokens
# ---------------------------------------------------------------------------

def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


async def create_reset_token(
    db: AsyncSession, user_id: uuid.UUID, raw_token: str
) -> PasswordResetToken:
    token = PasswordResetToken(
        user_id=user_id,
        token_hash=_hash_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db.add(token)
    await db.flush()
    return token


async def verify_reset_token(
    db: AsyncSession, raw_token: str
) -> PasswordResetToken | None:
    token_hash = _hash_token(raw_token)
    stmt = select(PasswordResetToken).where(
        PasswordResetToken.token_hash == token_hash,
        PasswordResetToken.used == False,  # noqa: E712
        PasswordResetToken.expires_at > datetime.now(timezone.utc),
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def reset_password(
    db: AsyncSession, token_record: PasswordResetToken, new_password: str
) -> None:
    # Load user
    user = await get_user_by_id(db, token_record.user_id)
    if user is None:
        raise ValueError("User associated with token not found")
    user.hashed_password = hash_password(new_password)
    token_record.used = True
    db.add(user)
    db.add(token_record)
    await db.flush()
