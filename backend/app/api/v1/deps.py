from uuid import UUID

from fastapi import Cookie, Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import jwt

from app.core.exceptions import CredentialsException
from app.core.security import decode_token
from app.database import get_db
from app.models.user import User


def _extract_token(
    authorization: str | None = Header(default=None),
    access_token: str | None = Cookie(default=None),
) -> str:
    if authorization and authorization.startswith("Bearer "):
        return authorization[7:]
    if access_token:
        return access_token
    raise CredentialsException("Missing authentication token")


async def get_current_user(
    token: str = Depends(_extract_token),
    db: AsyncSession = Depends(get_db),
) -> User:
    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        raise CredentialsException("Invalid or expired token")

    token_type = payload.get("type")
    if token_type != "access":
        raise CredentialsException("Invalid token type")

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise CredentialsException("Token missing subject claim")

    try:
        user_id = UUID(user_id_str)
    except ValueError:
        raise CredentialsException("Invalid user ID in token")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise CredentialsException("User not found")

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_active:
        raise CredentialsException("User account is deactivated")
    return current_user
